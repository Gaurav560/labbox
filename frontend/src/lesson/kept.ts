// useState for what must outlive its scene of the lesson. A scene is thrown away when another one opens (LessonPanel), and with
// it went the tutor's advice, a half-written question, and the wait for an answer. One value for each key, kept for as long as
// the page is open.
import { useCallback, useSyncExternalStore } from "react";

const values = new Map<string, unknown>();
const readers = new Set<() => void>();

function subscribe(reader: () => void): () => void {
  readers.add(reader);
  return () => readers.delete(reader);
}

/** first: a value that is the same on every render (null, "", false). */
export function useKept<T>(key: string, first: T): [T, (next: T | ((old: T) => T)) => void] {
  const read = useCallback(() => (values.has(key) ? (values.get(key) as T) : first), [key, first]);
  const write = useCallback((next: T | ((old: T) => T)) => {
    values.set(key, next instanceof Function ? next(read()) : next);
    readers.forEach((reader) => reader());
  }, [key, read]);
  return [useSyncExternalStore(subscribe, read), write];
}
