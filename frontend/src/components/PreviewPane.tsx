import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { api, ApiError, type PreviewPort } from "../api";

interface Props {
  labId: string;
  ports: PreviewPort[];
  visible: boolean;
}

// The learner's own app, through the backend's preview proxy. The proxy only lets this browser
// reach this learner's machine (HttpOnly cookie set by previewTicket) and only the listed ports.
export default function PreviewPane({ labId, ports, visible }: Props) {
  const [ready, setReady] = useState(false);
  const [error, setError] = useState("");
  const [app, setApp] = useState(0); // its place in the list: two entries may share a port (Spring AI's Atlas and its lobby screen)
  const port = ports[app]?.port ?? 0;
  const [path, setPath] = useState(ports[0]?.path ?? "/");
  const [draft, setDraft] = useState(path);
  const [loads, setLoads] = useState(0);
  const asked = useRef<object | null>(null); // the last request for the cookie, unless it failed
  // With an IDE address (owner, 5 December) the preview lives there, and a load goes through its sign-in link.
  const [where, setWhere] = useState({ origin: "", login: "" });

  // The preview cookie is good for two hours. It is asked for when the tab is first shown, and again before every Go and
  // Reload: so neither a request that got lost nor a cookie that ran out leaves the tab broken for the rest of the visit.
  const load = useCallback((to?: string) => {
    const mine = asked.current = {};
    setError("");
    api.previewTicket(labId).then((info) => {
      if (asked.current !== mine) return; // asked again meanwhile
      setWhere({ origin: info.origin ?? "", login: info.login ?? "" });
      if (to !== undefined) setPath(to);
      setReady(true);
      setLoads((n) => n + 1);
    }).catch((e) => {
      if (asked.current !== mine) return;
      asked.current = null; // showing the tab again asks again
      setReady(false);
      setError(e instanceof ApiError && !e.status ? "LabBox could not be reached. Check your internet connection." : e instanceof Error ? e.message : String(e));
    });
  }, [labId]);
  useEffect(() => { if (visible && !asked.current) load(); }, [visible, load]);

  const clean = (p: string) => "/" + p.replace(/^\/+/, "");
  const local = `/preview/${encodeURIComponent(labId)}/${port}${clean(path)}`;
  // The link takes no address with a space or a second // in it (backend/app/ide_origin.py): that one goes there straight.
  const src = where.login && !/\s|\\|\/\//.test(local) ? `${where.login}&next=${encodeURIComponent(local)}` : `${where.origin}${local}`;

  function go(e: FormEvent) {
    e.preventDefault();
    load(clean(draft));
  }

  function pickApp(i: number) {
    setApp(i);
    setPath(ports[i]?.path ?? "/");
    setDraft(ports[i]?.path ?? "/");
  }

  return (
    <div className="preview-pane">
      <form className="preview-bar" onSubmit={go}>
        {ports.length > 1 && (
          <>
            <label className="sr-only" htmlFor="preview-port">App</label>
            <select id="preview-port" value={app} onChange={(e) => pickApp(Number(e.target.value))}>
              {ports.map((p, i) => (
                <option key={p.name} value={i}>{p.name} ({p.port})</option>
              ))}
            </select>
          </>
        )}
        <span className="preview-origin muted small-text" aria-hidden="true">:{port}</span>
        <label className="sr-only" htmlFor="preview-path">Path</label>
        <input id="preview-path" className="preview-path" value={draft} onChange={(e) => setDraft(e.target.value)} spellCheck={false} />
        <button className="btn btn-small" type="submit">Go</button>
        <button className="btn btn-small btn-ghost" type="button" onClick={() => load()} aria-label="Reload preview">⟳</button>
        <a className="btn btn-small btn-ghost" href={`${where.origin}${local}`} target="_blank" rel="noreferrer">Open in new tab ↗</a>
      </form>
      {error ? (
        <div className="center-fill muted pad" role="alert">
          <p>The preview did not open: {error}</p>
          <button className="btn btn-small" onClick={() => load()}>Try again</button>
        </div>
      ) : ready ? (
        <iframe key={`${src}#${loads}`} className="preview-frame" src={src} title={`Preview of your app on port ${port}`} />
      ) : (
        <div className="center-fill muted"><span className="spinner" /> Opening preview...</div>
      )}
    </div>
  );
}
