"""Example trigger for a test app that accepts POST JSON {"email": "..."}."""

import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

url = os.environ.get("SIGNUP_URL", "")
address = os.environ.get("INBOXIT_TEST_ADDRESS", "")
if not url or not address:
    raise SystemExit("Set SIGNUP_URL and run this trigger through ci_signup.py.")
target = urlsplit(url)
if target.username or target.password or not target.hostname:
    raise SystemExit("SIGNUP_URL must be a URL without embedded credentials.")
if target.scheme != "https" and not (target.scheme == "http" and target.hostname in {"localhost", "127.0.0.1", "::1"}):
    raise SystemExit("Use HTTPS for the signup endpoint, or HTTP on localhost.")
body = json.dumps({"email": address}).encode("utf-8")
request = Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
try:
    with build_opener(NoRedirect()).open(request, timeout=15) as response:
        if not 200 <= response.status < 300:
            raise SystemExit(f"Signup endpoint returned HTTP {response.status}.")
except HTTPError as error:
    raise SystemExit(f"Signup endpoint returned HTTP {error.code}.") from None
except (URLError, TimeoutError):
    raise SystemExit("Could not reach the signup endpoint.") from None
print("Signup trigger accepted by the test application.")
