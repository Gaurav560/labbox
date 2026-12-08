# Upgrading VS Code in the labs

Learners' VS Code is openvscode-server (Gitpod's open-source build of VS Code), downloaded by `scripts/openvscode.sh`
into `/srv/labbox/openvscode/openvscode-server-<version>-linux-x64/` and mounted read-only into every lab machine. `current` is a symlink to the
version in use, so an upgrade sits beside the old one and a rollback is one symlink. The pinned version is the
`VERSION` line in the script (v1.109.5, February 2026, the newest release on 9 December 2026).

Do this about once a quarter, or when a security fix is announced. Never on a launch day.

## 1. Is there a new release?

```
gh api repos/gitpod-io/openvscode-server/releases/latest --jq '.tag_name + " " + .published_at'
```

Read its release notes and VS Code's own notes for that version. Look for: changes to the workbench's HTML (our bridge
script reads it), webviews, the `--connection-token` / `--server-base-path` options, and the product.json fields the
script edits (`extensionsGallery`).

## 2. Try it on the laptop

```
OPENVSCODE_VERSION=vX.Y.Z scripts/openvscode.sh     # downloads beside the old one and points `current` at it
scripts/restart_backend.sh
```

Then check, in this order:

1. `cd backend && .venv/bin/pytest tests/test_ide_docker.py tests/test_ide_origin.py tests/test_preview.py tests/test_text_size.py`
2. `cd frontend && npx playwright test e2e/editor.spec.ts e2e/jarvis-screen.spec.ts` (both designs; Ukiyo with
   `LABBOX_URL=http://localhost:5174`).
3. By hand, in a coding lab with VS Code: the file opens, typing saves, the terminal works, the Python extension
   underlines an error, the Extensions view shows no marketplace, JetBrains Mono is the font, light and dark follow
   the site, and Jarvis's "see my screen" names the open file and line (that is `backend/app/static/ide_bridge.js`,
   which reads `.monaco-editor`, `.view-lines > .view-line` and `.breadcrumbs-control`: fix its selectors first if
   VS Code renamed them).
4. Phone width: labs still start no machine and show no editor.

If anything fails and cannot be fixed the same day: `ln -sfn openvscode-server-v1.109.5-linux-x64 /srv/labbox/openvscode/current`
(the old version is still there) and restart the backend.

## 3. Pin it

Change the default in the `VERSION=` line of `scripts/openvscode.sh`, this file's first paragraph, a CHANGELOG entry,
and one commit.

## 4. The server

After the commit is live (the Deploy workflow), on the server (`deploy/aws/server ssh`):

```
cd /srv/labbox/prod/src && IDE_DIR=/srv/labbox/openvscode scripts/openvscode.sh
deploy/laptop/prod restart
```

Open a coding lab on labs.telusko.com and repeat check 3 quickly. Learners with VS Code open keep the old version until
their page reloads. Keep the previous version's folder for a week, then delete it.
