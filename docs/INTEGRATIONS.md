# Integration boundaries

## Running locally

| Service | Loopback port | Behavior |
| --- | --- | --- |
| Agency / portal | 8260 / 8261 | Separate FastAPI apps, same static build. Only the agency app exposes operator routes. |
| PostgreSQL | 56749 | Local cluster with generated password. Project writes use row locks. Job keys are unique. |
| n8n | 5692 | Local webhook workflows for plan, reminder and handoff. Runner broker on 5693. |
| Qwen 2.5 1.5B | 8294 | llama.cpp uses structured output to draft the brief. A model failure returns labeled intake text. |
| Radicale | 5249 | VTODO resources use stable project and task IDs. Status changes update the same resources. |
| Mailpit | 1028 / 8127 | SMTP capture with an HTTP inbox. Synthetic recipient addresses only. |
| Filesystem | local | Client folders under `.local/data/clients` contain a brief, client assets and a delivery folder. Asset metadata maps generated file IDs to original names. |

This is the Windows setup used for the walkthrough. The optional Compose file describes an alternate n8n and Mailpit pair only. It is unverified and not needed by the launcher. Do not combine both setups. For that alternative use the individual calendar and model commands from `services.py`, set ONBOARD_FLOW_PORT, ONBOARD_MAIL_PORT and ONBOARD_SMTP_PORT to 5691, 8126 and 1027, then run `start.py`.

## Optional cloud test accounts

All cloud calls are disabled unless the process receives `ONBOARD_CLOUD=sandbox` **and** the provider-specific variables below. The setting is an opt-in, not an account isolation mechanism. Only use separate test accounts with empty test destinations. These actions create real resources. Use process environment variables, never browser storage or committed secrets.

| Service | Server environment | Explicit action |
| --- | --- | --- |
| Google Drive | ONBOARD_DRIVE_TOKEN and ONBOARD_DRIVE_PARENT | Create a project folder and three subfolders in the specified My Drive sandbox parent. Reserve file IDs for retries. |
| ClickUp | ONBOARD_CLICKUP_TOKEN and ONBOARD_CLICKUP_SPACE | Create a folderless list and initial tasks in the specified numeric space using a test personal token. |
| Slack | ONBOARD_SLACK_TOKEN and ONBOARD_SLACK_TEAM | Check the expected team with auth.test, then create a private channel. No posts or invitations. |

The operator must choose **Provision** on an active or completed project and confirm the displayed sandbox identifier. The server stores the approved destination with the request and checks it again before contacting the provider. If the configuration changes, restore the originally approved destination before retrying. These are one-time actions. There is no continuous cloud synchronization or token refresh. Real API behavior and account permissions remain unverified. Contract tests cover HTTP requests and local receipt reuse. If a remote request may have succeeded without returning a receipt, check the test workspace before retrying. Cloud jobs require manual retry after an error or an expired claim. Inspect the destination before confirming a retry. Optional cloud failures do not block local handoff. Slack channel creation can require manual reconciliation of a name collision. The operator must remove any sandbox resources manually.

Reference contracts used in the adapters include [Drive folders](https://developers.google.com/workspace/drive/api/guides/folder), [Drive IDs](https://developers.google.com/workspace/drive/api/reference/rest/v3/files/generateIds), [ClickUp lists](https://developer.clickup.com/reference/createfolderlesslist), [ClickUp tasks](https://developer.clickup.com/reference/createtask) and [Slack channels](https://docs.slack.dev/reference/methods/conversations.create/).

## Operating limits

- Project links are bearer tokens in a URL fragment. They provide no expiry or account login. Keep the entire stack on a trusted machine. The client portal cannot call the operator API through normal cross-origin browser requests. Anyone with local access to the operator origin can use it.
- Radicale uses no authentication. Mailpit and n8n run on loopback. Do not expose them, add relays, tunnel these ports or process real client data. File checks limit type, size and count, without virus scanning.
- Missing-item reminders are eligible 48 hours after setup and each reminder. The scheduler runs only while the worker is online. It does not contact a real person. A client marking access shared stops reminders for that item. If the outstanding list changes while n8n prepares a draft, the worker skips that draft and immediately queues a fresh one for any remaining items. The agency must still verify access before handoff.
- A single worker claims jobs and serializes provider writes. An interrupted claim expires after 100 seconds. Local failures have three attempts. Mail replay checks retained inbox receipts and reads the original captured message. Clearing Mailpit removes this duplicate protection. Outbound service calls and PostgreSQL changes cannot share a transaction.
- Local model and Mailpit archives are verified by SHA-256 at setup. Runtime packages and generated data are excluded from source control. The source archive does not bundle model weights.
