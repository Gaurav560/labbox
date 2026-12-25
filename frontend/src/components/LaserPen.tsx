/*
 * The learner's own laser pen (owner, 29 November: "a laser pen option in the lesson page and lab page, which the user
 * can pick and use when not using Jarvis and reading in silence"). Turned on by its button or Alt+L: press and drag
 * anywhere to draw a glowing red stroke that fades about a second later, like Excalidraw's laser (the same drawing as
 * Jarvis's laser, components/jarvisLaser.ts). The mouse wheel still scrolls what is under the pen. Esc, Alt+L, the button
 * again, or Stop in the note at the top turns it off (a tablet has no Esc), and the page works as before.
 */
import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { penPoint } from "./jarvisLaser";

function scrollUnder(x: number, y: number, dy: number, dx: number): void {
  for (const el of document.elementsFromPoint(x, y)) {
    if (el.classList.contains("laser-pen-layer")) continue;
    for (let n: Element | null = el; n; n = n.parentElement) {
      const s = getComputedStyle(n);
      if (/(auto|scroll)/.test(s.overflowY + s.overflowX) && (n.scrollHeight > n.clientHeight || n.scrollWidth > n.clientWidth)) {
        n.scrollBy({ top: dy, left: dx });
        return;
      }
    }
    window.scrollBy({ top: dy, left: dx });
    return;
  }
}

export default function LaserPen() {
  const [on, setOn] = useState(false);
  const [down, setDown] = useState(false);
  // The layer lies over the Laser button too, so a press that begins there is told by its place, and ends the pen.
  const button = useRef<HTMLButtonElement>(null);
  const pressed = useRef(false);
  const onButton = (e: { clientX: number; clientY: number }) => {
    const r = button.current?.getBoundingClientRect();
    return !!r && e.clientX >= r.left && e.clientX <= r.right && e.clientY >= r.top && e.clientY <= r.bottom;
  };
  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if (e.altKey && (e.key === "l" || e.key === "L")) { e.preventDefault(); setOn((v) => !v); }
      else if (e.key === "Escape") setOn(false);
    };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, []);
  return (
    <>
      <button type="button" ref={button} className={`btn btn-small btn-ghost laser-pen-btn${on ? " on" : ""}`} aria-pressed={on}
        onClick={() => setOn((v) => !v)} title="Laser pen (Alt+L): draw a fading red line while you read. Press again, or Esc, to stop.">
        <svg viewBox="0 0 20 20" width="15" height="15" aria-hidden="true">
          <path d="M3 17 L12.5 7.5" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" />
          <circle cx="14.5" cy="5.5" r="2.6" fill="#ff3b3b" />
        </svg>
        <span className="laser-pen-label">Laser</span>
      </button>
      {on && createPortal(
        <div className={`laser-pen-layer${down ? " drawing" : ""}`} aria-label="Laser pen: drag to draw, Esc to stop"
          onPointerDown={(e) => {
            pressed.current = onButton(e);
            if (pressed.current) return;
            e.currentTarget.setPointerCapture(e.pointerId);
            setDown(true);
            penPoint(e.clientX, e.clientY);
          }}
          onClick={(e) => { if (pressed.current && onButton(e)) setOn(false); }}
          onPointerMove={(e) => { if (down) penPoint(e.clientX, e.clientY); }}
          onPointerUp={() => setDown(false)}
          onPointerCancel={() => setDown(false)}
          onWheel={(e) => scrollUnder(e.clientX, e.clientY, e.deltaY, e.deltaX)}
          onContextMenu={(e) => e.preventDefault()}>
          <button type="button" className="laser-pen-hint" onPointerDown={(e) => e.stopPropagation()} onClick={() => setOn(false)}>
            Laser pen on: drag to draw. <b>Stop</b>
          </button>
        </div>,
        document.body,
      )}
    </>
  );
}
