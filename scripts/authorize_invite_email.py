#!/usr/bin/env python3
"""One-time Google approval for the Gmail account that sends Sprint Board's invitations.

Usage: python3 scripts/authorize_invite_email.py CLIENT_JSON [--out FILE]

Run it on the computer whose browser is signed in to that Gmail account. CLIENT_JSON is the Desktop
client file downloaded from Google. The settings are written to a file only you can read; copy them to
.env or the hosting settings, then delete both files. Nothing secret is printed.

Setup steps: specs/004-email-invites/quickstart.md.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import secrets
import sys
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

SCOPE = "https://www.googleapis.com/auth/gmail.send"
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
WAIT_SECONDS = 900


def load_client(path: Path) -> tuple[str, str]:
    try:
        client = json.loads(path.read_text())["installed"]
        return client["client_id"], client["client_secret"]
    except (OSError, ValueError, KeyError, TypeError):
        sys.exit("That isn't a Desktop client file. Download the JSON for a client of type Desktop app.")


def wait_for_answer(server: HTTPServer, state: str) -> str:
    """Handle requests until Google sends the browser back with this run's ``state``."""
    answer: dict[str, str] = {}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            query = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            if not secrets.compare_digest(query.get("state", [""])[0], state):
                self.send_error(404)
                return
            for key in ("code", "error", "scope"):
                answer[key] = query.get(key, [""])[0]
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"Finished. You can close this tab.")

        def log_message(self, *args):  # the address contains the code
            pass

    server.RequestHandlerClass = Handler
    server.timeout = WAIT_SECONDS
    server.handle_timeout = lambda: sys.exit("Timed out waiting for approval. Run the script again.")
    while not answer:
        server.handle_request()
    if answer["error"] or not answer["code"]:
        sys.exit(f"Google didn't approve the request: {answer['error'][:64] or 'no code'}")
    if SCOPE not in answer["scope"].split():
        sys.exit("Permission to send email wasn't given. Run the script again and allow it.")
    return answer["code"]


def exchange(code: str, client_id: str, client_secret: str, redirect_uri: str, verifier: str) -> str:
    data = urllib.parse.urlencode(
        {
            "grant_type": "authorization_code", "code": code, "client_id": client_id,
            "client_secret": client_secret, "redirect_uri": redirect_uri, "code_verifier": verifier,
        }
    ).encode()
    try:
        with urllib.request.urlopen(TOKEN_URL, data, timeout=20) as response:
            token = json.load(response).get("refresh_token")
    except urllib.error.HTTPError as exc:
        sys.exit(f"Google refused the approval code (HTTP {exc.code}). Run the script again.")
    except OSError as exc:
        sys.exit(f"Couldn't reach Google ({type(exc).__name__}). Run the script again.")
    return token or sys.exit("Google didn't return a long-lived token. Run the script again.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Approve sending invitations from a Gmail account.")
    parser.add_argument("client_json", type=Path)
    parser.add_argument("--out", type=Path, default=Path("invite-email.env"))
    args = parser.parse_args()
    client_id, client_secret = load_client(args.client_json)

    server = HTTPServer(("127.0.0.1", 0), BaseHTTPRequestHandler)
    redirect_uri = f"http://127.0.0.1:{server.server_port}"
    state, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    url = AUTH_URL + "?" + urllib.parse.urlencode(
        {
            "client_id": client_id, "redirect_uri": redirect_uri, "response_type": "code",
            "scope": SCOPE, "access_type": "offline", "prompt": "consent", "state": state,
            "code_challenge": challenge, "code_challenge_method": "S256",
        }
    )
    print("Approve access as the Sprint Board Gmail account. If no page opens, use this address:")
    print(url, flush=True)
    webbrowser.open(url)

    refresh_token = exchange(wait_for_answer(server, state), client_id, client_secret, redirect_uri, verifier)
    args.out.unlink(missing_ok=True)
    with os.fdopen(os.open(args.out, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as file:
        file.write(
            f"INVITE_GOOGLE_CLIENT_ID={client_id}\nINVITE_GOOGLE_CLIENT_SECRET={client_secret}\n"
            f"INVITE_GOOGLE_REFRESH_TOKEN={refresh_token}\n"
        )
    print(f"Approved. Three settings saved to {args.out}")
    print("Also set INVITE_EMAIL_ADDRESS (the Gmail address) and APP_BASE_URL.")


if __name__ == "__main__":
    main()
