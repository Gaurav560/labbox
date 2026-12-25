import { useEffect, useRef } from "react";
import type { Step } from "../api";

interface Props {
  steps: Step[];
  current: number;
  visited: number; // furthest step seen, for dot colours
  onGo: (index: number) => void;
  children: React.ReactNode; // the current step card
}

export const DOT_LABEL: Record<Step["type"], string> = {
  story: "Story",
  concept: "Concept",
  example: "Example",
  predict: "Predict",
  try: "Try it",
  task: "Task",
  incident: "Incident",
  recap: "Recap",
  "deep-dive": "Go deeper",
  history: "History",
  design: "Design review",
};

export default function LessonPanel({ steps, current, visited, onGo, children }: Props) {
  const scrollRef = useRef<HTMLDivElement>(null);
  const count = steps.length;

  // Each step starts at its top. (In a narrow window the page scrolls, and not the lesson in it.)
  useEffect(() => {
    scrollRef.current?.scrollTo({ top: 0 });
    scrollRef.current?.closest(".lab-body")?.scrollTo({ top: 0 });
  }, [current]);

  return (
    <section className="lesson" aria-label="Lesson">
      {count > 1 && (
        <nav className="step-nav" aria-label="Scenes">
          <ol className="step-dots">
            {steps.map((s, i) => (
              <li key={i}>
                <button
                  className={`dot ${i === current ? "dot-current" : i <= visited ? "dot-seen" : ""} dot-${s.type}`}
                  onClick={() => onGo(i)}
                  aria-label={`Scene ${i + 1}: ${s.title ?? DOT_LABEL[s.type]}`}
                  aria-current={i === current ? "step" : undefined}
                />
              </li>
            ))}
          </ol>
          <span className="step-count">Scene {current + 1} of {count}</span>
        </nav>
      )}
      <div className="lesson-scroll" ref={scrollRef}>
        <div className="step-anim" key={current}>
          {children}
        </div>
      </div>
      {/* Back and Continue live in the footer's action row (LabPage), not here: one row fewer, more lines to read
          (owner, 30 November). The arrow keys still move between scenes. */}
    </section>
  );
}
