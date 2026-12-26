"use client";

import { useEffect, useRef, useState, type PointerEvent } from "react";

const directory = "/assets/xeon-3/architecture/";
const zoomSteps = [1, 1.5, 2, 3, 4, 6, 8, 12];

type Diagram = { src: string; title: string };
type Size = { width: number; height: number };

export default function DiagramViewer({ scopeId }: { scopeId: string }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const closeButton = useRef<HTMLButtonElement>(null);
  const viewport = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLAnchorElement | null>(null);
  const drag = useRef<{ id: number; x: number; y: number; left: number; top: number } | null>(null);
  const anchor = useRef<{ x: number; y: number } | null>(null);
  const [diagram, setDiagram] = useState<Diagram | null>(null);
  const [original, setOriginal] = useState<Size | null>(null);
  const [frame, setFrame] = useState<Size>({ width: 0, height: 0 });
  const [zoom, setZoom] = useState(0);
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
      setZoom(0);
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
      if (pane) setFrame({ width: pane.clientWidth, height: pane.clientHeight });
    }
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(pane);
    return () => observer.disconnect();
  }, [diagram]);

  const fit = original && Math.min(1, frame.width / original.width, frame.height / original.height);
  const photoWidth = original && fit ? Math.round(original.width * fit * zoomSteps[zoom]) : undefined;
  const photoHeight = original && fit ? Math.round(original.height * fit * zoomSteps[zoom]) : undefined;

  useEffect(() => {
    const pane = viewport.current;
    if (!pane || !anchor.current) return;
    const { x, y } = anchor.current;
    pane.scrollLeft = x * pane.scrollWidth - pane.clientWidth / 2;
    pane.scrollTop = y * pane.scrollHeight - pane.clientHeight / 2;
    anchor.current = null;
  }, [zoom, photoWidth, photoHeight]);

  function changeZoom(index: number) {
    const pane = viewport.current;
    const next = Math.max(0, Math.min(zoomSteps.length - 1, index));
    if (!pane || !original || next === zoom) return;
    anchor.current = {
      x: (pane.scrollLeft + pane.clientWidth / 2) / pane.scrollWidth,
      y: (pane.scrollTop + pane.clientHeight / 2) / pane.scrollHeight,
    };
    setZoom(next);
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
        if (event.key === "+" || event.key === "=") { event.preventDefault(); changeZoom(zoom + 1); }
        else if (event.key === "-") { event.preventDefault(); changeZoom(zoom - 1); }
        else if (event.key === "0") { event.preventDefault(); changeZoom(0); }
      }}>
      {diagram && <>
        <div className="diagram-controls">
          <h2 id="diagram-viewer-title">Architecture diagram</h2>
          <div className="diagram-actions">
            <button type="button" onClick={() => changeZoom(zoom - 1)} disabled={!original || zoom === 0}
              aria-label="Zoom out">−</button>
            <button type="button" onClick={() => changeZoom(zoom + 1)}
              disabled={!original || zoom === zoomSteps.length - 1} aria-label="Zoom in">+</button>
            <button type="button" onClick={() => changeZoom(0)} disabled={!original || zoom === 0}>Fit</button>
            <span aria-live="polite">{Math.round(zoomSteps[zoom] * 100)}%</span>
            <a href={diagram.src} target="_blank" rel="noopener noreferrer">Open SVG</a>
            <button type="button" ref={closeButton} onClick={() => dialog.current?.close()}>Close</button>
          </div>
        </div>
        <div ref={viewport} tabIndex={0} className="diagram-viewport" data-lenis-prevent
          aria-label="Scrollable diagram" onPointerDown={startDrag} onPointerMove={moveDrag}
          onPointerUp={endDrag} onLostPointerCapture={endDrag} onPointerCancel={endDrag}>
          <div className="diagram-canvas">
            {failed ? <p>Diagram could not load. Use Open SVG to try again.</p> :
              // Keep the original vector document as an image at all zoom levels.
              // eslint-disable-next-line @next/next/no-img-element
              <img key={diagram.src} src={diagram.src} alt={diagram.title} draggable={false}
                onLoad={({ currentTarget }) => setOriginal({ width: currentTarget.naturalWidth,
                  height: currentTarget.naturalHeight })} onError={() => setFailed(true)}
                style={{ width: photoWidth, height: photoHeight, visibility: photoWidth ? "visible" : "hidden" }} />}
          </div>
        </div>
      </>}
    </dialog>
  );
}
