import { useState } from "react";

/*
 * Which home page hero a visitor sees (owner, 30 November: "some users see this type of cards and some users see the
 * current; random, 70 30"). "cards": the editorial course cards (HeroStrip, look "editorial"); "screen": the poster
 * screen of AI labs (HeroPanels). Chosen once per browser and remembered, so a visitor does not flip between them;
 * ?hero=cards or ?hero=screen forces one (for checking). Browser storage may be blocked: then it is chosen per visit.
 */
export type HeroVariant = "cards" | "screen";
export const CARDS_SHARE = 0; // the share of visitors who see the cards (owner, 1 December: the poster screen for everyone)
const KEY = "labbox.heroVariant2"; // a new key, so browsers that were given the cards get the poster screen too

export function pickHeroVariant(): HeroVariant {
  try {
    const forced = new URLSearchParams(window.location.search).get("hero");
    if (forced === "cards" || forced === "screen") return forced;
  } catch { /* no URL: fall through */ }
  try {
    const saved = localStorage.getItem(KEY);
    if (saved === "cards" || saved === "screen") return saved;
  } catch { /* storage blocked */ }
  const v: HeroVariant = Math.random() < CARDS_SHARE ? "cards" : "screen";
  try { localStorage.setItem(KEY, v); } catch { /* storage blocked: chosen per visit */ }
  return v;
}

export function useHeroVariant(): HeroVariant {
  const [v] = useState(pickHeroVariant);
  return v;
}
