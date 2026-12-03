"""Check a signup email with a temporary InboxIt inbox and a user-supplied trigger."""

import argparse
import json
import os
import subprocess
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener
from uuid import UUID, uuid4

API = "https://api.inboxit.wtf/api/v2"


class ExampleError(Exception):
    """An expected failure with a message safe to show in CI logs."""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Client:
    def __init__(self, key, workspace_id):
        if not key:
            raise ExampleError("Set INBOXIT_API_KEY to a scoped workspace key.")
        self.key = key
        self.workspace_id = str(UUID(workspace_id))
        self.opener = build_opener(NoRedirect())

    def request(self, method, path, body=None, request_id=None):
        headers = {
            "Authorization": "Bearer " + self.key,
            "X-Workspace-Id": self.workspace_id,
        }
        payload = None
        if body is not None:
            payload = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        if request_id:
            headers["Idempotency-Key"] = request_id
        try:
            request = Request(API + path, data=payload, headers=headers, method=method)
            with self.opener.open(request, timeout=15) as response:
                return json.load(response)
        except HTTPError as error:
            raise ExampleError(f"InboxIt returned HTTP {error.code} for {method} {path}.") from None
        except (URLError, TimeoutError):
            raise ExampleError("Could not reach the InboxIt API.") from None


def run_trigger(command, address, timeout):
    env = os.environ.copy()
    # The trigger only needs the destination address, not the inbox-reading key.
    env.pop("INBOXIT_API_KEY", None)
    env["INBOXIT_TEST_ADDRESS"] = address
    try:
        subprocess.run(command, env=env, check=True, timeout=timeout)
    except subprocess.CalledProcessError as error:
        raise ExampleError(f"The signup trigger exited with code {error.returncode}.") from None
    except (OSError, subprocess.TimeoutExpired):
        raise ExampleError("The signup trigger could not run or timed out.") from None


def check_signup(client, subject, expected_text, timeout, command, *, trigger=run_trigger, sleep=time.sleep):
    inbox = client.request(
        "POST", "/testing/inboxes",
        {"name": "CI signup check", "ttl_seconds": 3600},
        request_id="ci_" + uuid4().hex,
    )
    inbox_id = str(UUID(inbox["id"]))
    address = inbox["address"]
    try:
        provision_deadline = time.monotonic() + 90
        while True:
            boxes = client.request("GET", "/testing/inboxes")["inboxes"]
            current = next((box for box in boxes if box["id"] == inbox_id), None)
            if current and current["status"] == "active":
                break
            if current and current["status"] in {"disabled", "failed"}:
                raise ExampleError("The temporary inbox could not be activated.")
            if time.monotonic() >= provision_deadline:
                raise ExampleError("Timed out waiting for the temporary inbox to become active.")
            sleep(2)

        # A wait snapshots the mailbox. Start it before the application sends.
        run = client.request(
            "POST", f"/testing/inboxes/{inbox_id}/wait",
            {"subject": subject, "timeout_seconds": timeout},
        )
        run_id = str(UUID(run["id"]))
        deadline = time.monotonic() + timeout + 5
        print("Temporary inbox ready. Running the signup trigger.", flush=True)
        trigger(command, address, timeout)
        while True:
            result = client.request("GET", f"/testing/runs/{run_id}")
            status = result["status"]
            if status == "matched":
                if expected_text and expected_text not in result.get("message", {}).get("text", ""):
                    raise ExampleError("The matching email did not contain the expected text.")
                print("A matching signup email arrived.")
                return
            if status in {"timed_out", "cancelled"} or time.monotonic() >= deadline:
                raise ExampleError("No matching email arrived before the wait ended.")
            if status != "waiting":
                raise ExampleError(f"Unexpected test-run status: {status!r}.")
            sleep(2)
    finally:
        try:
            client.request("DELETE", f"/testing/inboxes/{inbox_id}")
        except Exception:
            print("Warning: cleanup failed; the temporary inbox expires automatically.", file=sys.stderr)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--subject", required=True, help="Case-insensitive subject substring to match")
    parser.add_argument("--expected-text", help="Optional non-secret text expected in the plain-text body")
    parser.add_argument("--timeout", type=int, default=120, help="Wait in seconds (1–300)")
    parser.add_argument("command", nargs=argparse.REMAINDER, help="Trigger command after --")
    args = parser.parse_args(argv)
    if not 1 <= args.timeout <= 300:
        parser.error("--timeout must be between 1 and 300 seconds")
    if not args.subject.strip() or len(args.subject) > 200:
        parser.error("--subject must contain 1–200 characters")
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command:
        parser.error("provide a signup trigger command after --")
    try:
        client = Client(os.environ.get("INBOXIT_API_KEY", ""), os.environ.get("INBOXIT_WORKSPACE_ID", ""))
        check_signup(client, args.subject, args.expected_text, args.timeout, command)
    except (ExampleError, ValueError, KeyError, json.JSONDecodeError) as error:
        print(f"Email check failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
