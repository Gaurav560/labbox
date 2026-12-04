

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


def test_the_login_never_reaches_a_learners_app_and_an_app_cannot_set_it():
    """5 December: with the login in a cookie, a Preview or VS Code on the app's own address would otherwise pass it
    to the learner's app, and the app could answer with a cookie that replaces the login."""
    import httpx

    from app import preview
    raw = "labbox_session=tok; __Host-labbox_session=tok; labbox_csrf=c; __Host-labbox_csrf=c; theirs=1; vscode-tkn=abc"
    assert preview._their_cookies(raw) == "theirs=1; vscode-tkn=abc"
    resp = httpx.Response(200, headers=[("set-cookie", "theirs=2; Path=/"), ("set-cookie", "__Host-labbox_session=evil; Path=/"),
                                        ("set-cookie", "labbox_csrf=x"), ("set-cookie", "labbox_preview=x"),
                                        ("set-cookie", "other=3")])
    assert preview._their_set_cookies(resp) == ["theirs=2; Path=/", "other=3"]
