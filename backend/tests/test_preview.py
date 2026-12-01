

def test_other_sites_cookies_never_break_the_forwarded_cookie_header():
    """Owner, 1 December: VS Code gave "Internal Server Error" on labs.telusko.com: Telusko's analytics cookies came
    before or after ours, and dropping ours left " _ga=..." with a leading space, which the HTTP client refuses."""
    from app import preview
    raw = f"{preview.COOKIE}=secret; _ga=GA1.1.1833; _ga_8Q71=GS2.1.s17$o5; vscode-tkn=abc"
    assert preview._their_cookies(raw) == "_ga=GA1.1.1833; _ga_8Q71=GS2.1.s17$o5; vscode-tkn=abc"
    assert preview._their_cookies(f"_ga=1;{preview.COOKIE}=x") == "_ga=1"
    assert preview._their_cookies(f"{preview.COOKIE}=only") == ""
    h = preview._forward_headers({"cookie": raw, "host": "x"}, "/ide/lab")
    assert not h["cookie"].startswith(" ") and preview.COOKIE not in h["cookie"]
