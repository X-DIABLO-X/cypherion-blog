"use client";

import { useCallback, useEffect, useLayoutEffect, useRef, useState, type PointerEvent } from "react";
import CustomCursor from "@/components/CustomCursor";

const directory = "/assets/xeon-3/architecture/";
const zoomSteps = [1, 1.5, 2, 3, 4, 6, 8, 12];

type Diagram = { src: string; title: string };
type Size = { width: number; height: number };
type Point = { x: number; y: number };

export default function DiagramViewer({ scopeId }: { scopeId: string }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const closeButton = useRef<HTMLButtonElement>(null);
  const viewport = useRef<HTMLDivElement>(null);
  const image = useRef<HTMLImageElement>(null);
  const trigger = useRef<HTMLAnchorElement | null>(null);
  const drag = useRef<{ id: number; x: number; y: number; left: number; top: number } | null>(null);
  const anchor = useRef<{ focus: Point; fraction: Point } | null>(null);
  const targetZoom = useRef(1);
  const [diagram, setDiagram] = useState<Diagram | null>(null);
  const [original, setOriginal] = useState<Size | null>(null);
  const [frame, setFrame] = useState<Size>({ width: 0, height: 0 });
  const [zoom, setZoom] = useState(1);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const scope = document.getElementById(scopeId);
    if (!scope) return;
    function open(event: MouseEvent) {
      if (
        event.defaultPrevented || event.button !== 0 || event.ctrlKey ||
        event.metaKey || event.shiftKey || event.altKey ||
        !(event.target instanceof Element)
      ) return;
      const link = event.target.closest<HTMLAnchorElement>('a[href^="' + directory + '"]');
      if (!link || !link.pathname.endsWith(".svg") || !scope?.contains(link) ||
        dialog.current?.contains(link) ||
        typeof dialog.current?.showModal !== "function") return;
      event.preventDefault();
      trigger.current = link;
      drag.current = null;
      anchor.current = null;
      setOriginal(null);
      setFailed(false);
      targetZoom.current = 1;
      setZoom(1);
      const preview = link.querySelector("img");
      setDiagram({ src: link.pathname, title: link.dataset.diagramTitle || preview?.alt || "Architecture diagram" });
    }
    scope.addEventListener("click", open);
    return () => scope.removeEventListener("click", open);
  }, [scopeId]);

  useEffect(() => {
    const modal = dialog.current;
    const pane = viewport.current;
    if (!diagram || !modal || !pane) return;
    modal.showModal();
    closeButton.current?.focus();
    function measure() {
      if (pane) setFrame({ width: pane.clientWidth, height: pane.offsetHeight });
    }
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(pane);
    return () => observer.disconnect();
  }, [diagram]);

  const fit = original && Math.min(1, frame.width / original.width, frame.height / original.height);
  const photoWidth = original && fit ? Math.round(original.width * fit * zoom) : undefined;
  const photoHeight = original && fit ? Math.round(original.height * fit * zoom) : undefined;

  useLayoutEffect(() => {
    const pane = viewport.current;
    const bounds = image.current?.getBoundingClientRect();
    if (!pane || !bounds || !anchor.current) return;
    const { focus, fraction } = anchor.current;
    pane.scrollLeft += bounds.left + bounds.width * fraction.x - focus.x;
    pane.scrollTop += bounds.top + bounds.height * fraction.y - focus.y;
    anchor.current = null;
  }, [zoom, photoWidth, photoHeight]);

  const changeZoom = useCallback((scale: number, point?: Point) => {
    const bounds = image.current?.getBoundingClientRect();
    const pane = viewport.current?.getBoundingClientRect();
    const next = Math.max(1, Math.min(zoomSteps[zoomSteps.length - 1], scale));
    if (!pane || !bounds?.width || !bounds.height || !original || next === targetZoom.current) return;
    const focus = point ?? { x: pane.left + pane.width / 2, y: pane.top + pane.height / 2 };
    anchor.current = next === 1 ? null : { focus, fraction: {
      x: (focus.x - bounds.left) / bounds.width,
      y: (focus.y - bounds.top) / bounds.height,
    } };
    targetZoom.current = next;
    setZoom(next);
  }, [original]);

  useEffect(() => {
    const pane = viewport.current;
    if (!pane || !diagram) return;
    function onWheel(event: WheelEvent) {
      if (event.ctrlKey || event.metaKey || event.deltaY === 0 || !original) return;
      event.preventDefault();
      if (drag.current) return;
      const unit = event.deltaMode === 1 ? 16 : event.deltaMode === 2 ? (pane?.clientHeight ?? 1) : 1;
      const delta = Math.max(-160, Math.min(160, event.deltaY * unit));
      changeZoom(targetZoom.current * Math.exp(-delta * 0.0025), { x: event.clientX, y: event.clientY });
    }
    pane.addEventListener("wheel", onWheel, { passive: false });
    return () => pane.removeEventListener("wheel", onWheel);
  }, [diagram, original, changeZoom]);

  function stepZoom(direction: 1 | -1) {
    const current = targetZoom.current;
    const next = direction === 1
      ? zoomSteps.find(step => step > current)
      : zoomSteps.findLast(step => step < current);
    if (next !== undefined) changeZoom(next);
  }

  function startDrag(event: PointerEvent<HTMLDivElement>) {
    const pane = event.currentTarget;
    if (event.pointerType !== "mouse" || event.button !== 0 ||
      (pane.scrollWidth <= pane.clientWidth && pane.scrollHeight <= pane.clientHeight)) return;
    pane.setPointerCapture(event.pointerId);
    drag.current = { id: event.pointerId, x: event.clientX, y: event.clientY,
      left: pane.scrollLeft, top: pane.scrollTop };
    pane.classList.add("is-grabbing");
  }

  function moveDrag(event: PointerEvent<HTMLDivElement>) {
    const start = drag.current;
    if (start?.id !== event.pointerId) return;
    event.currentTarget.scrollLeft = start.left - (event.clientX - start.x);
    event.currentTarget.scrollTop = start.top - (event.clientY - start.y);
  }

  function endDrag(event: PointerEvent<HTMLDivElement>) {
    if (drag.current?.id !== event.pointerId) return;
    drag.current = null;
    event.currentTarget.classList.remove("is-grabbing");
  }

  function onClose() {
    setDiagram(null);
    trigger.current?.focus({ preventScroll: true });
  }

  return (
    <dialog ref={dialog} className="diagram-dialog" aria-labelledby="diagram-viewer-title" onClose={onClose}
      onKeyDown={(event) => {
        if (event.ctrlKey || event.metaKey || event.altKey) return;
        if (event.key === "+" || event.key === "=") { event.preventDefault(); stepZoom(1); }
        else if (event.key === "-") { event.preventDefault(); stepZoom(-1); }
        else if (event.key === "0") { event.preventDefault(); changeZoom(1); }
      }}>
      {diagram && <>
        <CustomCursor inDialog />
        <div className="diagram-controls">
          <h2 id="diagram-viewer-title">{diagram.src.startsWith(directory + "fig-") ? "Training figure" : "Architecture diagram"}</h2>
          <div className="diagram-actions">
            <button type="button" onClick={() => stepZoom(-1)} disabled={!original || zoom === 1}
              aria-label="Zoom out">−</button>
            <button type="button" onClick={() => stepZoom(1)}
              disabled={!original || zoom === zoomSteps[zoomSteps.length - 1]} aria-label="Zoom in">+</button>
            <button type="button" onClick={() => changeZoom(1)} disabled={!original || zoom === 1}>Fit</button>
            <span aria-live="polite">{Math.round(zoom * 100)}%</span>
            <a href={diagram.src} target="_blank" rel="noopener noreferrer">Open SVG</a>
            <button type="button" ref={closeButton} onClick={() => dialog.current?.close()}>Close</button>
          </div>
        </div>
        <div ref={viewport} tabIndex={0} className="diagram-viewport" data-lenis-prevent
          aria-label="Scrollable diagram" onPointerDown={startDrag} onPointerMove={moveDrag}
          onPointerUp={endDrag} onLostPointerCapture={endDrag} onPointerCancel={endDrag}>
          <div className="diagram-canvas" style={zoom > 1 ? { padding: `${frame.height / 2}px ${frame.width / 2}px` } : undefined}>
            {failed ? <p>Diagram could not load. Use Open SVG to try again.</p> :
              // Keep the original vector document as an image at all zoom levels.
              // eslint-disable-next-line @next/next/no-img-element
              <img ref={image} key={diagram.src} src={diagram.src} alt={diagram.title} draggable={false}
                onLoad={({ currentTarget }) => setOriginal({ width: currentTarget.naturalWidth,
                  height: currentTarget.naturalHeight })} onError={() => setFailed(true)}
                style={{ width: photoWidth, height: photoHeight, visibility: photoWidth ? "visible" : "hidden" }} />}
          </div>
        </div>
      </>}
    </dialog>
  );
}
