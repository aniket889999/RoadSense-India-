import {
  Artifact,
  DriveSession,
  RawDetection,
  ReviewActionType,
  RoadEvent,
  SystemHealth,
} from './types';
import { AnprImageResult } from './anprTypes';

// Same-origin by default: next.config.mjs proxies /api/v1 and /health to the local API, so the browser
// talks to one origin (no CORS, works behind a single reverse proxy). Set NEXT_PUBLIC_API_URL to call the API directly.
const API_BASE = process.env.NEXT_PUBLIC_API_URL || '';

export async function recognizeAnprImage(file: File): Promise<AnprImageResult> {
  const nameLower = file.name.toLowerCase();
  const contentType =
    file.type === 'image/jpeg' || file.type === 'image/png'
      ? file.type
      : nameLower.endsWith('.png')
      ? 'image/png'
      : 'image/jpeg';

  const res = await fetch(`${API_BASE}/api/v1/anpr/images/recognize`, {
    method: 'POST',
    headers: {
      'Content-Type': contentType,
    },
    body: file,
    cache: 'no-store',
  });

  if (!res.ok) {
    const errorData = await res
      .json()
      .catch(() => ({ detail: `HTTP ${res.status}: ${res.statusText}` }));
    throw new Error(
      typeof errorData?.detail === 'string' && errorData.detail
        ? errorData.detail
        : `Plate recognition request failed (HTTP ${res.status}).`
    );
  }

  return res.json();
}

export async function fetchSystemHealth(): Promise<SystemHealth> {
  const res = await fetch(`${API_BASE}/health/system`, { cache: 'no-store' });
  if (!res.ok) {
    throw new Error(`Failed to fetch system health: ${res.statusText}`);
  }
  return res.json();
}

export async function uploadSession(file: File): Promise<DriveSession> {
  const formData = new FormData();
  formData.append('file', file);

  const res = await fetch(`${API_BASE}/api/v1/sessions/upload`, {
    method: 'POST',
    body: formData,
  });

  if (!res.ok) {
    const errorData = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(errorData.detail || 'Upload failed.');
  }

  return res.json();
}

export async function fetchSessions(limit: number = 50): Promise<DriveSession[]> {
  const res = await fetch(`${API_BASE}/api/v1/sessions?limit=${limit}`, { cache: 'no-store' });
  if (!res.ok) {
    throw new Error(`Failed to fetch sessions: ${res.statusText}`);
  }
  return res.json();
}

export async function fetchSessionDetail(sessionId: string): Promise<DriveSession> {
  const res = await fetch(`${API_BASE}/api/v1/sessions/${sessionId}`, { cache: 'no-store' });
  if (!res.ok) {
    throw new Error(`Failed to fetch session: ${res.statusText}`);
  }
  return res.json();
}

export async function triggerProcessing(
  sessionId: string,
  params: {
    confidence_threshold?: number;
    grid?: boolean;
    detailed?: boolean;
    iou_threshold?: number;
    sampling_fps?: number;
    max_frames?: number;
    window_start_seconds?: number;
    window_duration_seconds?: number;
    apply_privacy_mask?: boolean;
  } = {}
): Promise<{ message: string; session_id: string }> {
  const res = await fetch(`${API_BASE}/api/v1/sessions/${sessionId}/process`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      confidence_threshold: params.confidence_threshold ?? 0.10,
      detailed: params.detailed ?? (params.confidence_threshold ?? 0.10) <= 0.10,
      grid: params.grid ?? false,
      iou_threshold: params.iou_threshold ?? 0.45,
      sampling_fps: params.sampling_fps ?? 30,
      max_frames: params.max_frames ?? 900,
      window_start_seconds: params.window_start_seconds ?? 0.0,
      window_duration_seconds: params.window_duration_seconds ?? 30.0,
      apply_privacy_mask: params.apply_privacy_mask ?? false,
    }),
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || 'Failed to trigger processing.');
  }

  return res.json();
}

export async function cancelSession(sessionId: string): Promise<{ message: string }> {
  const res = await fetch(`${API_BASE}/api/v1/sessions/${sessionId}/cancel`, {
    method: 'POST',
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || 'Failed to cancel session.');
  }
  return res.json();
}

export async function deleteSession(
  sessionId: string,
  options: { delete_source_media?: boolean; delete_artifacts?: boolean; delete_database_record?: boolean } = {}
): Promise<{ message: string }> {
  const res = await fetch(`${API_BASE}/api/v1/sessions/${sessionId}`, {
    method: 'DELETE',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(options),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || 'Failed to delete session.');
  }
  return res.json();
}

export async function fetchDetections(sessionId: string): Promise<RawDetection[]> {
  const res = await fetch(`${API_BASE}/api/v1/sessions/${sessionId}/detections`, { cache: 'no-store' });
  if (!res.ok) {
    throw new Error(`Failed to fetch detections: ${res.statusText}`);
  }
  return res.json();
}

export async function fetchRoadEvents(sessionId: string): Promise<RoadEvent[]> {
  const res = await fetch(`${API_BASE}/api/v1/sessions/${sessionId}/road-events`, { cache: 'no-store' });
  if (!res.ok) {
    throw new Error(`Failed to fetch road events: ${res.statusText}`);
  }
  return res.json();
}

export async function reviewRoadEvent(
  eventId: string,
  action: ReviewActionType,
  reviewerNote?: string
): Promise<RoadEvent> {
  const res = await fetch(`${API_BASE}/api/v1/road-events/${eventId}/review`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      action,
      reviewer_note: reviewerNote || null,
    }),
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || 'Failed to submit review.');
  }

  return res.json();
}

export async function fetchArtifacts(sessionId: string): Promise<Artifact[]> {
  const res = await fetch(`${API_BASE}/api/v1/sessions/${sessionId}/artifacts`, { cache: 'no-store' });
  if (!res.ok) {
    throw new Error(`Failed to fetch artifacts: ${res.statusText}`);
  }
  return res.json();
}

export function getArtifactDownloadUrl(sessionId: string, artifactType: string): string {
  return `${API_BASE}/api/v1/sessions/${sessionId}/artifacts/${artifactType}/download`;
}

// ---------------------------------------------------------------- Map & GPS

export interface GeoFeature {
  type: 'Feature';
  geometry: { type: 'Point' | 'LineString'; coordinates: number[] | number[][] };
  properties: Record<string, unknown>;
}

export interface GeoFeatureCollection {
  type: 'FeatureCollection';
  features: GeoFeature[];
  properties?: Record<string, unknown>;
}

export interface GpsTrackUploadResult {
  session_id: string;
  source_format: string;
  absolute_time: boolean;
  dropped_points: number;
  events_total: number;
  events_placed: number;
  location_method: string;
  warnings: string[];
  point_count: number;
  start_seconds: number | null;
  end_seconds: number | null;
  length_m: number;
}

async function errorDetail(res: Response, fallback: string): Promise<string> {
  const body = await res.json().catch(() => null);
  return typeof body?.detail === 'string' && body.detail ? body.detail : `${fallback} (HTTP ${res.status}).`;
}

export async function uploadGpsTrack(sessionId: string, file: File, offsetSeconds: number): Promise<GpsTrackUploadResult> {
  const form = new FormData();
  form.append('file', file);
  form.append('offset_seconds', String(offsetSeconds));
  const res = await fetch(`${API_BASE}/api/v1/sessions/${sessionId}/gps-track`, { method: 'POST', body: form });
  if (!res.ok) throw new Error(await errorDetail(res, 'GPS track upload failed'));
  return res.json();
}

export async function deleteGpsTrack(sessionId: string): Promise<void> {
  const res = await fetch(`${API_BASE}/api/v1/sessions/${sessionId}/gps-track`, { method: 'DELETE' });
  if (!res.ok) throw new Error(await errorDetail(res, 'Failed to remove GPS track'));
}

export async function fetchSessionGeoJson(sessionId: string): Promise<GeoFeatureCollection> {
  const res = await fetch(`${API_BASE}/api/v1/sessions/${sessionId}/geojson`, { cache: 'no-store' });
  if (!res.ok) throw new Error(await errorDetail(res, 'Failed to load session map data'));
  return res.json();
}

export async function fetchLocatedRoadEvents(): Promise<GeoFeatureCollection> {
  const res = await fetch(`${API_BASE}/api/v1/geo/road-events`, { cache: 'no-store' });
  if (!res.ok) throw new Error(await errorDetail(res, 'Failed to load mapped road events'));
  return res.json();
}

export function getSessionGeoJsonUrl(sessionId: string): string {
  return `${API_BASE}/api/v1/sessions/${sessionId}/geojson`;
}

export function getEvidenceUrl(sessionId: string, eventId: string) {
  return `${API_BASE}/api/v1/sessions/${sessionId}/events/${eventId}/evidence`;
}

export async function reprocessDrive(sessionId: string, confidence: number, grid = false): Promise<string> {
  const res = await fetch(`${API_BASE}/api/v1/sessions/${sessionId}/rerun`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({confidence_threshold: confidence, detailed: grid || confidence <= 0.10, grid, sampling_fps: 30, max_frames: 900}),
  });
  if (!res.ok) throw new Error(await errorDetail(res, 'Failed to start a new inspection.'));
  return (await res.json()).session_id;
}
