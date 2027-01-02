'use client';

import React, { useEffect, useState, useCallback, useRef } from 'react';
import { Header } from '../components/Header';
import { Sidebar, ActiveTab } from '../components/Sidebar';
import { VideoViewport } from '../components/VideoViewport';
import { ReviewPanel } from '../components/ReviewPanel';
import { SessionsList } from '../components/SessionsList';
import { MapView } from '../components/MapView';
import { LiveCameraView } from '../components/LiveCameraView';
import { ParkingLayoutView } from '../components/ParkingLayoutView';
import { AnprInspectionPanel } from '../components/anpr/AnprInspectionPanel';
import { UploadModal } from '../components/UploadModal';
import { SystemHealthModal } from '../components/SystemHealthModal';
import {
  cancelSession, reprocessDrive, triggerProcessing, fetchDetections,
  fetchRoadEvents,
  fetchSessionDetail,
  fetchSessions,
  fetchSystemHealth,
  recognizeAnprImage,
} from '../lib/api';
import { DriveSession, RawDetection, RoadEvent, SystemHealth } from '../lib/types';
import { useSessionWebSocket } from '../hooks/useWebSocket';
import { Activity, AlertCircle, CheckCircle2, Film, Loader2, Radio } from 'lucide-react';

export default function OperationsDashboard() {
  const [activeTab, setActiveTab] = useState<ActiveTab>('anpr');
  const [health, setHealth] = useState<SystemHealth | null>(null);
  const [sessions, setSessions] = useState<DriveSession[]>([]);
  const [activeSession, setActiveSession] = useState<DriveSession | null>(null);
  const [detections, setDetections] = useState<RawDetection[]>([]);
  const [roadEvents, setRoadEvents] = useState<RoadEvent[]>([]);
  const [selectedEvent, setSelectedEvent] = useState<RoadEvent | null>(null);

  const [isUploadOpen, setIsUploadOpen] = useState(false);
  const [isHealthOpen, setIsHealthOpen] = useState(false);
  const [error, setError] = useState('');
  const [starting, setStarting] = useState(false);
  const current = useRef<string | null>(null);
  const loadNumber = useRef(0);
  const terminal = ['complete', 'cancelled', 'failed'];
  const runningId = activeSession && !terminal.includes(activeSession.processing_state) &&
    activeSession.processing_state !== 'queued' ? activeSession.id : null;
  const {progress: incoming} = useSessionWebSocket(runningId);
  const progress = incoming?.session_id === runningId ? incoming : null;

  const loadSessionData = useCallback(async (id: string) => {
    const ticket = ++loadNumber.current;
    if (id !== current.current) {
      current.current = id;
      setActiveSession(null);
      setRoadEvents([]); setDetections([]); setSelectedEvent(null);
    }
    try {
      const session = await fetchSessionDetail(id);
      if (ticket !== loadNumber.current) return;
      if (session.processing_state === 'complete') {
        const [dets, events] = await Promise.all([fetchDetections(id), fetchRoadEvents(id)]);
        if (ticket !== loadNumber.current) return;
        setDetections(dets);
        setRoadEvents(events);
        setSelectedEvent(previous => events.find(e => e.id === previous?.id) ?? events[0] ?? null);
      }
      setActiveSession(session);
      setSessions(prev => [session, ...prev.filter(s => s.id !== id)].sort((a,b) => b.started_at.localeCompare(a.started_at)));
      setError('');
    } catch (err) {
      if (ticket === loadNumber.current) setError(err instanceof Error ? err.message : 'Could not read this session.');
    }
  }, []);

  const refreshSessions = useCallback(async () => {
    try {
      const list = await fetchSessions();
      setSessions(list);
      if (!current.current && list.length) {
        const requested = new URLSearchParams(window.location.search).get('drive');
        await loadSessionData(list.find(s => s.id === requested)?.id || list[0].id);
      }
    } catch {
      setError('Drive sessions are unavailable. Check the local API connection.');
    }
  }, [loadSessionData]);

  useEffect(() => {
    const view = new URLSearchParams(location.search).get('view');
    if (view && ['command','sessions','map','live','parking','anpr'].includes(view)) setActiveTab(view as ActiveTab);
    fetchSystemHealth().then(setHealth).catch(() => setHealth(null));
    refreshSessions();
  }, [refreshSessions]);

  const showTab = (tab: ActiveTab, id = current.current) => {
    const url = new URL(location.href);
    url.searchParams.set('view', tab);
    if (id) url.searchParams.set('drive', id); else url.searchParams.delete('drive');
    window.history.replaceState(null, '', url);
    setActiveTab(tab);
  };
  const inspect = (id: string) => { showTab('command', id); loadSessionData(id); };
  useEffect(() => {
    if (!runningId) return;
    if (progress && ['complete','cancelled','failed'].includes(progress.stage)) loadSessionData(runningId);
    const poll = window.setInterval(() => {
      if (current.current === runningId) loadSessionData(runningId);
    }, 2000);
    return () => window.clearInterval(poll);
  }, [runningId, progress?.stage, loadSessionData]);

  useEffect(() => {
    if (activeTab !== 'sessions') return;
    refreshSessions();
    const poll = window.setInterval(refreshSessions, 3500);
    return () => window.clearInterval(poll);
  }, [activeTab, refreshSessions]);

  async function startRun(confidence: number, grid = false) {
    if (!activeSession || starting) return;
    setStarting(true);
    try {
      const id = activeSession.processing_state === 'queued'
        ? (await triggerProcessing(activeSession.id, {confidence_threshold: confidence, grid})).session_id
        : await reprocessDrive(activeSession.id, confidence, grid);
      inspect(id);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to process drive.');
    } finally { setStarting(false); }
  }

  const handleEventUpdated = (updated: RoadEvent) => {
    if (current.current !== updated.session_id) return;
    setRoadEvents((prev) =>
      prev.map((e) => (e.id === updated.id ? updated : e))
    );
    setSelectedEvent(updated);
  };

  const pendingReviewsCount = roadEvents.filter(
    (e) => e.review_status === 'PENDING_REVIEW'
  ).length;

  return (
    <div className="flex flex-col min-h-screen bg-command-bg text-command-text">
      {/* Top Operations Header */}
      <Header
        context={activeTab === 'anpr' ? 'anpr' : 'operations'}
        health={health}
        onOpenUpload={() => setIsUploadOpen(true)}
        onOpenHealth={() => setIsHealthOpen(true)}
      />

      {/* Main Container */}
      <div className="flex flex-1 overflow-hidden">
        {/* Left Navigation Sidebar */}
        <Sidebar
          activeTab={activeTab}
          onSelectTab={tab => showTab(tab)}
          pendingReviewsCount={pendingReviewsCount}
        />

        {/* Central Operations Workspace */}
        <main className="flex-1 p-6 lg:p-8 overflow-y-auto space-y-5">
          {error && <p role="alert" className="text-sm text-accent-red">{error}</p>}
          {activeSession && activeTab === 'command' && (
            <div className="flex items-center flex-wrap gap-3 text-sm">
              <h1 className="text-xl font-semibold">Road inspection</h1>
              {runningId ? <>
                <Loader2 className="animate-spin text-brand" size={17} />
                <p role="status">{progress?.message || `${activeSession.processing_state} · ${activeSession.sampled_frames_count || 0} frames`}{progress?.message && progress.total_frames ? ` of ${progress.total_frames}` : ''}</p>
                <button className="ml-auto text-accent-red" onClick={async () => {
                  try { await cancelSession(runningId); } catch (err) { setError(String(err)); }
                  await loadSessionData(runningId);
                }}>Cancel processing</button>
              </> : <>
                <span className="text-command-muted">{activeSession.processing_state === 'complete' ? 'New runs keep earlier reviews' : activeSession.processing_state}</span>
                <button className="ml-auto px-3 py-2 border border-command-border rounded-full bg-white" disabled={starting} onClick={() => startRun(.25)}>Run at 0.25</button>
                <button className="px-3 py-2 bg-brand-soft text-brand rounded-full" disabled={starting} onClick={() => startRun(.10)}>Detailed · 0.10</button>
                <button className="px-3 py-2 bg-brand text-white rounded-full" disabled={starting} onClick={() => startRun(.06, true)}
                  title="Four overlapping tiles plus three full views. Slower, with more false alarms.">Grid · 0.06</button>
              </>}
            </div>
          )}
          {/* Tab Views */}
          {activeTab === 'command' && (
            <>
              {activeSession && activeSession.processing_state !== 'complete' ? (
                <section className="glass-panel p-8 space-y-3">
                  <h2 className="font-semibold text-lg">{activeSession.source_filename}</h2>
                  <p role="status" className="text-sm text-command-muted">
                    {activeSession.error_message || (runningId ? 'Inspecting frames locally. You can switch tabs while this runs.' : 'Ready to process. Choose a score threshold above.')}
                  </p>
                  {runningId && <progress className="accent-brand w-full" value={progress?.percentage || undefined} max={100}/>}
                </section>
              ) : activeSession ? (
                <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
                  {/* Video Viewport Stage */}
                  <div className="xl:col-span-8 min-w-0">
                    <VideoViewport key={activeSession.id}
                      session={activeSession}
                      detections={detections}
                      roadEvents={roadEvents}
                      selectedEvent={selectedEvent}
                      onSelectEvent={setSelectedEvent}
                    />
                  </div>

                  {/* Right Review Queue Panel */}
                  <div className="xl:col-span-4 min-w-0 h-[max(650px,calc(100vh-12rem))]">
                    <ReviewPanel key={activeSession.id}
                      sessionId={activeSession.id}
                      events={roadEvents}
                      selectedEvent={selectedEvent}
                      onSelectEvent={setSelectedEvent}
                      onEventUpdated={handleEventUpdated}
                    />
                  </div>
                </div>
              ) : (
                <div className="flex flex-col items-center justify-center h-[calc(100vh-10rem)] rounded-xl glass-panel border border-command-border p-8 text-center space-y-4">
                  <Film className="w-16 h-16 text-command-muted animate-pulse" />
                  <h3 className="text-3xl font-medium text-command-text">
                    No drive session selected
                  </h3>
                  <p className="text-xs font-mono text-command-muted max-w-md">
                    Upload a recording to review possible potholes, inspect the source frames and export your decisions.
                  </p>
                  <button
                    onClick={() => setIsUploadOpen(true)}
                    className="px-6 py-3 rounded-full bg-brand hover:bg-brand-bright text-white font-medium text-sm transition-colors shadow-brand"
                  >
                    Upload Dashcam Video
                  </button>
                </div>
              )}
            </>
          )}

          {activeTab === 'sessions' && (
            <div className="h-[calc(100vh-8.5rem)]">
              <SessionsList
                sessions={sessions}
                activeSessionId={activeSession?.id || null}
                onSelectSession={inspect}
                onSessionDeleted={id => {
                  if (id === current.current) {
                    current.current = null; loadNumber.current++;
                    setActiveSession(null); setSelectedEvent(null); setDetections([]); setRoadEvents([]);
                    showTab('sessions', null);
                  }
                  refreshSessions();
                }}
              />
            </div>
          )}

          {activeTab === 'map' && (
            <div className="h-[calc(100vh-8.5rem)]">
              <MapView
                session={activeSession}
                roadEvents={roadEvents}
                onTrackChanged={() => {
                  if (activeSession) loadSessionData(activeSession.id);
                }}
              />
            </div>
          )}

          {activeTab === 'live' && (
            <div className="h-[calc(100vh-8.5rem)]">
              <LiveCameraView />
            </div>
          )}

          {activeTab === 'parking' && (
            <div className="min-h-[calc(100vh-8.5rem)]">
              <ParkingLayoutView />
            </div>
          )}

          {activeTab === 'anpr' && (
            <div className="min-h-[calc(100vh-8.5rem)]">
              <AnprInspectionPanel onAnalyze={recognizeAnprImage} />
            </div>
          )}
        </main>
      </div>

      {/* Upload Modal */}
      <UploadModal
        isOpen={isUploadOpen}
        onClose={() => setIsUploadOpen(false)}
        onSessionCreated={(newSession) => {
          inspect(newSession.id);
        }}
      />

      {/* System Health Diagnostics Modal */}
      <SystemHealthModal
        isOpen={isHealthOpen}
        onClose={() => setIsHealthOpen(false)}
        health={health}
      />
    </div>
  );
}
