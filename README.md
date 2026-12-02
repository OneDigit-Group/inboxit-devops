<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/inboxit-dark.svg">
  <img alt="InboxIt" src="assets/inboxit-light.svg" width="180">
</picture>

# InboxIt DevOps

Create a temporary Sandbox inbox and confirm that an email from your app arrived.

## Quickstart

You’ll need Python 3.9+ and an InboxIt workspace. Create a key with the `inboxes:create` and `messages:read` scopes.

```sh
export INBOXIT_API_KEY="YOUR_WORKSPACE_API_KEY"
export INBOXIT_WORKSPACE_ID="YOUR_WORKSPACE_UUID"
python3 quickstart.py --request-id signup-smoke-001
```

Wait for the Sandbox to become active, send a test email to the printed address, then press Enter. A successful test reports at least one message. Reuse the request ID to check the same inbox or retry an uncertain creation. Sandboxes created by the example expire after one hour.

## Troubleshooting

- **401 or 403** — Check the key, workspace, and scopes.
- **409 reading messages** — Wait for inbox provisioning to finish.
- **Zero messages** — Confirm the receiving address and check delivery at the sender.

[Sandbox testing](https://inboxit.wtf/resources/docs/testing/) · [SMTP](https://inboxit.wtf/resources/docs/smtp/)

If the example helped, star this repository and follow [OneDigit Group](https://github.com/OneDigit-Group). Report example issues with the expected result and HTTP status. Keep keys and email contents out of issue reports.
