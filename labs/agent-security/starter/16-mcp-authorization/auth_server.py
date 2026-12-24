"""Sahyadri's authorization server, https://auth.sahyadri-terminal.example: the one place where people sign in. It issues the
access tokens for every service of the terminal. The sign-in itself is simulated (nobody types a password in this lab); the
tokens, and the rules for exchanging one, are the ones that you would meet in a real one."""
import time

import auth

ISSUER = "https://auth.sahyadri-terminal.example"
BERTHDESK = "https://berthdesk.sahyadri-terminal.example"
FILES = "https://files.sahyadri-terminal.example"


def issue(person, app, resource, scope, **more):
    """The token that an app gets once a person has signed in and allowed it: for one service, for five minutes."""
    return auth.sign({"iss": ISSUER, "sub": person, "client_id": app, "aud": resource, "scope": scope,
                      "exp": int(time.time()) + 300, **more})


def exchange(token, service, resource, scope):
    """Token exchange (RFC 8693): a service hands in the token that it received, and gets one for the next service. The new
    token speaks for the same person, never allows more than the old one, and says in "act" who is acting for her.
    (service is whoever asks. A real authorization server makes it prove that first, with a key of its own.)"""
    claims = auth.decode(token)
    if claims["aud"] != service:
        return {"error": f"invalid_request: this token was not issued for {service}"}
    if not set(scope.split()) <= set(claims["scope"].split()):
        return {"error": f"invalid_scope: {claims['sub']} allowed only \"{claims['scope']}\""}
    return {"access_token": issue(claims["sub"], claims["client_id"], resource, scope, act={"sub": service})}
