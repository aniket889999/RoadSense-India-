/**
 * API client functions for RoadSense SiteOps Parking Layout & ROI Editor.
 */

import {
  Camera,
  LayoutValidationResult,
  ParkingLayoutRevision,
  ParkingSpace,
  ApproachZone,
  Site,
  StabilityAssessment,
  CameraOperationalGate,
  CameraStabilityAuditEvent,
  BaySummaryItem,
  ParkingOccupancyJob,
  ParkingOccupancyJobCancelResponse,
  ParkingValidationEvidenceReport,
} from './types';

// Same-origin by default (proxied by next.config.mjs); set NEXT_PUBLIC_API_URL to call the API directly.
const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || '';

export async function fetchSites(): Promise<Site[]> {
  const res = await fetch(`${API_BASE_URL}/api/v1/sites`);
  if (!res.ok) throw new Error(`Failed to fetch sites: ${res.statusText}`);
  return res.json();
}

export async function createSite(name: string, description?: string, timezone: string = 'UTC'): Promise<Site> {
  const res = await fetch(`${API_BASE_URL}/api/v1/sites`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name, description, timezone }),
  });
  if (!res.ok) throw new Error(`Failed to create site: ${res.statusText}`);
  return res.json();
}

export async function fetchSite(siteId: string): Promise<Site> {
  const res = await fetch(`${API_BASE_URL}/api/v1/sites/${siteId}`);
  if (!res.ok) throw new Error(`Failed to fetch site details: ${res.statusText}`);
  return res.json();
}

export async function fetchSiteCameras(siteId: string): Promise<Camera[]> {
  const res = await fetch(`${API_BASE_URL}/api/v1/sites/${siteId}/cameras`);
  if (!res.ok) throw new Error(`Failed to fetch cameras for site: ${res.statusText}`);
  return res.json();
}

export async function createCamera(
  siteId: string,
  name: string,
  description?: string,
  camera_position_description?: string
): Promise<Camera> {
  const res = await fetch(`${API_BASE_URL}/api/v1/sites/${siteId}/cameras`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name, description, camera_position_description }),
  });
  if (!res.ok) throw new Error(`Failed to create camera: ${res.statusText}`);
  return res.json();
}

export async function fetchCamera(cameraId: string): Promise<Camera> {
  const res = await fetch(`${API_BASE_URL}/api/v1/cameras/${cameraId}`);
  if (!res.ok) throw new Error(`Failed to fetch camera: ${res.statusText}`);
  return res.json();
}

export async function uploadCameraReferenceImage(
  cameraId: string,
  file: File,
  confirmReplacement?: boolean,
  operatorLabel?: string,
  reason?: string
): Promise<Camera> {
  const formData = new FormData();
  formData.append('file', file, file.name);
  if (confirmReplacement) {
    formData.append('confirm_replacement', 'true');
    if (operatorLabel) formData.append('operator_label', operatorLabel);
    if (reason) formData.append('reason', reason);
  }

  const res = await fetch(`${API_BASE_URL}/api/v1/cameras/${cameraId}/reference-image`, {
    method: 'POST',
    body: formData,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || 'Failed to upload reference image');
  }
  return res.json();
}

export function getCameraReferenceImageUrl(cameraId: string): string {
  return `${API_BASE_URL}/api/v1/cameras/${cameraId}/reference-image`;
}

export async function invalidateCameraCalibration(
  cameraId: string,
  localOperatorLabel: string,
  invalidationReason: string,
  note?: string
): Promise<Camera> {
  const res = await fetch(`${API_BASE_URL}/api/v1/cameras/${cameraId}/invalidate-calibration`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      local_operator_label: localOperatorLabel,
      invalidation_reason: invalidationReason,
      note,
    }),
  });
  if (!res.ok) throw new Error(`Failed to invalidate camera calibration: ${res.statusText}`);
  return res.json();
}

export async function fetchCameraLayouts(cameraId: string): Promise<ParkingLayoutRevision[]> {
  const res = await fetch(`${API_BASE_URL}/api/v1/cameras/${cameraId}/layouts`);
  if (!res.ok) throw new Error(`Failed to fetch layouts: ${res.statusText}`);
  return res.json();
}

export async function createDraftLayout(
  cameraId: string,
  parkingSpaces: ParkingSpace[],
  approachZones?: ApproachZone[]
): Promise<ParkingLayoutRevision> {
  const res = await fetch(`${API_BASE_URL}/api/v1/cameras/${cameraId}/layouts`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      parking_spaces: parkingSpaces,
      approach_zones: approachZones || [],
    }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || 'Failed to create draft layout');
  }
  return res.json();
}

export async function fetchLayout(layoutId: string): Promise<ParkingLayoutRevision> {
  const res = await fetch(`${API_BASE_URL}/api/v1/layouts/${layoutId}`);
  if (!res.ok) throw new Error(`Failed to fetch layout revision: ${res.statusText}`);
  return res.json();
}

export async function updateLayout(
  layoutId: string,
  parkingSpaces: ParkingSpace[],
  approachZones?: ApproachZone[]
): Promise<ParkingLayoutRevision> {
  const res = await fetch(`${API_BASE_URL}/api/v1/layouts/${layoutId}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      parking_spaces: parkingSpaces,
      approach_zones: approachZones || [],
    }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || 'Failed to update layout');
  }
  return res.json();
}

export async function validateLayout(layoutId: string): Promise<LayoutValidationResult> {
  const res = await fetch(`${API_BASE_URL}/api/v1/layouts/${layoutId}/validate`, {
    method: 'POST',
  });
  if (!res.ok) throw new Error(`Failed to validate layout: ${res.statusText}`);
  return res.json();
}

export async function submitLayout(
  layoutId: string,
  localOperatorLabel?: string,
  note?: string
): Promise<ParkingLayoutRevision> {
  const res = await fetch(`${API_BASE_URL}/api/v1/layouts/${layoutId}/submit`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      local_operator_label: localOperatorLabel,
      note,
    }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || 'Failed to submit layout');
  }
  return res.json();
}

export async function verifyLayout(
  layoutId: string,
  localOperatorLabel: string,
  confirmationAcknowledged: boolean,
  note?: string
): Promise<ParkingLayoutRevision> {
  const res = await fetch(`${API_BASE_URL}/api/v1/layouts/${layoutId}/verify`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      local_operator_label: localOperatorLabel,
      confirmation_acknowledged: confirmationAcknowledged,
      note,
    }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || 'Failed to verify layout');
  }
  return res.json();
}

export async function invalidateLayout(
  layoutId: string,
  localOperatorLabel: string,
  invalidationReason: string,
  note?: string
): Promise<ParkingLayoutRevision> {
  const res = await fetch(`${API_BASE_URL}/api/v1/layouts/${layoutId}/invalidate`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      local_operator_label: localOperatorLabel,
      invalidation_reason: invalidationReason,
      note,
    }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || 'Failed to invalidate layout');
  }
  return res.json();
}

// ============================================================================
// Camera Stability Assessment & Operational Gate (Phase 2A)
// ============================================================================

export async function getCameraOperationalGate(cameraId: string): Promise<CameraOperationalGate> {
  const res = await fetch(`${API_BASE_URL}/api/v1/cameras/${cameraId}/stability/gate`);
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || `Failed to fetch operational gate: ${res.statusText}`);
  }
  return res.json();
}

export async function listCameraStabilityAssessments(cameraId: string): Promise<StabilityAssessment[]> {
  const res = await fetch(`${API_BASE_URL}/api/v1/cameras/${cameraId}/stability/assessments`);
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || `Failed to list stability assessments: ${res.statusText}`);
  }
  return res.json();
}

export async function getStabilityAssessmentDetail(assessmentId: string): Promise<StabilityAssessment> {
  const res = await fetch(`${API_BASE_URL}/api/v1/stability/assessments/${assessmentId}`);
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || `Failed to fetch assessment detail: ${res.statusText}`);
  }
  return res.json();
}

export async function assessCameraStability(
  cameraId: string,
  videoFile: File
): Promise<StabilityAssessment> {
  const formData = new FormData();
  formData.append('file', videoFile, videoFile.name);

  const res = await fetch(`${API_BASE_URL}/api/v1/cameras/${cameraId}/stability/assess`, {
    method: 'POST',
    body: formData,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || 'Failed to assess camera stability');
  }
  return res.json();
}

export async function cancelStabilityAssessment(assessmentId: string): Promise<{ assessment_id: string; status: string; cancelled: boolean; message: string }> {
  const res = await fetch(`${API_BASE_URL}/api/v1/stability/assessments/${assessmentId}/cancel`, {
    method: 'POST',
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || 'Failed to cancel stability assessment');
  }
  return res.json();
}

export async function acknowledgeStabilityAssessment(
  assessmentId: string,
  operatorLabel: string,
  note?: string,
  triggerInvalidation?: boolean,
  confirmInvalidation?: boolean,
  invalidationReason?: string
): Promise<CameraStabilityAuditEvent> {
  const res = await fetch(`${API_BASE_URL}/api/v1/stability/assessments/${assessmentId}/acknowledge`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      local_operator_label: operatorLabel,
      note,
      trigger_calibration_invalidation: triggerInvalidation || false,
      confirm_invalidation: confirmInvalidation || false,
      invalidation_reason: invalidationReason,
    }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || 'Failed to acknowledge stability assessment');
  }
  return res.json();
}

export async function listCameraStabilityAuditEvents(cameraId: string): Promise<CameraStabilityAuditEvent[]> {
  const res = await fetch(`${API_BASE_URL}/api/v1/cameras/${cameraId}/stability/audit-events`);
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || 'Failed to list stability audit events');
  }
  return res.json();
}

// ============================================================================
// Gate-Controlled Parking Occupancy (Phase 2B)
// ============================================================================

/**
 * The API stores each bay's live tracker state in `bay_summary` (current_state, confidence, ...),
 * while the UI reads final_state / final_confidence / transitions_count. Normalise once here so every
 * view gets the same shape, whichever field names the job record carries.
 */
function normalizeOccupancyJob(job: ParkingOccupancyJob): ParkingOccupancyJob {
  if (!job?.bay_summary) return job;
  const bays: Record<string, BaySummaryItem> = {};
  for (const [key, raw] of Object.entries(job.bay_summary as unknown as Record<string, Record<string, unknown>>)) {
    const item = raw ?? {};
    bays[key] = {
      ...(item as object),
      operator_label: String(item.operator_label ?? key),
      space_type: (item.space_type ?? 'STANDARD') as BaySummaryItem['space_type'],
      final_state: (item.final_state ?? item.current_state ?? 'UNKNOWN') as BaySummaryItem['final_state'],
      final_confidence: Number(item.final_confidence ?? item.confidence ?? 0),
      transitions_count: typeof item.transitions_count === 'number' ? item.transitions_count : null,
      last_vehicle_track_id: (item.last_vehicle_track_id as number | null | undefined) ?? null,
    };
  }
  return { ...job, bay_summary: bays };
}

export async function submitOccupancyJob(
  cameraId: string,
  videoFile: File
): Promise<ParkingOccupancyJob> {
  const formData = new FormData();
  formData.append('file', videoFile, videoFile.name);

  const res = await fetch(`${API_BASE_URL}/api/v1/cameras/${cameraId}/occupancy/jobs`, {
    method: 'POST',
    body: formData,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || 'Failed to submit parking occupancy job');
  }
  return res.json();
}

export async function listOccupancyJobs(cameraId: string): Promise<ParkingOccupancyJob[]> {
  const res = await fetch(`${API_BASE_URL}/api/v1/cameras/${cameraId}/occupancy/jobs`);
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || 'Failed to list occupancy jobs');
  }
  const jobs: ParkingOccupancyJob[] = await res.json();
  return jobs.map(normalizeOccupancyJob);
}

export async function getOccupancyJob(jobId: string): Promise<ParkingOccupancyJob> {
  const res = await fetch(`${API_BASE_URL}/api/v1/parking/jobs/${jobId}`);
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || 'Failed to fetch occupancy job details');
  }
  return normalizeOccupancyJob(await res.json());
}

export async function cancelOccupancyJob(jobId: string): Promise<ParkingOccupancyJobCancelResponse> {
  const res = await fetch(`${API_BASE_URL}/api/v1/parking/jobs/${jobId}/cancel`, {
    method: 'POST',
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || 'Failed to cancel occupancy job');
  }
  return res.json();
}

export function getOccupancyVideoUrl(jobId: string): string {
  return `${API_BASE_URL}/api/v1/parking/jobs/${jobId}/video`;
}

export function getOccupancyManifestUrl(jobId: string): string {
  return `${API_BASE_URL}/api/v1/parking/jobs/${jobId}/manifest`;
}

export function getOccupancyTimelineUrl(jobId: string): string {
  return `${API_BASE_URL}/api/v1/parking/jobs/${jobId}/timeline`;
}

export function getOccupancySummaryUrl(jobId: string): string {
  return `${API_BASE_URL}/api/v1/parking/jobs/${jobId}/summary`;
}

export interface DeleteOccupancyJobRequest {
  confirmation_acknowledged: boolean;
  local_operator_label: string;
  deletion_reason: string;
  expected_status?: string;
}

export interface DeleteOccupancyJobResponse {
  deleted: boolean;
  job_id: string;
  prior_status: string;
  resulting_status: string;
  operator_identity_assertion: string;
  deletion_reason: string;
  purged_at: string;
  message: string;
}

export async function deleteOccupancyJob(
  jobId: string,
  req: DeleteOccupancyJobRequest = {
    confirmation_acknowledged: true,
    local_operator_label: "site_operator",
    deletion_reason: "Operator initiated evidence and job purge",
  }
): Promise<DeleteOccupancyJobResponse> {
  const res = await fetch(`${API_BASE_URL}/api/v1/parking/jobs/${jobId}`, {
    method: 'DELETE',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(req),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || 'Failed to delete occupancy job');
  }
  return res.json();
}

// ============================================================================
// Safe Usable Capacity & Hazard Association API (Phase 3A)
// ============================================================================

import {
  CapacitySnapshot,
  HazardAssociation,
  HazardAuditEvent,
  PavementInspectionRecord,
} from './types';

export async function listHazardAssociations(
  cameraId: string,
  filters?: { review_state?: string; lifecycle_state?: string; target_type?: string }
): Promise<HazardAssociation[]> {
  const params = new URLSearchParams();
  if (filters?.review_state) params.set('review_state', filters.review_state);
  if (filters?.lifecycle_state) params.set('lifecycle_state', filters.lifecycle_state);
  if (filters?.target_type) params.set('target_type', filters.target_type);

  const query = params.toString() ? `?${params.toString()}` : '';
  const res = await fetch(`${API_BASE_URL}/api/v1/cameras/${cameraId}/hazards/associations${query}`);
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || 'Failed to list hazard associations');
  }
  return res.json();
}

export async function createHazardAssociation(
  cameraId: string,
  data: {
    parking_space_id: string;
    approach_zone_id?: string;
    target_type: 'BAY' | 'APPROACH_ZONE';
    hazard_label: string;
    road_event_id?: string;
    severity_label?: string;
    notes?: string;
    created_by?: string;
  }
): Promise<HazardAssociation> {
  const res = await fetch(`${API_BASE_URL}/api/v1/cameras/${cameraId}/hazards/associations`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || 'Failed to create hazard association');
  }
  return res.json();
}

export async function reviewHazardAssociation(
  associationId: string,
  data: {
    review_state: 'CONFIRMED' | 'REJECTED' | 'NEEDS_REVIEW';
    reviewer_identity: string;
    explicit_reason: string;
    notes?: string;
    expected_version: number;
  }
): Promise<HazardAssociation> {
  const res = await fetch(`${API_BASE_URL}/api/v1/hazards/associations/${associationId}/review`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || 'Failed to review hazard association');
  }
  return res.json();
}

export async function transitionHazardLifecycle(
  associationId: string,
  data: {
    lifecycle_state: 'ACTIVE' | 'MITIGATED' | 'RESOLVED' | 'EXPIRED' | 'SUPERSEDED';
    operator_identity: string;
    explicit_reason: string;
    notes?: string;
    expected_version: number;
  }
): Promise<HazardAssociation> {
  const res = await fetch(`${API_BASE_URL}/api/v1/hazards/associations/${associationId}/lifecycle`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || 'Failed to transition hazard lifecycle');
  }
  return res.json();
}

export async function recordPavementInspection(
  cameraId: string,
  data: {
    session_id?: string;
    inspected_at?: string;
    inspector_label?: string;
    notes?: string;
  }
): Promise<PavementInspectionRecord> {
  const res = await fetch(`${API_BASE_URL}/api/v1/cameras/${cameraId}/inspection/record`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || 'Failed to record pavement inspection');
  }
  return res.json();
}

export async function getCameraCapacitySnapshot(cameraId: string): Promise<CapacitySnapshot> {
  const res = await fetch(`${API_BASE_URL}/api/v1/cameras/${cameraId}/capacity/snapshot`);
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || 'Failed to get camera capacity snapshot');
  }
  return res.json();
}

export async function listHazardAuditEvents(cameraId: string): Promise<HazardAuditEvent[]> {
  const res = await fetch(`${API_BASE_URL}/api/v1/cameras/${cameraId}/hazards/audit-events`);
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || 'Failed to list hazard audit events');
  }
  return res.json();
}
