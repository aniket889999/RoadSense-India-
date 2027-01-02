"""Live Camera ingest & WebRTC boundary router."""

from __future__ import annotations

import asyncio
from fastapi import APIRouter, HTTPException, Query, Request, Response
from services.api.app.services.video_processor import _pipeline
from services.api.app.schemas.health import LiveOfferRequest, LiveOfferResponse

router = APIRouter(prefix="/api/v1/live", tags=["Live Camera / WebRTC"])


@router.post("/offer", response_model=LiveOfferResponse)
async def handle_webrtc_offer(offer: LiveOfferRequest):
    """Handle a WebRTC offer for live dashcam streaming.

    In this milestone, camera preview runs locally via browser MediaDevices.
    Server-side WebRTC inference is marked disconnected by default to ensure zero
    untested synthetic simulations.
    """
    return LiveOfferResponse(
        status="not_connected",
        message="Live WebRTC inference pipeline boundary is active. Direct browser MediaDevices camera preview is enabled; server-side WebRTC stream decoding is currently offline.",
        supported=False,
    )


def _inspect_frame(payload: bytes, threshold: float):
    import io
    import numpy as np
    from PIL import Image, UnidentifiedImageError
    from services.api.app.services.model_loader import get_verified_model
    from services.api.app.core.config import settings

    try:
        with Image.open(io.BytesIO(payload), formats=["JPEG"]) as image:
            if image.width * image.height > 1920 * 1080:
                raise HTTPException(413, "Camera frame exceeds the pixel limit.")
            pixels = np.asarray(image.convert("RGB"))[:, :, ::-1].copy()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise HTTPException(400, "Cannot decode camera frame.") from exc
    model, info = get_verified_model()
    from src.media.road_markers import detect_road_boxes
    boxes = detect_road_boxes(model, pixels, threshold, .45, settings.ROADSENSE_DEVICE, detailed=True)
    return dict(width=pixels.shape[1], height=pixels.shape[0], model_sha256=info.checkpoint_sha256,
                detections=[dict(box=[b[k] for k in ("x_min", "y_min", "x_max", "y_max")],
                                 score=b["confidence"]) for b in boxes])


@router.post("/frame")
async def inspect_camera_frame(request: Request, response: Response,
                               threshold: float = Query(.25, ge=.1, le=.95)):
    """Process one opt-in JPEG in memory. No recording, event log or audio."""
    if request.headers.get("content-type", "").split(";")[0] != "image/jpeg":
        raise HTTPException(415, "Send a JPEG frame.")
    if _pipeline.locked():
        raise HTTPException(409, "Detector busy with another inspection.")
    payload = bytearray()
    async for chunk in request.stream():
        if len(payload) + len(chunk) > 2 * 1024 * 1024:
            raise HTTPException(413, "Camera frame exceeds 2 MiB.")
        payload.extend(chunk)
    response.headers["Cache-Control"] = "no-store"
    async with _pipeline:
        try:
            return await asyncio.to_thread(_inspect_frame, bytes(payload), threshold)
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(503, "Local road model is unavailable.") from exc
