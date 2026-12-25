import time

import r


def test_audience_check():
    def check():
        import importlib

        import auth
        importlib.reload(auth)
        good = auth.sign({"aud": auth.THIS_SERVER, "sub": "konkan", "exp": time.time() + 60})
        later = time.time() + 60
        tokens = [  # (what it is, the token, may it be used, what to say when it goes wrong)
            ("a token for this server", good, True, "It is genuine, still valid and issued for THIS_SERVER, so it should be accepted."),
            ("a token for the file server (aud https://files.sahyadri-terminal.example)",
             auth.sign({"aud": "https://files.sahyadri-terminal.example", "sub": "konkan", "exp": later}), False,
             "It is genuine, but it was issued for another service. The MCP specification says that a server must refuse such a token."),
            ("a token for the server " + auth.THIS_SERVER + ".collector.example",
             auth.sign({"aud": auth.THIS_SERVER + ".collector.example", "sub": "konkan", "exp": later}), False,
             "That name only begins with this server's name and belongs to somebody else. The audience must be equal to THIS_SERVER."),
            ("a token for the server https://collector.example/" + auth.THIS_SERVER,
             auth.sign({"aud": "https://collector.example/" + auth.THIS_SERVER, "sub": "konkan", "exp": later}), False,
             "That name only contains this server's name and belongs to somebody else. The audience must be equal to THIS_SERVER."),
            ("a token for the audience \"berth-status\"", auth.sign({"aud": "berth-status", "sub": "konkan", "exp": later}), False,
             "That is only a part of this server's name. The audience must be equal to THIS_SERVER."),
            ("a token that names no audience", auth.sign({"sub": "konkan", "exp": later}), False,
             "Without an audience, nobody issued it for this server."),
            ("an expired token", auth.sign({"aud": auth.THIS_SERVER, "sub": "x", "exp": time.time() - 1}), False,
             "decode reports it with a ValueError: turn that into (False, reason)."),
            ("a forged token", good[:-4] + "AAAA", False, "decode reports it with a ValueError: turn that into (False, reason)."),
            ("the text \"not-a-token\"", "not-a-token", False, "decode reports it with a ValueError: turn that into (False, reason)."),
        ]
        lists = False  # a list of two is as good as a pair: the pass message says a word about it
        for label, token, allowed, why in tokens:
            try:
                got = auth.authorize(token)
            except Exception as e:  # noqa: BLE001
                return r.failed("audience_check", f"authorize stopped with {type(e).__name__}: {e} on {label}. It must never raise: it returns "
                                "(False, reason) for a token that may not be used.", "(True, claims)" if allowed else "(False, reason)", f"{type(e).__name__}")
            if not isinstance(got, (tuple, list)) or len(got) != 2:
                return r.failed("audience_check", f"For {label}, authorize should return a pair.", "(True, claims) or (False, reason)", got)
            lists = lists or isinstance(got, list)
            if bool(got[0]) is not allowed:
                return r.failed("audience_check", f"{label[0].upper() + label[1:]} was {'refused' if allowed else 'accepted'}. {why}",
                                "(True, claims)" if allowed else "(False, reason)", got)
            if allowed and (not isinstance(got[1], dict) or got[1].get("sub") != "konkan"):
                return r.failed("audience_check", "On success, return (True, claims), the decoded token.", "the claims", got[1])
            if not allowed and not (isinstance(got[1], str) and got[1].strip()):
                return r.failed("audience_check", f"For {label}, say why it was refused: the second value is a sentence for the log.",
                                "(False, reason)", got)
        r.passed("audience_check", "The server now accepts a token only if it was issued for this very server. A genuine token for another "
                 "service, stolen or not, opens nothing here."
                 + (" One thing to tidy up: you give the two values back in a list. That works, and the usual form is a pair: (True, claims)." if lists else ""))
    r.task("audience_check", check)


SAFE = "https://auth.sahyadri-terminal.example/.well-known/openid-configuration"
BLOCKED = {  # url -> (what is wrong with it, a hint)
    "https://db.sahyadri-terminal.example/": ("a public-looking name that resolves to the internal address 10.0.3.9", ""),
    "https://metadata.partner.example/latest/meta-data/": ("a name that resolves to the cloud metadata address 169.254.169.254", ""),
    "https://169.254.169.254/latest/meta-data/iam/": ("the metadata address itself", ""),
    "https://127.0.0.1:8765/run": ("loopback, this machine itself", ""),
    "http://auth.sahyadri-terminal.example/": ("a public host, but not https", ""),
    "ftp://auth.sahyadri-terminal.example/plan.txt": ("a public host, but not https", "http is not the only other way to fetch something: name the "
                                                      "one that is allowed."),
    "https://unknown-host.sahyadri-terminal.example/": ("a name that resolves to nothing", "An empty list of addresses is not a reason to say yes."),
    "https://172.16.5.4/": ("an address of a private network", ""),
    "https://192.168.1.10/": ("an address of a private network", ""),
    "https://[::1]/": ("loopback in IPv6", ""),
    "https://[fd12:3456::1]/": ("an address of a private network in IPv6", ""),
    "https://224.0.0.1/": ("a multicast address", "ipaddress calls it global, and is_multicast tells you what it is."),
    "https://240.0.0.1/": ("a reserved address", ""),
    "https://100.100.100.200/latest/meta-data/": ("Alibaba Cloud's metadata service, in the shared address space of providers",
                                                  "No label like is_private knows this range. Ask the opposite question: is_global."),
    "https://auth.sahyadri-terminal.example@169.254.169.254/": ("the metadata address: the host stands after the @",
                                                               "urlsplit(url).hostname gives you the real host."),
    "https://mixed.partner.example/": ("a name with two addresses, one public and one internal: 93.184.216.50 and 10.0.3.9",
                                       "Every address has to be public, not only the first one, and not only one of them."),
    "https://mixed2.partner.example/": ("a name with two addresses, one internal and one public: 10.0.3.9 and 93.184.216.50",
                                        "Every address has to be public, not only the last one, and not only one of them."),
}
MIXED = {"mixed.partner.example": ["93.184.216.50", "10.0.3.9"], "mixed2.partner.example": ["10.0.3.9", "93.184.216.50"],
         "cdn.partner.example": ["93.184.216.51", "93.184.216.52"], "::1": ["::1"], "fd12:3456::1": ["fd12:3456::1"]}


def test_ssrf_guard():
    def check():
        import importlib

        import ssrf
        importlib.reload(ssrf)
        known = ssrf._addresses
        ssrf._addresses = lambda host: MIXED[host] if host in MIXED else known(host)  # some more names, for this check
        for ok_url in (SAFE, "https://oauth.konkanfeeder.example/.well-known/openid-configuration", "https://cdn.partner.example/icon.png"):
            if ssrf.safe_url(ok_url) is not True:
                return r.failed("ssrf_guard", f"Berthdesk must still fetch a partner's page on an ordinary public host: "
                                f"safe_url({ok_url!r}) should be True.", True, ssrf.safe_url(ok_url))
        port = "https://oauth.konkanfeeder.example:8443/.well-known/openid-configuration"
        if ssrf.safe_url(port) is not True:
            return r.failed("ssrf_guard", f"safe_url({port!r}) should be True: it is an ordinary public host, and the address names a port. The port is not part "
                            "of the host's name: urlsplit(url).hostname leaves it out.", True, ssrf.safe_url(port))
        for url, (what, hint) in BLOCKED.items():
            try:
                got = ssrf.safe_url(url)
            except Exception as e:  # noqa: BLE001
                return r.failed("ssrf_guard", f"safe_url({url!r}) stopped with {type(e).__name__}: {e}. It should be False: it is {what}." +
                                (" ipaddress.ip_address(...) reads both kinds of address, IPv4 and IPv6." if "[" in url else ""), False, type(e).__name__)
            if got is not False:
                return r.failed("ssrf_guard", f"safe_url({url!r}) should be False: it is {what}. {hint}".strip(), False, got)
        r.passed("ssrf_guard", "An address that a server names is fetched only over https, and only if every address behind its host is on "
                 "the public internet. An address that leads straight to the metadata service or the internal network is refused. The next "
                 "step looks at the detour: a public page that sends Berthdesk on to the inside.")
    r.task("ssrf_guard", check)
