# OnboardNow

**Client onboarding for an agency, from a signed project to a verified kickoff.**

I built a local demonstration for a fictional creative agency. The client and agency use different screens, and each automation leaves a record the operator can inspect. The walkthrough uses a ceramics shop called Kiln & Pine

## The problem

An agency can have a signed agreement and still be days away from starting work. The brief is in one thread, the logo is in another, and “we shared access” might mean the wrong account was invited. Sending a generic reminder makes the client repeat work. Declaring the project ready too soon leaves the delivery team blocked.

## Design decisions

- **Give each action an owner.** The client submits goals, files and permission updates through a scoped link. The operator verifies access, approves copy and completes tasks.
- **Keep the AI decision small.** Qwen turns the goal and audience into an editable draft. An n8n workflow uses the selected template for task names, dates and the welcome message. If the model is offline, the screen labels the original intake as a fallback.
- **Make a failed step recoverable.** PostgreSQL stores project state and queued work together. A job retry uses the same calendar identifiers and checks for an existing mail receipt. The operator sees failed attempts and can replay a single job.
- **Check the latest state before sending.** A reminder excludes submitted or verified permissions. The worker checks the pending list again after n8n responds, so a last-minute client update can cancel a stale reminder.

## What happened in the recorded run

Kiln & Pine submitted a product launch brief, a text asset and a Shopify access update. After approval, OnboardNow created three local folders, wrote three calendar tasks and captured a welcome email and internal update. The reminder asked only for Meta Ads and Google Analytics. The agency verified the remaining access and completed the tasks. The worker synchronized their status and captured a kickoff handoff.

I checked the stored brief, the captured message and all three calendar entries through their actual interfaces. The walkthrough includes a simulated calendar outage. After three attempts the operator could retry without restarting the onboarding.

## Scope

React and TypeScript power the interfaces. FastAPI serves both origins. PostgreSQL stores the queue and audit events. The local integration stack runs n8n, llama.cpp with Qwen 2.5, Radicale and Mailpit. The Google Drive, ClickUp and Slack adapters have simulated HTTP contract tests. Live cloud provisioning was outside this demo. Shopify, Analytics and Meta access checks are manual.

This is a single-operator portfolio demonstration using synthetic data. No customer deployment, hours saved or conversion improvement is claimed. Before a team rollout I would add account authentication, tenant authorization, expiring links, file scanning, managed secrets, provider reconciliation and delivery monitoring.
