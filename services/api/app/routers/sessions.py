"""Drive Sessions router: Uploads, background processing, telemetry, and artifacts."""

from __future__ import annotations

import asyncio
import hashlib
import json
import tempfile
import zipfile
from datetime import datetime, timezone
import shutil
from pathlib import Path
from typing import Any, List, Optional
from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    HTTPException,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
    status,
)
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask
from sqlalchemy import delete, desc, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from services.api.app.core.config import settings
from services.api.app.core.logging import logger
from services.api.app.core.security import (
    sanitize_filename,
    validate_file_signature,
    validate_safe_storage_path,
)
from services.api.app.db.session import get_db
from services.api.app.models.entities import (
    Artifact,
    DriveSession,
    RawDetection,
    RoadEvent,
)
from services.api.app.schemas.health import ArtifactResponse
from services.api.app.schemas.road_event import (
    RawDetectionResponse,
    RoadEventResponse,
)
from services.api.app.schemas.session import (
    SessionDeleteRequest,
    SessionProcessRequest,
    SessionResponse,
)
from services.api.app.services.live_manager import ws_manager
from services.api.app.services.video_processor import (
    ACTIVE, file_digest, notify, transition,
    process_video_session,
)

router = APIRouter(prefix="/api/v1/sessions", tags=["Drive Sessions"])


@router.post("/upload", response_model=SessionResponse, status_code=status.HTTP_201_CREATED)
async def upload_session(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    """Upload a local dashcam recording without cloud transmission."""
    safe_name = sanitize_filename(file.filename or "video.mp4")

    session = DriveSession(mode="upload", source_filename=safe_name[:256], source_hash="", processing_state="queued")
    # Spool in bounded chunks before taking the SQLite writer lock.
    import uuid
    session.id = str(uuid.uuid4())
    directory = settings.session_dir / session.id
    directory.mkdir(mode=0o700)
    path = directory / "raw_video.mp4"
    digest = hashlib.sha256()
    size = 0
    try:
        with path.open("xb") as dest:
            while chunk := await file.read(1024 * 1024):
                if not size and not validate_file_signature(chunk):
                    raise HTTPException(400, "Uploaded file signature does not match a supported video container.")
                size += len(chunk)
                if size > 500 * 1024 * 1024:
                    raise HTTPException(413, "Uploaded file exceeds 500 MiB.")
                digest.update(chunk)
                await asyncio.to_thread(dest.write, chunk)
        if not size:
            raise HTTPException(400, "Uploaded file is empty.")
        session.source_hash = digest.hexdigest()
        db.add(session)
        await db.flush()
        db.add(Artifact(session_id=session.id, artifact_type="raw_video", sha256=session.source_hash,
                        relative_path=f"sessions/{session.id}/raw_video.mp4", file_size_bytes=size))
        await db.commit()
    except BaseException:
        path.unlink(missing_ok=True)
        directory.rmdir()
        raise
    return session


@router.get("", response_model=List[SessionResponse])
async def list_sessions(
    limit: int = 50,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
):
    """List recent drive sessions ordered by creation date."""
    stmt = (
        select(DriveSession)
        .order_by(desc(DriveSession.started_at))
        .limit(limit)
        .offset(offset)
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())


@router.get("/{session_id}", response_model=SessionResponse)
async def get_session(
    session_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Retrieve details and processing telemetry for a specific session."""
    stmt = select(DriveSession).where(DriveSession.id == session_id)
    result = await db.execute(stmt)
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found.")
    return session


@router.post("/{session_id}/process", status_code=status.HTTP_202_ACCEPTED)
async def trigger_processing(
    session_id: str,
    request: SessionProcessRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """Trigger background inference and Road Event fusion on an uploaded session."""
    if not await transition(db, session_id, ("queued",), "reserved"):
        if await db.get(DriveSession, session_id) is None:
            raise HTTPException(404, "Session not found.")
        raise HTTPException(409, "Drive already started. Use a new run to preserve its reviews.")
    background_tasks.add_task(process_video_session, session_id, request)
    return {"message": "Drive reserved", "session_id": session_id}


@router.post("/{session_id}/rerun", status_code=202)
async def rerun_session(session_id: str, request: SessionProcessRequest, background_tasks: BackgroundTasks,
                        db: AsyncSession = Depends(get_db)):
    """Reinspect an immutable source as a new run. Earlier reports stay accessible."""
    prior = await db.get(DriveSession, session_id)
    if prior is None:
        raise HTTPException(404, "Session not found.")
    if prior.processing_state not in ("complete", "failed", "cancelled"):
        raise HTTPException(409, "This session is still active.")
    path = validate_safe_storage_path(settings.session_dir / prior.id / "raw_video.mp4", settings.session_dir)
    if not path.is_file() or await asyncio.to_thread(file_digest, path) != prior.source_hash:
        raise HTTPException(409, "Original video unavailable or changed.")
    track = prior.route_telemetry
    with path.open("rb") as stream:
        new = await upload_session(UploadFile(stream, filename=prior.source_filename), db)
    if track:  # same source video, so the same time alignment applies
        await db.execute(update(DriveSession).where(DriveSession.id == new.id).values(route_telemetry=track))
        await db.commit()
    return await trigger_processing(new.id, request, background_tasks, db)


@router.post("/{session_id}/cancel")
async def cancel_processing(session_id: str, db: AsyncSession = Depends(get_db)):
    """Persist cancellation before acknowledging it, including before worker startup."""
    if not await transition(db, session_id, (*ACTIVE, "queued"), "cancelled",
                            completed_at=datetime.now(timezone.utc), error_message="Cancelled by operator."):
        current = await db.get(DriveSession, session_id)
        if not current:
            raise HTTPException(404, "Session not found.")
        if current.processing_state != "cancelled":
            raise HTTPException(409, "This session has already finished.")
    await notify(session_id, "cancelled", "Cancelled by operator.")
    return {"message": "Cancelled", "session_id": session_id}


@router.delete("/{session_id}")
async def delete_session(session_id: str, req: SessionDeleteRequest = SessionDeleteRequest(),
                         db: AsyncSession = Depends(get_db)):
    session = await db.get(DriveSession, session_id)
    if not session:
        raise HTTPException(404, "Session not found.")
    if session.processing_state in ACTIVE:
        raise HTTPException(409, "Cancel processing before deleting this session.")
    # Reserve the row until deletion commits so a queued drive cannot start mid-delete.
    locked = await db.execute(update(DriveSession).where(
        DriveSession.id == session_id, DriveSession.processing_state == session.processing_state,
    ).values(processing_state=session.processing_state))
    if locked.rowcount != 1:
        raise HTTPException(409, "Drive changed. Refresh before deleting.")
    if req.delete_database_record and not (req.delete_source_media and req.delete_artifacts):
        raise HTTPException(409, "Keep the session record when retaining files.")
    reviewed = await db.scalar(select(RoadEvent.id).where(
        RoadEvent.session_id == session_id, RoadEvent.review_status != "PENDING_REVIEW").limit(1))
    if reviewed and not req.confirm_reviewed_deletion:
        raise HTTPException(409, "Reviewed evidence requires separate explicit confirmation.")
    directory = validate_safe_storage_path(settings.session_dir / session.id, settings.session_dir)
    paths = []
    if req.delete_source_media:
        paths.append(directory / "raw_video.mp4")
    if req.delete_artifacts:
        paths.extend([directory / "annotated_replay.mp4", directory / "report.zip", directory / "evidence"])
    for path in paths:
        validate_safe_storage_path(path, settings.session_dir)
    if req.delete_database_record:
        await db.delete(session)
    else:
        if req.delete_source_media:
            await db.execute(delete(Artifact).where(Artifact.session_id == session_id, Artifact.artifact_type == "raw_video"))
        if req.delete_artifacts:
            await db.execute(delete(Artifact).where(Artifact.session_id == session_id, Artifact.artifact_type != "raw_video"))
            await db.execute(update(RoadEvent).where(RoadEvent.session_id == session_id).values(evidence_crop_path=None))
    await db.flush()
    for path in paths:
        if path.name == "evidence" and path.is_dir():
            await asyncio.to_thread(shutil.rmtree, path)
        else:
            path.unlink(missing_ok=True)
    await db.commit()
    return {"message": "Requested drive data removed.", "session_id": session_id}


@router.get("/{session_id}/detections", response_model=List[RawDetectionResponse])
async def get_session_detections(
    session_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Retrieve raw, frame-by-frame model detections for a session."""
    stmt = (
        select(RawDetection)
        .where(RawDetection.session_id == session_id)
        .order_by(RawDetection.frame_index)
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())


@router.get("/{session_id}/road-events", response_model=List[RoadEventResponse])
async def get_session_road_events(
    session_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Retrieve clustered Road Events proposed for inspector review."""
    stmt = (
        select(RoadEvent)
        .where(RoadEvent.session_id == session_id)
        .options(selectinload(RoadEvent.review_actions))
        .order_by(RoadEvent.first_seen_seconds)
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())


@router.get("/{session_id}/artifacts", response_model=List[ArtifactResponse])
async def get_session_artifacts(
    session_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Retrieve generated output artifacts (video replay, zip dossier, csv)."""
    stmt = select(Artifact).where(Artifact.session_id == session_id)
    result = await db.execute(stmt)
    return list(result.scalars().all())


def _write_report(path, directory, summary, events, video_hash):
    video = validate_safe_storage_path(directory / "annotated_replay.mp4", settings.session_dir)
    if not video.is_file() or file_digest(video) != video_hash:
        raise HTTPException(409, "Replay is missing or has changed.")
    with zipfile.ZipFile(path, "w") as archive:
        archive.write(video, "annotated_replay.mp4")
        for event in events:
            if event["evidence_crop_path"]:
                crop = validate_safe_storage_path(directory / "evidence" / f"{event['id']}.jpg", settings.session_dir)
                if not crop.is_file():
                    raise HTTPException(409, "Evidence image is unavailable.")
                event["evidence_crop_path"] = f"evidence/{crop.name}"
                archive.write(crop, event["evidence_crop_path"])
        archive.writestr("session_summary.json", json.dumps(summary, indent=2))
        archive.writestr("road_events.json", json.dumps(events, indent=2))


@router.get("/{session_id}/events/{event_id}/evidence")
async def event_crop(session_id: str, event_id: str, db: AsyncSession = Depends(get_db)):
    event = await db.get(RoadEvent, event_id)
    if not event or event.session_id != session_id or not event.evidence_crop_path:
        raise HTTPException(404, "Event has no evidence crop.")
    path = validate_safe_storage_path(settings.session_dir / session_id / "evidence" / f"{event.id}.jpg", settings.session_dir)
    if not path.is_file():
        raise HTTPException(404, "Evidence image is unavailable.")
    return FileResponse(path, media_type="image/jpeg")


@router.get("/{session_id}/artifacts/{artifact_type}/download")
async def download_artifact(
    session_id: str,
    artifact_type: str,
    db: AsyncSession = Depends(get_db),
):
    """Download a generated artifact safely without path traversal."""
    session = await db.get(DriveSession, session_id)
    if not session or artifact_type not in ("annotated_video", "raw_video", "report_zip"):
        raise HTTPException(404, "Artifact not found.")
    if artifact_type != "raw_video" and session.processing_state != "complete":
        raise HTTPException(409, "Drive is not complete.")
    directory = settings.session_dir / session.id
    key = "annotated_video" if artifact_type == "report_zip" else artifact_type
    art = await db.scalar(select(Artifact).where(Artifact.session_id == session_id, Artifact.artifact_type == key))
    if not art:
        raise HTTPException(404, "Artifact not found.")
    if artifact_type == "report_zip":
        # Snapshot the current decisions on each export, even after a second review.
        events = [RoadEventResponse.model_validate(e).model_dump(mode="json")
                  for e in await get_session_road_events(session_id, db)]
        summary = SessionResponse.model_validate(session).model_dump(mode="json")
        summary["confirmed_count"] = sum(e["review_status"] == "CONFIRMED" for e in events)
        summary["replay_sha256"] = art.sha256
        with tempfile.NamedTemporaryFile(suffix=".zip", delete=False) as out:
            path = Path(out.name)
        try:
            await asyncio.to_thread(_write_report, path, directory, summary, events, art.sha256)
        except BaseException:
            path.unlink(missing_ok=True)
            raise
        return FileResponse(path, media_type="application/zip", filename=f"roadsense_{session.id[:8]}_report.zip",
                            background=BackgroundTask(path.unlink, missing_ok=True), headers={"Cache-Control":"no-store"})
    file_path = directory / Path(art.relative_path).name
    validated_path = validate_safe_storage_path(file_path, settings.session_dir)
    if not validated_path.is_file():
        raise HTTPException(404, "Artifact file missing on disk.")
    if await asyncio.to_thread(file_digest, validated_path) != art.sha256:
        raise HTTPException(409, "Artifact changed since processing.")

    media_type = "application/octet-stream"
    if artifact_type == "annotated_video" or artifact_type == "raw_video":
        media_type = "video/mp4"
    elif artifact_type == "report_zip":
        media_type = "application/zip"

    return FileResponse(
        path=str(validated_path),
        media_type=media_type,
        filename=f"roadsense_{session_id[:8]}_{Path(art.relative_path).name}"
    )


@router.websocket("/{session_id}/events")
async def session_events_websocket(websocket: WebSocket, session_id: str):
    """WebSocket endpoint for real-time progress events."""
    await ws_manager.connect(session_id, websocket)
    try:
        while True:
            data = await websocket.receive_text()
    except WebSocketDisconnect:
        await ws_manager.disconnect(session_id, websocket)
    except Exception:
        await ws_manager.disconnect(session_id, websocket)
