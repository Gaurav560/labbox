/* A sentence with `code` in backticks, as the hints and the checks' messages write it (25 December: the backticks stood on the
   screen). Nothing else has a meaning here: a check's message may hold what the learner's own program printed, so it is
   shown letter by letter, never read as markdown or HTML. A single backtick is only itself. */
export default function CodeText({ text }: { text: string }) {
  return <>{text.split(/(`[^`\n]+`)/).map((part, i) => (i % 2 ? <code key={i}>{part.slice(1, -1)}</code> : part))}</>;
}
