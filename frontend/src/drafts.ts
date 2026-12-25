/* Text from the Lite editor that its file does not have yet: written into this browser before every save, taken away when the
 * server has answered. So nothing that a learner typed is lost when the connection breaks, the login ends, or the page is
 * closed or loaded again in the middle of a line; it comes back when the file is opened again. One entry for each account,
 * lab and file. */
export interface Draft {
  content: string; // what was typed
  saved: string; // what the file held when it was typed
  sent?: string; // the text of the last save on its way: the file may hold it by now
  at: number;
}

const PREFIX = "labbox.draft.";
const KEEP_MS = 14 * 24 * 60 * 60 * 1000;

const key = (user: number, labId: string, path: string) => `${PREFIX}${user}/${labId}/${path}`;

export function keepDraft(user: number, labId: string, path: string, content: string, saved: string, sent?: string): void {
  try {
    localStorage.setItem(key(user, labId, path), JSON.stringify({ content, saved, sent, at: Date.now() } satisfies Draft));
  } catch { /* the browser's storage is full or switched off: then only the page holds the text, as before */ }
}

export function readDraft(user: number, labId: string, path: string): Draft | null {
  try {
    const draft = JSON.parse(localStorage.getItem(key(user, labId, path)) ?? "null") as Draft | null;
    return draft && Date.now() - draft.at < KEEP_MS ? draft : null;
  } catch {
    return null;
  }
}

export function dropDraft(user: number, labId: string, path: string): void {
  try {
    localStorage.removeItem(key(user, labId, path));
  } catch { /* storage switched off */ }
}

/** Reset lab: the old text must not come back into the fresh files. */
export function dropDrafts(user: number, labId: string): void {
  try {
    const own = `${PREFIX}${user}/${labId}/`;
    for (const k of Object.keys(localStorage)) if (k.startsWith(own)) localStorage.removeItem(k);
  } catch { /* storage switched off */ }
}
