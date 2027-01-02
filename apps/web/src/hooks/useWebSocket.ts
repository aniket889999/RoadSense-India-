'use client';

import { useEffect, useRef, useState } from 'react';
import { SessionProgressEvent } from '../lib/types';

export function useSessionWebSocket(sessionId: string | null) {
  const [progress, setProgress] = useState<SessionProgressEvent | null>(null);
  const [isConnected, setIsConnected] = useState(false);
  const wsRef = useRef<WebSocket | null>(null);

  useEffect(() => {
    if (!sessionId) {
      setProgress(null);
      setIsConnected(false);
      return;
    }

    setProgress(null);
    // Next.js rewrites do not proxy WebSocket upgrades, so progress events connect to the API directly.
    const wsBase = process.env.NEXT_PUBLIC_WS_URL || `ws://${window.location.hostname}:8000`;
    const wsUrl = `${wsBase}/api/v1/sessions/${sessionId}/events`;
    const socket = new WebSocket(wsUrl);
    wsRef.current = socket;

    socket.onopen = () => {
      setIsConnected(true);
    };

    socket.onmessage = (event) => {
      try {
        const data: SessionProgressEvent = JSON.parse(event.data);
        if (data.session_id === sessionId && wsRef.current === socket) setProgress(data);
      } catch (err) {
        console.error('Failed to parse WebSocket progress event:', err);
      }
    };

    socket.onclose = () => {
      setIsConnected(false);
    };

    socket.onerror = () => {
      setIsConnected(false);
    };

    return () => {
      wsRef.current = null;
      socket.close();
    };
  }, [sessionId]);

  return { progress, isConnected };
}
