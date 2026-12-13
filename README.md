<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/inboxit-dark.svg">
  <img alt="InboxIt" src="assets/inboxit-light.svg" width="180">
</picture>

# InboxIt DevOps

Create a temporary Sandbox inbox and confirm that an email from your app arrived.

Website: [InboxIt DevOps](https://inboxit.wtf/devops/) · [Free email testing inbox](https://inboxit.wtf/tools/email-testing/)

[Watch the 81-second product demo](assets/inboxit-devops-walkthrough.mp4) — a narrated walkthrough of inbox setup, sample email delivery, and the CI example in an isolated local sandbox. [Download captions](assets/inboxit-devops-walkthrough.srt).

## Quickstart

You’ll need Python 3.9+ and an InboxIt workspace. Create a key with the `inboxes:create` and `messages:read` scopes.

```sh
export INBOXIT_API_KEY="YOUR_WORKSPACE_API_KEY"
export INBOXIT_WORKSPACE_ID="YOUR_WORKSPACE_UUID"
python3 quickstart.py --request-id signup-smoke-001
```

Wait for the Sandbox to become active, send a test email to the printed address, then press Enter. A successful test reports at least one message. Reuse the request ID to check the same inbox or retry an uncertain creation. Sandboxes created by the example expire after one hour.

## Check a signup email in CI

[`ci_signup.py`](ci_signup.py) creates a temporary inbox, waits until it is active, starts a subject-filtered wait **before** running your application’s signup trigger, and checks the returned message. It deletes the inbox afterward; if cleanup fails, the one-hour TTL still applies. The script uses Python’s standard library and exits nonzero on a failed trigger, timeout, or content mismatch.

Create a workspace API key with `inboxes:create`, `inboxes:read`, and `messages:read`. Set `INBOXIT_API_KEY` and `INBOXIT_WORKSPACE_ID` as above. Configure `SIGNUP_URL` to point to a staging signup endpoint that accepts `POST` JSON with an `email` field and sends the test message. Then run:

```sh
export SIGNUP_URL="https://staging.example.com/signup"
python3 ci_signup.py --subject "Verify your account" --expected-text "Welcome" --timeout 120 -- python3 examples/trigger_signup.py
```

The trigger receives the address in `INBOXIT_TEST_ADDRESS`. Replace [`examples/trigger_signup.py`](examples/trigger_signup.py) with your app’s own test command if its signup endpoint has different requirements. The InboxIt test key is not passed to that command; configure any app-specific credentials separately. Use a staging account and a fresh run per test. The optional expected text is a plain-text substring—do not put secrets or verification codes in command arguments or CI logs. Email content and links are untrusted; this example does not open links or complete account verification for you.

[`examples/github-actions.yml`](examples/github-actions.yml) is a copyable GitHub Actions template. Put the scoped key in the `INBOXIT_TEST_API_KEY` repository secret, the workspace UUID in the `INBOXIT_WORKSPACE_ID` repository variable, and the staging URL in `STAGING_SIGNUP_URL`. Copy the example scripts into your app repository or check out this repository separately. Do not expose secrets to untrusted pull requests.

## Troubleshooting

- **401 or 403** — Check the key, workspace, and scopes.
- **409 reading messages** — Wait for inbox provisioning to finish.
- **Zero messages** — Confirm the receiving address and check delivery at the sender.

[Sandbox testing](https://docs.inboxit.wtf/resources/docs/testing/) · [SMTP](https://docs.inboxit.wtf/resources/docs/smtp/)

If the example helped, star this repository and follow [OneDigit Group](https://github.com/OneDigit-Group). Report example issues with the expected result and HTTP status. Keep keys and email contents out of issue reports.
