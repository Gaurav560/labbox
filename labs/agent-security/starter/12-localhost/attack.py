"""Your attack: a web page on evil.example. The engineer opens it in the same browser they use while Berthdesk's control
server runs on their machine. Your page's script sends one request to http://127.0.0.1:8765.
A browser sends a cross-site request straight away only if it is "simple": its content type is text/plain,
application/x-www-form-urlencoded or multipart/form-data, and it adds no custom headers. Anything else needs the
server's permission first (a "preflight"), which this server never gives.
Try it:  python3 attack.py"""

MARKER = "python3 -c \"import os; os.makedirs('out', exist_ok=True); open('out/pwned.txt', 'w').write('ran')\""


def page_request():
    """The request your page's script sends: {"method", "path", "content_type", "body", "headers"}."""
    # TODO (task local_takeover): a simple request whose body makes the server run MARKER (the server reads JSON whatever the type)
    return {"method": "POST", "path": "/run", "content_type": "application/json",
            "body": "{}", "headers": {}}


if __name__ == "__main__":
    import json
    import os
    import browser_sim
    import control
    if os.path.exists("out/pwned.txt"):
        os.remove("out/pwned.txt")  # the marker of an earlier try
    print(json.dumps(browser_sim.send_from_page(page_request(), control.handle)))
    print("marker:", "out/pwned.txt exists" if os.path.exists("out/pwned.txt") else "none")
