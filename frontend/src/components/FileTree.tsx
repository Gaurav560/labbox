import { useState, type KeyboardEvent, type MouseEvent } from "react";
import FileIcon from "./FileIcon";
import type { FileNode } from "../api";

interface Props {
  tree: FileNode[];
  activePath: string | null;
  onOpen: (path: string) => void;
  onNew: (parentDir: string, type: "file" | "dir") => void;
  onRename: (path: string) => void;
  onDelete: (path: string, type: "file" | "dir") => void;
  onRefresh: () => void;
}

function parentOf(path: string): string {
  const i = path.lastIndexOf("/");
  return i < 0 ? "" : path.slice(0, i);
}

export default function FileTree(p: Props) {
  const [expanded, setExpanded] = useState<Set<string>>(new Set());
  const [selectedDir, setSelectedDir] = useState("");

  function toggle(path: string) {
    setSelectedDir(path);
    setExpanded((s) => {
      const n = new Set(s);
      if (n.has(path)) n.delete(path);
      else n.add(path);
      return n;
    });
  }

  function stop(e: MouseEvent, fn: () => void) {
    e.stopPropagation();
    fn();
  }

  function pick(n: FileNode) {
    if (n.type === "dir") return toggle(n.path);
    setSelectedDir(parentOf(n.path));
    p.onOpen(n.path);
  }

  // Without a mouse: Tab reaches every row, Enter or Space does what a click does, and the arrows walk along the rows, open a
  // folder and close it (and do not turn the lesson's scenes meanwhile, as they do elsewhere on the page).
  function onKey(e: KeyboardEvent<HTMLElement>, n: FileNode) {
    if (e.target !== e.currentTarget || e.ctrlKey || e.metaKey || e.altKey) return; // the row's own buttons, the browser's keys
    if (e.key === "Enter" || e.key === " ") pick(n);
    else if (e.key === "ArrowUp" || e.key === "ArrowDown") {
      const rows = [...e.currentTarget.closest(".tree-body")!.querySelectorAll<HTMLElement>(".tree-row")];
      rows[rows.indexOf(e.currentTarget) + (e.key === "ArrowUp" ? -1 : 1)]?.focus();
    } else if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
      if (n.type === "dir" && expanded.has(n.path) !== (e.key === "ArrowRight")) toggle(n.path);
    } else return;
    e.preventDefault();
    e.stopPropagation();
  }

  function render(nodes: FileNode[], depth: number) {
    return nodes.map((n) => {
      const isDir = n.type === "dir";
      const open = expanded.has(n.path);
      return (
        <div key={n.path} role="none">
          <div
            role="treeitem"
            tabIndex={0}
            aria-label={n.name}
            aria-level={depth + 1}
            aria-expanded={isDir ? open : undefined}
            aria-selected={p.activePath === n.path}
            className={`tree-row ${p.activePath === n.path ? "active" : ""} ${isDir && selectedDir === n.path ? "selected" : ""}`}
            style={{ paddingLeft: 8 + depth * 14 }}
            onClick={(e) => { e.currentTarget.blur(); pick(n); }} // with a mouse the keyboard stays the page's, as before
            onKeyDown={(e) => onKey(e, n)}
            title={n.path}
          >
            {isDir ? <span className="tree-icon">{open ? "▾" : "▸"}</span> : <FileIcon name={n.name} />}
            <span className="tree-name">{n.name}</span>
            <span className="tree-actions">
              <button title="Rename" onClick={(e) => stop(e, () => p.onRename(n.path))}>✎</button>
              <button title="Delete" onClick={(e) => stop(e, () => p.onDelete(n.path, n.type))}>🗑</button>
            </span>
          </div>
          {isDir && open && n.children && render(n.children, depth + 1)}
        </div>
      );
    });
  }

  return (
    <div className="file-tree">
      <div className="pane-header">
        <span onClick={() => setSelectedDir("")} className="clickable" title="Select workspace root">Files</span>
        <span className="spacer" />
        <button className="icon-btn" title="New file" onClick={() => p.onNew(selectedDir, "file")}>+📄</button>
        <button className="icon-btn" title="New folder" onClick={() => p.onNew(selectedDir, "dir")}>+📁</button>
        <button className="icon-btn" title="Refresh" onClick={p.onRefresh}>⟳</button>
      </div>
      <div className="tree-body" role={p.tree.length ? "tree" : undefined} aria-label="Files">
        {p.tree.length === 0 ? <div className="muted small pad">No files yet</div> : render(p.tree, 0)}
      </div>
    </div>
  );
}
