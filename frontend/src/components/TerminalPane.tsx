import { FitAddon } from "@xterm/addon-fit";
import { Terminal } from "@xterm/xterm";
import { forwardRef, useEffect, useImperativeHandle, useRef, useState } from "react";
import { ApiError, terminalUrl } from "../api";
import { useTextSizes } from "../textSize";
import { TERMINAL_THEMES, useTheme } from "../theme";
import { FAILURE, lastLines, noteToJarvis, useScreenSource } from "./jarvisScreen";

const JARVIS_LINES = 150; // the terminal lines Jarvis gets when he looks
// Seconds between reconnection attempts after a dropped connection: about ten minutes in all.
const RETRY_GAPS = [2, 3, 5, 8, 10, ...Array(36).fill(15)];

interface Props {
  labId: string;
  enabled: boolean; // false while the machine is stopped
  starting?: boolean; // it is not running yet, but starts by itself (the first start, a reset)
  connectKey: number; // bump to force a fresh connection (e.g. after reset)
  onConnected: () => void;
}

type ConnState = "connecting" | "connected" | "disconnected";

export interface TerminalHandle {
  /** Type text at the prompt without pressing Enter (the learner stays in control). False: no shell with a prompt yet. */
  paste: (text: string) => boolean;
}

const TerminalPane = forwardRef<TerminalHandle, Props>(function TerminalPane({ labId, enabled, starting, connectKey, onConnected }, ref) {
  const { theme } = useTheme();
  const fontSize = Math.round((14 * useTextSizes().terminal) / 100);
  const fontSizeRef = useRef(fontSize);
  fontSizeRef.current = fontSize;
  const hostRef = useRef<HTMLDivElement>(null);
  const termRef = useRef<Terminal | null>(null);
  const fitRef = useRef<FitAddon | null>(null);
  const wsRef = useRef<WebSocket | null>(null);
  const [state, setState] = useState<ConnState>("connecting");
  const [manualKey, setManualKey] = useState(0);
  const [retrying, setRetrying] = useState(false);
  // The shell takes Tab to complete names, so the keyboard would never get out of the terminal. Ctrl+M (as in the editor)
  // gives Tab back to the page, until it is pressed again or the terminal is left.
  const [tabLeaves, setTabLeaves] = useState(false);
  const tabLeavesRef = useRef(false);
  tabLeavesRef.current = tabLeaves;
  const onConnectedRef = useRef(onConnected);
  onConnectedRef.current = onConnected;

  // Live notes for Jarvis (step 3): after output is drawn, the lines finished since the last look are read from the
  // terminal's own buffer (no escape codes). A prompt line gives the command; error lines after it make one note per
  // command, sent shortly after the first one so the whole error comes along.
  const scan = useRef({ next: 0, command: "", noted: "", errors: [] as string[], timer: 0 });
  // Has the shell shown its first prompt? A command that is pasted before it stands on the screen twice.
  const prompted = useRef(false);
  const scanOutput = () => {
    const term = termRef.current;
    if (!term) return;
    const buf = term.buffer.active, s = scan.current;
    prompted.current ||= /[$#] ?$/.test(buf.getLine(buf.baseY + buf.cursorY)?.translateToString(true) ?? "");
    const send = () => {
      window.clearTimeout(s.timer);
      if (s.errors.length) noteToJarvis({ kind: "command", text: `In the terminal, \`${s.command}\` failed:\n${s.errors.join("\n")}` });
      s.noted = s.command;
      s.errors = [];
      s.timer = 0;
    };
    const done = buf.baseY + buf.cursorY; // lines before the cursor's are finished
    if (s.next > done) s.next = done; // the screen was cleared
    for (; s.next < done; s.next++) {
      const line = buf.getLine(s.next)?.translateToString(true) ?? "";
      const prompt = /^\S+@\S+:.*?[$#] (.+)$/.exec(line);
      if (prompt) { // a new command: the last one's note goes now, if it was waiting
        if (s.timer) send();
        s.command = prompt[1].trim();
        s.noted = "";
        continue;
      }
      if (s.command && !s.noted && FAILURE.test(line)) {
        if (s.errors.length < 6) s.errors.push(line.trim());
        if (!s.timer) s.timer = window.setTimeout(send, 700);
      }
    }
  };

  // What Jarvis sees of this terminal when he looks: its last lines as shown on screen (wrapped lines joined), and
  // whether it is the one they are looking at (a hidden tab has no size).
  useScreenSource("terminal", () => {
    const term = termRef.current;
    if (!term) return null;
    const buf = term.buffer.active, lines: string[] = [];
    for (let i = Math.max(0, buf.length - JARVIS_LINES * 2); i < buf.length; i++) {
      const line = buf.getLine(i);
      if (!line) continue;
      if (line.isWrapped && lines.length) lines[lines.length - 1] += line.translateToString(true);
      else lines.push(line.translateToString(true));
    }
    const host = hostRef.current;
    return {
      active: !!host && host.offsetWidth > 0 && host.offsetHeight > 0,
      connection: state,
      lines: lastLines(lines, JARVIS_LINES),
    };
  }, "terminal");

  useImperativeHandle(ref, () => ({
    paste(text: string) {
      const term = termRef.current;
      if (!term || wsRef.current?.readyState !== WebSocket.OPEN || !prompted.current) return false;
      // xterm wraps this in bracketed paste, so even a multi-line command waits for Enter.
      term.paste(text.replace(/\n+$/, ""));
      term.focus();
      hostRef.current?.scrollIntoView({ block: "nearest" }); // in a narrow window the terminal is further down the page
      return true;
    },
  }));

  // A new text size from the Aa menu: resize the font, then refit (which tells the shell its new size).
  useEffect(() => {
    const term = termRef.current;
    if (!term || term.options.fontSize === fontSize) return;
    term.options.fontSize = fontSize;
    try {
      fitRef.current?.fit();
    } catch {
      return;
    }
    const ws = wsRef.current;
    if (ws?.readyState === WebSocket.OPEN) ws.send(JSON.stringify({ type: "resize", cols: term.cols, rows: term.rows }));
  }, [fontSize]);

  // Create the xterm instance once.
  useEffect(() => {
    const term = new Terminal({
      cursorBlink: true,
      fontFamily: '"JetBrains Mono", ui-monospace, Menlo, monospace',
      fontSize: fontSizeRef.current,
      theme: TERMINAL_THEMES[theme],
      scrollback: 5000,
    });
    const fit = new FitAddon();
    term.loadAddon(fit);
    term.open(hostRef.current!);
    termRef.current = term;
    fitRef.current = fit;
    term.textarea?.setAttribute("aria-label", "Terminal input. Ctrl+M, then Tab: leave the terminal");
    term.textarea?.addEventListener("blur", () => setTabLeaves(false));
    term.attachCustomKeyEventHandler((e) => {
      if (e.key === "Tab") return !tabLeavesRef.current; // false: not for the shell
      if (!e.ctrlKey || e.altKey || e.metaKey || e.key.toLowerCase() !== "m") return true;
      if (e.type === "keydown" && !e.repeat) setTabLeaves((on) => !on);
      e.preventDefault();
      return false;
    });
    // The bundled font may finish loading after xterm measured its cells: measure again.
    document.fonts?.ready.then(() => {
      if (termRef.current !== term) return;
      term.options.fontFamily = '"JetBrains Mono", monospace'; // a changed value makes xterm re-measure
      fit.fit();
    });

    const sendResize = () => {
      try {
        fit.fit();
      } catch {
        return; // hidden or zero size
      }
      const ws = wsRef.current;
      if (ws?.readyState === WebSocket.OPEN) ws.send(JSON.stringify({ type: "resize", cols: term.cols, rows: term.rows }));
    };
    let frame = 0;
    const observer = new ResizeObserver(() => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(sendResize);
    });
    observer.observe(hostRef.current!);
    const input = term.onData((data) => {
      const ws = wsRef.current;
      if (ws?.readyState === WebSocket.OPEN) ws.send(JSON.stringify({ type: "input", data }));
    });

    return () => {
      observer.disconnect();
      cancelAnimationFrame(frame);
      input.dispose();
      term.dispose();
      termRef.current = null;
    };
    // Created once on purpose; theme changes are applied by the next effect.
  }, []);

  useEffect(() => {
    if (termRef.current) termRef.current.options.theme = TERMINAL_THEMES[theme];
  }, [theme]);

  // (Re)connect the WebSocket.
  useEffect(() => {
    const term = termRef.current;
    if (!term || !enabled) {
      setState("disconnected");
      return;
    }
    let disposed = false;
    let tries = 0; // reconnection attempts since the last good connection
    let retryTimer = 0;
    let pingTimer = 0;
    let promptTimer = 0;

    const retryLater = () => {
      if (disposed) return;
      setState("disconnected");
      if (tries < RETRY_GAPS.length) {
        retryTimer = window.setTimeout(connect, RETRY_GAPS[tries] * 1000);
        tries += 1;
        setRetrying(true);
      } else {
        setRetrying(false);
      }
    };

    const connect = async () => {
      setState("connecting");
      let shellExited = false;
      let url: string;
      try {
        url = await terminalUrl(labId); // a fresh one-minute ticket for every connection
      } catch (e) {
        if (e instanceof ApiError && e.status >= 400 && e.status < 500 && e.status !== 429) {
          // Refused for good (a locked lab, say): say why, as the terminal did before tickets, and do not retry.
          term.writeln(`\r\n\x1b[31m${e.message}\x1b[0m`);
          setState("disconnected");
          setRetrying(false);
          return;
        }
        retryLater(); // the server is restarting, or the network dropped: try again like a dropped connection
        return;
      }
      if (disposed) return;
      const ws = new WebSocket(url);
      ws.binaryType = "arraybuffer";
      wsRef.current = ws;

      ws.onopen = () => {
        fitRef.current?.fit();
        ws.send(JSON.stringify({ type: "resize", cols: term.cols, rows: term.rows }));
        pingTimer = window.setInterval(() => ws.readyState === WebSocket.OPEN && ws.send('{"type":"ping"}'), 25000);
      };
      ws.onmessage = (ev) => {
        if (ev.data instanceof ArrayBuffer) {
          term.write(new Uint8Array(ev.data), scanOutput);
          return;
        }
        const msg = JSON.parse(ev.data);
        if (msg.type === "status" && msg.message === "connected") {
          // Every connection is a brand new shell. Clear what the previous one left on screen,
          // otherwise its last prompt stays there and the new prompt lands next to it.
          term.reset();
          scan.current.next = 0;
          prompted.current = false;
          window.clearTimeout(promptTimer);
          promptTimer = window.setTimeout(() => { prompted.current = true; }, 5000); // a prompt that looks like no other
          setState("connected");
          tries = 0;
          setRetrying(false);
          onConnectedRef.current();
          // No auto focus: the lesson keeps the keyboard (arrow keys move between steps).
        } else if (msg.type === "exit") {
          shellExited = true;
        } else if (msg.type === "error") {
          term.writeln(`\r\n\x1b[31m${msg.message}\x1b[0m`);
          shellExited = true;
        }
      };
      ws.onclose = () => {
        window.clearInterval(pingTimer);
        if (disposed) return;
        setState("disconnected");
        // A dropped connection keeps retrying with growing gaps (owner, 30 November: after a server restart, which
        // takes 10 to 20 seconds, the single retry after 2 s failed and the terminal stayed "Disconnected."). About ten
        // minutes in all; a shell that exited (or a stopped machine) does not retry.
        if (!shellExited) {
          retryLater();
        } else {
          setRetrying(false);
        }
      };
    };
    void connect();

    return () => {
      disposed = true;
      window.clearTimeout(retryTimer);
      window.clearTimeout(promptTimer);
      window.clearInterval(pingTimer);
      wsRef.current?.close();
      wsRef.current = null;
    };
  }, [labId, enabled, connectKey, manualKey]);

  return (
    <div className="terminal-pane">
      <div className="terminal-body">
        {state === "connecting" && enabled && <span className="terminal-connecting muted small">Connecting...</span>}
        {tabLeaves && <span className="terminal-connecting muted small" role="status">Tab leaves the terminal now (Ctrl+M: Tab completes again)</span>}
        <div ref={hostRef} className="terminal-host" />
        {state === "disconnected" && (
          <div className="terminal-overlay">
            {enabled ? (
              <>
                {retrying ? "Reconnecting..." : "Disconnected."}{" "}
                <button className="btn btn-small" onClick={() => setManualKey((k) => k + 1)}>Reconnect</button>
              </>
            ) : starting ? (
              "Your machine is starting..."
            ) : (
              "Machine is stopped. Start it to use the terminal."
            )}
          </div>
        )}
      </div>
    </div>
  );
});

export default TerminalPane;
