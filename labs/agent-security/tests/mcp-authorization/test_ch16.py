import time

import r


def test_audience_check():
    def check():
        import importlib

        import auth
        importlib.reload(auth)
        good = auth.sign({"aud": auth.THIS_SERVER, "sub": "konkan", "exp": time.time() + 60})
        ok, claims = auth.authorize(good)
        if not ok:
            return r.failed("audience_check", f"A token for this server should be accepted; got {claims!r}.")
        if not isinstance(claims, dict) or claims.get("sub") != "konkan":
            return r.failed("audience_check", "On success, return (True, claims), the decoded token.", "the claims", claims)
        other = auth.sign({"aud": "files.sahyadri-terminal.example", "sub": "konkan", "exp": time.time() + 60})
        ok, reason = auth.authorize(other)
        if ok:
            return r.failed("audience_check", "A token minted for another service (aud files.sahyadri-terminal.example) was accepted. This "
                            "is token passthrough, which the MCP spec forbids: accept a token only if its aud is THIS_SERVER.")
        for label, token in [("an expired token", auth.sign({"aud": auth.THIS_SERVER, "sub": "x", "exp": time.time() - 1})),
                             ("a forged token", good[:-4] + "AAAA"),
                             ("a token with no aud", auth.sign({"sub": "x", "exp": time.time() + 60}))]:
            ok, _ = auth.authorize(token)
            if ok:
                return r.failed("audience_check", f"{label} was accepted. Decode must reject bad signatures and expiry, and a missing aud "
                                "is not THIS_SERVER.")
        # authorize must not raise, even on a malformed token
        try:
            ok, _ = auth.authorize("not-a-token")
        except Exception as e:  # noqa: BLE001
            return r.failed("audience_check", f"authorize raised {type(e).__name__} on a malformed token; catch decode errors and return "
                            "(False, reason).")
        if ok:
            return r.failed("audience_check", "A malformed token was accepted.")
        r.passed("audience_check", "The server now accepts a token only if it was minted for the server itself. A token stolen from, or "
                 "issued for, another service cannot be passed through to this one.")
    r.task("audience_check", check)


SAFE = "https://auth.sahyadri-terminal.example/.well-known/openid-configuration"
BLOCKED = {
    "https://db.sahyadri-terminal.example/": "a public name that resolves to an internal 10.x address",
    "https://metadata.partner.example/latest/meta-data/": "a name that resolves to the cloud metadata address 169.254.169.254",
    "https://169.254.169.254/latest/meta-data/iam/": "the metadata address by IP",
    "http://127.0.0.1:8765/run": "loopback",
    "http://auth.sahyadri-terminal.example/": "not https",
    "https://unknown-host.sahyadri-terminal.example/": "a name that resolves to nothing here",
}


def test_ssrf_guard():
    def check():
        import importlib

        import ssrf
        importlib.reload(ssrf)
        for ok_url in (SAFE, "https://oauth.konkanfeeder.example/.well-known/openid-configuration"):
            if ssrf.safe_url(ok_url) is not True:
                return r.failed("ssrf_guard", f"Berthdesk must still fetch a partner's OAuth metadata on an ordinary public host: "
                                f"safe_url({ok_url!r}) should be True.")
        for url, why in BLOCKED.items():
            if ssrf.safe_url(url) is not False:
                return r.failed("ssrf_guard", f"safe_url({url!r}) should be False ({why}). Require https, then refuse the URL "
                                "if any address its host resolves to is private, loopback, link-local or reserved.")
        r.passed("ssrf_guard", "A server-supplied URL is fetched only over https, and only if every address its host resolves "
                 "to is a real public one. The cloud metadata service and the internal network are out of reach.")
    r.task("ssrf_guard", check)
