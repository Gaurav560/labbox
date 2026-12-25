import { useEffect, useState } from "react";

/** Phone-sized screens (the owner's UX review, step 4): the lab page becomes a reading mode there. A narrow window alone is no
 * phone: a laptop at 200% browser zoom is as narrow, and its learner keeps the editor. A phone is worked with a finger. */
export const PHONE_QUERY = "(max-width: 760px) and (pointer: coarse)";

export function usePhone(): boolean {
  const [phone, setPhone] = useState(() => typeof window !== "undefined" && window.matchMedia(PHONE_QUERY).matches);
  useEffect(() => {
    const mq = window.matchMedia(PHONE_QUERY);
    const on = () => setPhone(mq.matches);
    mq.addEventListener("change", on);
    return () => mq.removeEventListener("change", on);
  }, []);
  return phone;
}

/** The window's width, kept current: the lab page caps its side panels by it, so a tablet keeps room for the editor. */
export function useViewportWidth(): number {
  const [width, setWidth] = useState(() => (typeof window !== "undefined" ? window.innerWidth : 1280));
  useEffect(() => {
    const on = () => setWidth(window.innerWidth);
    window.addEventListener("resize", on);
    return () => window.removeEventListener("resize", on);
  }, []);
  return width;
}
