'use client';

import React, { useEffect, useRef, useState } from 'react';
import dynamic from 'next/dynamic';
import { Maximize2, Minimize2, Scan, ZoomIn, ZoomOut } from 'lucide-react';
import type { CanvasHandle, ForceGraphCanvasProps } from './ForceGraphCanvas';
import { LoadingState } from '../ui/StatePanel';
import { IconButton } from '../ui/kit';

const ForceGraphCanvas = dynamic(() => import('./ForceGraphCanvas'), {
  ssr: false,
  loading: () => <LoadingState label="Loading graph renderer…" />,
});

export type { CanvasHandle };

/** Sizes the canvas to its container; zoom, reset and fullscreen controls (wheel and drag also zoom and pan). */
export function NetworkCanvas(props: Omit<ForceGraphCanvasProps, 'width' | 'height' | 'handleRef'> & {
  height?: number; handleRef: React.RefObject<CanvasHandle | null>; overlay?: React.ReactNode;
}) {
  const box = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(800);
  const [full, setFull] = useState(false);
  const [vh, setVh] = useState(800);
  const height = full ? vh : (props.height ?? 600);

  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const update = () => { setWidth(Math.max(280, Math.floor(el.clientWidth))); setVh(window.innerHeight); };
    update();
    if (typeof ResizeObserver === 'undefined') return;
    const ro = new ResizeObserver(update);
    ro.observe(el);
    return () => ro.disconnect();
  }, [full]);

  useEffect(() => {
    if (!full) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') setFull(false); };
    document.addEventListener('keydown', onKey);
    document.body.style.overflow = 'hidden';
    return () => { document.removeEventListener('keydown', onKey); document.body.style.overflow = ''; };
  }, [full]);

  const btn = 'bg-elevated/90 border border-line text-fg-2 hover:text-fg';
  return (
    <div ref={box} data-testid="graph-frame"
      className={full ? 'fixed inset-0 z-[70] bg-bg' : 'relative w-full overflow-hidden rounded-xl border border-line bg-bg'}
      style={{ height }}>
      <ForceGraphCanvas {...props} width={width} height={height} />
      <div className="absolute right-3 top-3 flex flex-col gap-1.5" role="group" aria-label="Graph view controls">
        <IconButton label="Zoom in" icon={ZoomIn} className={btn} onClick={() => props.handleRef.current?.zoomBy(1.4)} />
        <IconButton label="Zoom out" icon={ZoomOut} className={btn} onClick={() => props.handleRef.current?.zoomBy(1 / 1.4)} />
        <IconButton label="Reset view" icon={Scan} className={btn} onClick={() => props.handleRef.current?.fit()} />
        <IconButton label={full ? 'Exit fullscreen' : 'Fullscreen'} icon={full ? Minimize2 : Maximize2} className={btn}
          aria-pressed={full} onClick={() => { setFull((f) => !f); setTimeout(() => props.handleRef.current?.fit(), 350); }} />
      </div>
      {props.overlay}
      <div className="pointer-events-none absolute bottom-2 left-3 hidden text-[11px] text-faint sm:block">
        Scroll to zoom · drag the background to pan · drag nodes to rearrange · arrows point from influencer to follower
      </div>
    </div>
  );
}
