'use client';

import React, { useEffect, useRef, useState } from 'react';
import { Download, Film, ScanLine } from 'lucide-react';
import { DriveSession, RawDetection, RoadEvent } from '../lib/types';
import { getArtifactDownloadUrl } from '../lib/api';

type Props = {
  session: DriveSession;
  detections: RawDetection[];
  roadEvents: RoadEvent[];
  selectedEvent: RoadEvent | null;
  onSelectEvent: (event: RoadEvent) => void;
};

export function VideoViewport({ session, detections, roadEvents, selectedEvent, onSelectEvent }: Props) {
  const player = useRef<HTMLVideoElement>(null);
  const [original, setOriginal] = useState(false);
  const [error, setError] = useState(false);
  const [ready, setReady] = useState(false);
  const info = session.model_provenance;
  const times = info?.sample_times ?? [];
  const rate = info?.replay_fps ?? 5;
  const duration = original ? session.source_duration_seconds || 1 : (times.length / rate || session.source_duration_seconds || 1);
  const evidenceTime = (ev: RoadEvent) =>
    detections.find(d => d.id === ev.representative_detection_id)?.timestamp_seconds ?? ev.first_seen_seconds;
  const position = (ev: RoadEvent) => {
    const t = evidenceTime(ev);
    if (original || !times.length) return t;
    const index = times.findIndex(value => Math.abs(value - t) < .0001);
    return index < 0 ? t : (index + 0.25) / rate;
  };
  function seek(ev: RoadEvent) {
    const video = player.current;
    if (video?.readyState) {
      video.pause();
      video.currentTime = Math.min(position(ev), video.duration);
    }
  }
  useEffect(() => {
    if (ready && selectedEvent) seek(selectedEvent);
    // Only a new selection or a video switch should interrupt playback.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedEvent?.id, ready, original]);

  return (
    <section className="glass-panel overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-3 p-4">
        <div className="min-w-0">
          <h2 className="text-base font-semibold truncate" title={session.source_filename}>{session.source_filename}</h2>
          <p className="text-xs text-command-muted mt-1">{session.sampled_frames_count} frames · {session.total_detections_count} observations · {roadEvents.length} review items</p>
        </div>
        <div className="inline-flex rounded-full bg-command-elevated p-1 text-xs font-medium">
          {['Annotated', 'Original'].map((label, i) => (
            <button key={label} aria-pressed={original === Boolean(i)}
              className={`px-3 py-2 rounded-full ${original === Boolean(i) ? 'bg-white shadow-sm text-brand' : 'text-command-muted'}`}
              onClick={() => { if (original !== Boolean(i)) { setReady(false); setError(false); setOriginal(Boolean(i)); } }}>
              {label}
            </button>
          ))}
        </div>
      </div>
      <video key={String(original)} ref={player} controls playsInline preload="auto"
        className="bg-slate-950 w-full aspect-video object-contain max-h-[54vh]"
        src={getArtifactDownloadUrl(session.id, original ? 'raw_video' : 'annotated_video')}
        onError={() => setError(true)} onLoadedData={() => setReady(true)} />
      {error && <p role="alert" className="p-3 text-sm text-accent-red">This video is unavailable. Try the other view or download the recording.</p>}
      <div className="p-5 space-y-4">
        <div className="flex justify-between text-xs text-command-muted">
          <span>{original ? 'Source video' : 'Sampled replay · no audio'}</span>
          <span>{duration.toFixed(1)} s</span>
        </div>
        {!original && (info?.overlay_version === 2 ? (
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-command-muted">
            <span className="inline-flex items-center gap-1.5"><i aria-hidden className="h-3 w-3 rounded-full border-2 border-green-500" />Pothole candidate</span>
            <span className="inline-flex items-center gap-1.5"><i aria-hidden className="h-3 w-4 border-2 border-amber-500" />Estimated bounds</span>
            <span>{info.marked_frames} marked frames</span>
            {info.grid && <span>Grid · 2 × 2 overlapping crops · review for false alarms</span>}
            <span className="w-full">YOLO shows a model score. TRACKED follows image motion for up to {info.motion_max_seconds} s. Check each suggestion.</span>
          </div>
        ) : <p className="text-xs text-command-muted">Earlier replay. Select Detailed to create a new copy with circles and boxes.</p>)}
        <div className="relative mx-2 h-1.5 rounded-full bg-command-border">
          {roadEvents.map(ev => (
            <button aria-label={`Go to candidate at ${evidenceTime(ev).toFixed(2)} seconds`} key={ev.id}
              className={`absolute top-1/2 -translate-y-1/2 -translate-x-1/2 w-3 h-3 rounded-full ring-2 ring-white ${ev.id === selectedEvent?.id ? 'bg-brand z-10 scale-125' : 'bg-radar-green'}`}
              style={{left: Math.max(0, Math.min(100, position(ev) / duration * 100)) + '%'}}
              title={evidenceTime(ev).toFixed(2) + ' s'} onClick={() => { onSelectEvent(ev); seek(ev); }} />
          ))}
        </div>
        <div className="flex flex-wrap items-center gap-2 max-h-32 overflow-y-auto">
          {roadEvents.map((ev,i) => <button key={ev.id} onClick={() => { onSelectEvent(ev); seek(ev); }}
            className={`border rounded-lg text-xs px-3 py-2 ${selectedEvent?.id === ev.id ? 'border-brand text-brand bg-brand-soft' : 'border-command-border'}`}>
            {i+1} · {evidenceTime(ev).toFixed(2)}s
          </button>)}
          {!roadEvents.length && <p className="text-sm text-command-muted">No suggestions at this threshold. Damage may still be present.</p>}
        </div>
        <div className="flex flex-wrap justify-between gap-3 items-center pt-4 border-t border-command-border text-xs">
          <span className="inline-flex items-center gap-1.5 text-command-muted"><ScanLine size={15}/> Score threshold {info?.confidence_threshold?.toFixed(2) ?? 'unknown'} · {info?.device?.toUpperCase()}</span>
          <a href={getArtifactDownloadUrl(session.id, original ? 'raw_video' : 'annotated_video')} download className="inline-flex items-center gap-1.5 font-semibold text-brand">
            {original ? <Film size={15}/> : <Download size={15}/>} Download {original ? 'source' : 'replay'}
          </a>
        </div>
      </div>
    </section>
  );
}
