import { useEffect } from "react";
import { useLocation } from "react-router-dom";

/*
 * How high the lesson's bottom bar is (Back, Continue, the task's name) where the lesson has the whole width: on a phone and
 * in Read mode. It goes into --lesson-bar, and styles.css puts Jarvis's button and the messages above it (25 December: on a
 * phone his button lay on "Continue", and a tap on its right part opened him). The bar grows with the task's name, so it
 * is measured, not guessed. In Action mode the bar is beside the terminal and nothing has to move. Renders nothing.
 */
const BAR = ".lab-page:is(.is-phone, .is-reading) .left-footer";

export default function LessonBar() {
  const inLab = useLocation().pathname.startsWith("/labs/");
  useEffect(() => {
    if (!inLab) return;
    const root = document.documentElement;
    let bar: HTMLElement | null = null;
    let frame = 0;
    const size = new ResizeObserver(() => { if (bar) root.style.setProperty("--lesson-bar", `${Math.ceil(bar.getBoundingClientRect().height)}px`); }); // as drawn, the text size included
    const look = () => {
      frame = 0;
      const now = document.querySelector<HTMLElement>(BAR);
      if (now === bar) return;
      size.disconnect();
      bar = now;
      if (bar) size.observe(bar);
      else root.style.removeProperty("--lesson-bar");
    };
    // The lesson arrives later than the page, and Read and Action change the page's class: looked at once a frame at most.
    const page = new MutationObserver(() => { frame ||= requestAnimationFrame(look); });
    page.observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ["class"] });
    look();
    return () => {
      page.disconnect();
      size.disconnect();
      cancelAnimationFrame(frame);
      root.style.removeProperty("--lesson-bar");
    };
  }, [inLab]);
  return null;
}
