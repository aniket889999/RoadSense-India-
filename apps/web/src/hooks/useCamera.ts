'use client';

import { useEffect, useRef, useState } from 'react';

export function useCamera() {
  const [isActive, setIsActive] = useState(false);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState('');
  const videoRef = useRef<HTMLVideoElement>(null);
  const stream = useRef<MediaStream>();
  const generation = useRef(0);

  function release() {
    generation.current++;
    stream.current?.getTracks().forEach(track => track.stop());
    stream.current = undefined;
    if (videoRef.current) videoRef.current.srcObject = null;
  }
  function stopCamera() {
    release(); setPending(false); setIsActive(false);
  }
  async function startCamera() {
    if (pending || isActive) return;
    const id = ++generation.current;
    setError(''); setPending(true);
    try {
      if (!navigator.mediaDevices?.getUserMedia) throw new Error('Camera access requires localhost or HTTPS.');
      const media = await navigator.mediaDevices.getUserMedia({
        video: { width: {ideal: 1280}, height: {ideal: 720}, facingMode: {ideal: 'environment'} }, audio: false,
      });
      if (generation.current !== id || !videoRef.current) {
        media.getTracks().forEach(track => track.stop()); return;
      }
      stream.current = media;
      media.getVideoTracks()[0].onended = stopCamera;
      videoRef.current.srcObject = media;
      await videoRef.current.play();
      if (generation.current === id) setIsActive(true);
    } catch (e) {
      if (generation.current !== id) return;
      setError(e instanceof Error ? e.message : 'Cannot start camera.');
      stopCamera();
    } finally { if (generation.current === id) setPending(false); }
  }
  useEffect(() => {
    const hide = () => { if (document.hidden) stopCamera(); };
    document.addEventListener('visibilitychange', hide);
    return () => { release(); document.removeEventListener('visibilitychange', hide); };
  }, []);
  return {videoRef, error, isActive, pending, startCamera, stopCamera};
}
