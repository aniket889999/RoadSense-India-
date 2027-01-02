'use client';

import React, { useEffect, useRef, useState } from 'react';
import { Camera } from 'lucide-react';
import { useCamera } from '../hooks/useCamera';

export function LiveCameraView() {
  const {videoRef, isActive, pending, startCamera, stopCamera, error} = useCamera();
  const [detect, setDetect] = useState(false);
  const [notice, setNotice] = useState('');
  const canvas = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    if (!isActive) setDetect(false);
    if (!isActive || !detect) return;
    const cancel = new AbortController();
    const input = document.createElement('canvas');
    let timer = 0;
    async function inspect() {
      const video = videoRef.current;
      const output = canvas.current;
      if (!output || !video || cancel.signal.aborted) return;
      try {
        input.width = Math.min(video.videoWidth, 1280);
        input.height = Math.round(video.videoHeight * input.width / video.videoWidth);
        input.getContext('2d')!.drawImage(video,0,0,input.width,input.height);
        const jpeg = await new Promise<Blob | null>(resolve => input.toBlob(resolve,'image/jpeg',.85));
        if (!jpeg || cancel.signal.aborted) return;
        const res = await fetch('/api/v1/live/frame?threshold=0.10', {method:'POST', headers:{'Content-Type':'image/jpeg'}, body:jpeg, signal:cancel.signal});
        if (!res.ok) throw new Error(res.status === 409 ? 'Detector busy. Retrying…' : 'Frame analysis unavailable. Retrying…');
        const data = await res.json();
        if (cancel.signal.aborted) return;
        output.width = data.width; output.height = data.height;
        const ctx = output.getContext('2d')!;
        ctx.drawImage(input,0,0);
        ctx.lineWidth = 3; ctx.strokeStyle = '#22e582';
        for (const {box:[x1,y1,x2,y2]} of data.detections) {
          ctx.strokeStyle = '#36ff42';
          ctx.beginPath(); ctx.arc((x1+x2)/2,(y1+y2)/2,Math.hypot(x2-x1,y2-y1)/2+6,0,Math.PI*2); ctx.stroke();
          ctx.strokeStyle = '#ffcf19';
          ctx.strokeRect(x1,y1,x2-x1,y2-y1);
        }
        setNotice(data.detections.length + ' unverified suggestions on the last frame');
      } catch (err) {
        if (!cancel.signal.aborted) {
          output.width = output.width;
          setNotice(err instanceof Error ? err.message : 'Local model unavailable');
        }
      } finally { if (!cancel.signal.aborted) timer = window.setTimeout(inspect, 450); }
    }
    setNotice('Waiting for the first sample…');
    inspect();
    return () => { cancel.abort(); window.clearTimeout(timer); };
  }, [isActive, detect, videoRef]);

  return <section className="glass-panel p-6 space-y-4">
    <div className="flex items-center gap-3 flex-wrap">
      <Camera className="text-brand" size={20}/><h1 className="text-lg font-semibold">Live camera</h1>
      <button className="ml-auto rounded-full bg-brand px-4 py-2 text-white text-sm"
        onClick={isActive || pending ? stopCamera : startCamera}>
        {isActive ? 'Stop camera' : pending ? 'Cancel' : 'Start camera'}
      </button>
      {isActive && <button className="rounded-full border px-4 py-2 text-sm" onClick={() => setDetect(v => !v)}>
        {detect ? 'Stop analysis' : 'Inspect frames locally'}
      </button>}
    </div>
    <p className="text-sm text-command-muted">Preview only until you start analysis. Sensitive mode (0.10) checks sampled frames locally. Circles and boxes need review. No recording or audio. Use while parked.</p>
    <div className={detect ? 'grid md:grid-cols-2 gap-3' : ''}>
      <div className="relative bg-slate-950 rounded-2xl overflow-hidden">
        <video playsInline muted autoPlay ref={videoRef} className="aspect-video w-full object-contain max-h-[60vh]"/>
        {!isActive && <div className="absolute inset-0 grid place-items-center text-slate-300">{pending ? 'Waiting for permission…' : 'Camera off'}</div>}
      </div>
      {detect && <canvas ref={canvas} className="rounded-2xl bg-slate-950 aspect-video w-full object-contain"/>}
    </div>
    {error && <p role="alert" className="text-accent-red">{error}</p>}
    {detect && <p className="text-sm">{notice}. Suggestions can miss damage.</p>}
  </section>;
}
