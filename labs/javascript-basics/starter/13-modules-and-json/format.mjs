// Chapter 13: a module in the newer style. The word export stands in front of what other files may use.
export function formatLength(seconds) {
  const m = Math.floor(seconds / 60);
  const s = String(seconds % 60).padStart(2, "0");
  return `${m}:${s}`;
}

export const appName = "Mixtape";

const secret = "only this file can see me";
