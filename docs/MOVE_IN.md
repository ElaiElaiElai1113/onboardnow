# From Won to move-in

A leasing agent already knows the renter, property and contact details by the time an application succeeds. Entering them again delays the invitation and makes a second, conflicting record possible. I connected the two local applications so a single decision starts onboarding and the agent can follow the result in LeadFlow.

## Walk through the demo

Run the local OnboardNow stack with cloud adapters off, plus LeadFlow and its own n8n instance on port 5689. Use sample data only.

1. In [LeadFlow](http://127.0.0.1:8193/leadflow#Pipeline), choose **Won** on an assigned lead and confirm. Closed inquiries stay closed.
2. Choose **Open OnboardNow** to see the tenant, property and original agent in the Leasing desk. The start date records when onboarding began. A link returns to the same lead.
3. Open the invitation in [Mailpit](http://127.0.0.1:8127/) or use **Tenant portal**. Submit a sample move-in plan, upload fictional notes and confirm the lease and key arrangements.
4. The operator reviews the draft and approves setup. OnboardNow creates folders and calendar tasks. The agent verifies both arrangements and completes the walkthrough checklist. Once the calendar is current, **Complete handoff** sends a local team update. LeadFlow shows the final status.

## Reliability decisions

- LeadFlow stores the conversion and outgoing job together. The worker checks the n8n result, then sends only the Won reference, tenant, synthetic email, property, agent and start date.
- The operator API accepts `POST /api/integrations/leadflow` on loopback. PostgreSQL creates one project per reference and enqueues its invitation in the same transaction. A retry with identical details returns the existing ID. A conflicting request cannot overwrite a tenant's responses.
- The invitation goes to local SMTP capture. The tenant link stays out of LeadFlow, automation receipts and the progress response. The agent page polls `GET /api/integrations/leadflow/{project}` for counts, phase and invitation state. A read failure only pauses the display.
- If delivery fails three times, restore the local service and retry in LeadFlow. If only the invitation failed, retry that job in OnboardNow. Each retry checks Mailpit for an existing delivery.

## Scope and evidence

Chrome exercises both local applications with PostgreSQL, n8n, a local language model, Mailpit and Radicale. The paired browser check is `tests/onboarding.mjs` in the LeadFlow repository. The API tests cover concurrent conversions, conflicting data, missing receipts and retained intake progress.

This is a single-operator demonstration on a trusted machine. The local request header helps restrict browser requests. It provides no user authentication. The demo uses fictional data, performs no legal verification and does not deliver external mail. Hosted use would need identity and access controls, authenticated service requests, managed secrets and a delivery provider. No production time savings or customer outcomes were measured.
