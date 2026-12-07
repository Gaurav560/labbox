"""The lab's text size menu reaches real VS Code through the start page (lb_fs / lb_ts)."""

import html
import json

from app import ide

PAGE = ('<html><head><meta id="vscode-workbench-web-configuration" data-settings="'
        + html.escape(json.dumps({"folderUri": "x"}), quote=True) + '"></head><body></body></html>')


def _config(page: str) -> dict:
    raw = page.split('data-settings="', 1)[1].split('"', 1)[0]
    return json.loads(html.unescape(raw))


def _defaults(page: str) -> dict:
    raw = page.split('data-settings="', 1)[1].split('"', 1)[0]
    return json.loads(html.unescape(raw))["configurationDefaults"]


def test_text_scale_is_clamped_and_forgiving():
    assert ide.text_scale(None) == 100
    assert ide.text_scale("130") == 130
    assert ide.text_scale("500") == 150
    assert ide.text_scale("10") == 80
    assert ide.text_scale("big") == 100


def test_start_page_gets_scaled_fonts():
    d = _defaults(ide.inject_defaults(PAGE, 120, 150))
    assert d["editor.fontSize"] == 18 and d["editor.lineHeight"] == 29
    assert d["terminal.integrated.fontSize"] == 21
    assert d["workbench.colorTheme"] == ide.SETTINGS["workbench.colorTheme"]


def test_default_size_keeps_the_settings():
    d = _defaults(ide.inject_defaults(PAGE))
    assert d["editor.fontSize"] == ide.SETTINGS["editor.fontSize"]
    # The restart stamp ignores text size, so changing it never restarts a running IDE.
    assert ide.SETTINGS["editor.fontSize"] == 15


def test_machine_settings_leave_font_sizes_to_the_start_page():
    # A settings.json value would beat the start page's defaults, so sizes are not written there.
    m = ide.machine_settings()
    assert not set(ide.SIZED) & set(m)
    assert m["workbench.colorTheme"] == ide.SETTINGS["workbench.colorTheme"]


def test_the_webview_address_is_a_setting(monkeypatch):
    """8 December: webviews need an address each ({{uuid}}); VS Code's default is Microsoft's. IDE_WEBVIEW_ENDPOINT, when
    set, replaces it (after a wildcard name and certificate exist)."""
    from app.config import get_settings

    page = PAGE.replace("</head>", '<script type="module" src="/ide/lab1/stable-abc/static/out/vs/code/browser/workbench/workbench.js"></script></head>')
    assert "webviewEndpoint" not in _config(ide.inject_defaults(page, origin="https://ide.example.org"))
    monkeypatch.setattr(get_settings(), "IDE_WEBVIEW_ENDPOINT", "https://{{uuid}}.webview.example.org{{base}}/out/vs/workbench/contrib/webview/browser/pre/")
    assert _config(ide.inject_defaults(page, origin="https://ide.example.org"))["webviewEndpoint"] == \
        "https://{{uuid}}.webview.example.org/ide/lab1/stable-abc/static/out/vs/workbench/contrib/webview/browser/pre/"


def test_vs_codes_own_static_files_are_served_from_the_install(tmp_path, monkeypatch):
    """8 December: a webview's service worker is fetched without our preview pass, so VS Code's program files load from
    the server's install without one; nothing outside out/, node_modules/ or extensions/ of that install."""
    from app.config import get_settings

    root = tmp_path / "current"
    (root / "out" / "vs").mkdir(parents=True)
    (root / "out" / "vs" / "sw.js").write_text("ok")
    (tmp_path / "secret.txt").write_text("no")
    monkeypatch.setattr(get_settings(), "IDE_DIR", tmp_path)
    c = "0" * 40
    assert ide.static_file(f"stable-{c}/static/out/vs/sw.js") == (root / "out" / "vs" / "sw.js").resolve()
    for bad in (f"stable-{c}/static/out/../../secret.txt", f"stable-{c}/static/bin/x", "static/out/vs/sw.js",
                f"stable-{c}/static/out/vs/missing.js", f"stable-{c[:-1]}/static/out/vs/sw.js"):
        assert ide.static_file(bad) is None, bad
