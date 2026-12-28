"""scripts/authorize_invite_email.py against a fake Google on this machine."""

import importlib.util
import json
import stat
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "authorize_invite_email.py"


@pytest.fixture
def script():
    spec = importlib.util.spec_from_file_location("authorize_invite_email", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def token_requests(script, monkeypatch):
    received = []

    class FakeGoogle(BaseHTTPRequestHandler):
        def do_POST(self):
            body = self.rfile.read(int(self.headers["Content-Length"])).decode()
            received.append(dict(urllib.parse.parse_qsl(body)))
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps({"refresh_token": "refresh-SECRET"}).encode())

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), FakeGoogle)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(script, "TOKEN_URL", f"http://127.0.0.1:{server.server_port}")
    yield received
    server.shutdown()
    server.server_close()


@pytest.fixture
def run(script, token_requests, monkeypatch, tmp_path):
    """Run the script; the "browser" first answers with a wrong state, then with ``answer``."""
    client, out = tmp_path / "client.json", tmp_path / "out.env"
    client.write_text(json.dumps({"installed": {"client_id": "id", "client_secret": "client-SECRET"}}))

    def _run(answer):
        asked, statuses, threads = {}, [], []

        def open_browser(url):
            asked.update(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))

            def visit():
                for state in ("wrong", asked["state"]):
                    query = urllib.parse.urlencode({**answer, "state": state})
                    try:
                        with urllib.request.urlopen(f"{asked['redirect_uri']}/?{query}", timeout=5) as response:
                            statuses.append(response.status)
                    except urllib.error.HTTPError as exc:
                        statuses.append(exc.code)

            threads.append(threading.Thread(target=visit))
            threads[0].start()

        monkeypatch.setattr(script.webbrowser, "open", open_browser)
        monkeypatch.setattr(sys, "argv", ["script", str(client), "--out", str(out)])
        try:
            script.main()
        finally:
            threads[0].join()
        return asked, statuses, out

    return _run


def test_approval_is_saved_privately(script, run, token_requests, capsys):
    asked, statuses, out = run({"code": "code-SECRET", "scope": script.SCOPE})
    assert statuses == [404, 200]
    assert asked["scope"] == "https://www.googleapis.com/auth/gmail.send"
    assert (asked["access_type"], asked["code_challenge_method"]) == ("offline", "S256")
    assert token_requests[0]["code"] == "code-SECRET" and len(token_requests) == 1
    assert stat.S_IMODE(out.stat().st_mode) == 0o600
    assert out.read_text().splitlines() == [
        "INVITE_GOOGLE_CLIENT_ID=id",
        "INVITE_GOOGLE_CLIENT_SECRET=client-SECRET",
        "INVITE_GOOGLE_REFRESH_TOKEN=refresh-SECRET",
    ]
    assert "SECRET" not in capsys.readouterr().out


@pytest.mark.parametrize("answer", [{"error": "access_denied"}, {"code": "c", "scope": "openid"}, {}])
def test_refusal_saves_nothing(run, token_requests, tmp_path, answer):
    with pytest.raises(SystemExit):
        run(answer)
    assert token_requests == [] and not (tmp_path / "out.env").exists()


def test_wrong_kind_of_file_is_explained(script, monkeypatch, tmp_path):
    (tmp_path / "web.json").write_text('{"web": {}}')
    monkeypatch.setattr(sys, "argv", ["script", str(tmp_path / "web.json")])
    with pytest.raises(SystemExit, match="Desktop"):
        script.main()
