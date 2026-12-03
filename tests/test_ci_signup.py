import contextlib
import io
import json
import os
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

import ci_signup

INBOX = "e68fe7bc-9813-4b54-b018-6e68935b96ca"
RUN = "87555f2b-e7aa-44c7-8689-557e8dfa43a3"


class FakeClient:
    def __init__(self, final="matched", text="Welcome to your account"):
        self.events = []
        self.final = final
        self.text = text

    def request(self, method, path, body=None, request_id=None):
        self.events.append((method, path, body))
        if (method, path) == ("POST", "/testing/inboxes"):
            return {"id": INBOX, "address": "sample@example.test"}
        if (method, path) == ("GET", "/testing/inboxes"):
            return {"inboxes": [{"id": INBOX, "status": "active"}]}
        if path.endswith("/wait"):
            return {"id": RUN, "status": "waiting"}
        if path == f"/testing/runs/{RUN}":
            return {"status": self.final, "message": {"text": self.text}}
        if method == "DELETE":
            return {"deleted": True}
        raise AssertionError((method, path))


class SignupCheckTests(unittest.TestCase):
    def test_trigger_receives_address_without_the_inbox_reading_key(self):
        with patch.dict(os.environ, {"INBOXIT_API_KEY": "test-secret"}), patch.object(ci_signup.subprocess, "run") as run:
            ci_signup.run_trigger(["test-app"], "sample@example.test", 30)
        self.assertEqual(run.call_args.kwargs["env"]["INBOXIT_TEST_ADDRESS"], "sample@example.test")
        self.assertNotIn("INBOXIT_API_KEY", run.call_args.kwargs["env"])

    def test_wait_is_created_before_trigger_and_inbox_is_cleaned_up(self):
        client = FakeClient()

        def trigger(command, address, timeout):
            self.assertEqual(client.events[-1][1], f"/testing/inboxes/{INBOX}/wait")
            self.assertEqual(address, "sample@example.test")
            client.events.append(("TRIGGER", command, timeout))

        with contextlib.redirect_stdout(io.StringIO()):
            ci_signup.check_signup(client, "Verify", "Welcome", 30, ["test-app"], trigger=trigger, sleep=lambda _: None)
        self.assertEqual(client.events[-1][:2], ("DELETE", f"/testing/inboxes/{INBOX}"))
        self.assertEqual(client.events[2][2], {"subject": "Verify", "timeout_seconds": 30})

    def test_wrong_content_fails_and_still_cleans_up(self):
        client = FakeClient(text="Different content")
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(ci_signup.ExampleError):
            ci_signup.check_signup(client, "Verify", "Welcome", 30, ["test-app"], trigger=lambda *_: None, sleep=lambda _: None)
        self.assertEqual(client.events[-1][:2], ("DELETE", f"/testing/inboxes/{INBOX}"))

    def test_timed_out_wait_is_a_failure(self):
        client = FakeClient(final="timed_out")
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(ci_signup.ExampleError):
            ci_signup.check_signup(client, "Verify", None, 30, ["test-app"], trigger=lambda *_: None, sleep=lambda _: None)
        self.assertEqual(client.events[-1][:2], ("DELETE", f"/testing/inboxes/{INBOX}"))

    def test_http_example_runs_the_trigger_after_starting_the_wait(self):
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_args):
                pass

            def respond(self, body, status=200):
                data = json.dumps(body).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                self.server.events.append(("POST", self.path, body))
                if self.path == "/api/v2/testing/inboxes":
                    if self.headers.get("Authorization") != "Bearer test-key" or not self.headers.get("Idempotency-Key"):
                        return self.respond({"error": "missing auth"}, 403)
                    return self.respond({"id": INBOX, "address": "sample@example.test"}, 201)
                if self.path == f"/api/v2/testing/inboxes/{INBOX}/wait":
                    self.server.waiting = True
                    return self.respond({"id": RUN, "status": "waiting"}, 201)
                if self.path == "/signup":
                    self.server.delivered = self.server.waiting and body.get("email") == "sample@example.test"
                    return self.respond({"accepted": True})
                self.respond({"error": "not found"}, 404)

            def do_GET(self):
                self.server.events.append(("GET", self.path, None))
                if self.path == "/api/v2/testing/inboxes":
                    return self.respond({"inboxes": [{"id": INBOX, "status": "active"}]})
                if self.path == f"/api/v2/testing/runs/{RUN}":
                    return self.respond({"status": "matched" if self.server.delivered else "waiting", "message": {"text": "Welcome"}})
                self.respond({"error": "not found"}, 404)

            def do_DELETE(self):
                self.server.events.append(("DELETE", self.path, None))
                self.respond({"deleted": True})

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        server.events, server.waiting, server.delivered = [], False, False
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        origin = f"http://127.0.0.1:{server.server_port}"
        trigger = Path(__file__).resolve().parents[1] / "examples" / "trigger_signup.py"
        try:
            with patch.object(ci_signup, "API", origin + "/api/v2"), patch.dict(os.environ, {"SIGNUP_URL": origin + "/signup"}):
                client = ci_signup.Client("test-key", INBOX)
                ci_signup.check_signup(client, "Verify", "Welcome", 10, [sys.executable, str(trigger)], sleep=lambda _: None)
            paths = [event[1] for event in server.events]
            self.assertLess(paths.index(f"/api/v2/testing/inboxes/{INBOX}/wait"), paths.index("/signup"))
            self.assertEqual(paths[-1], f"/api/v2/testing/inboxes/{INBOX}")
        finally:
            server.shutdown()
            server.server_close()
            thread.join()


if __name__ == "__main__":
    unittest.main()
