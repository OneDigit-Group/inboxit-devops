import argparse
import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener
from uuid import UUID

API = "https://api.inboxit.wtf/api/v2"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


OPENER = build_opener(NoRedirect())


def request(path, body=None, request_id=None):
    headers = {
        "Authorization": "Bearer " + os.environ["INBOXIT_API_KEY"],
        "X-Workspace-Id": str(UUID(os.environ["INBOXIT_WORKSPACE_ID"])),
    }
    payload = None
    if body is not None:
        payload = json.dumps(body).encode()
        headers.update({"Content-Type": "application/json", "Idempotency-Key": request_id})
    with OPENER.open(Request(API + path, data=payload, headers=headers), timeout=10) as response:
        return json.load(response)


def main():
    parser = argparse.ArgumentParser(description="Check for an email in InboxIt")
    parser.add_argument("--request-id", required=True)
    args = parser.parse_args()
    inbox = request("/testing/inboxes", {"name": "Signup test", "ttl_seconds": 3600}, args.request_id)
    print(f"Sandbox recipient: {inbox['address']}")
    input("Send a test email once the Sandbox is active, then press Enter. ")
    inbox_id = UUID(inbox["id"])
    messages = request(f"/inboxes/{inbox_id}/messages?limit=20")["messages"]
    print(f"Messages in this page: {len(messages)}")
    if not messages:
        raise SystemExit("No messages yet. Check the recipient and retry in a moment.")


if __name__ == "__main__":
    try:
        main()
    except HTTPError as error:
        raise SystemExit(f"InboxIt returned HTTP {error.code}") from None
    except (URLError, TimeoutError):
        raise SystemExit("Could not reach the InboxIt API.") from None
    except (KeyError, ValueError):
        raise SystemExit("Check INBOXIT_API_KEY and the workspace and inbox UUIDs.") from None
