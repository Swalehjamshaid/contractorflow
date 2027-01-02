# Enable ContractorFlow continuous AI monitoring on Railway

The web application and monitor must run as two Railway services from the same repository and use the same PostgreSQL database.

## 1. Web service
Keep the existing web service start command unchanged:
`sh -c 'uvicorn app:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips="*"'`

## 2. Create a separate worker service
In the same Railway project, add a second service from the same GitHub repository/branch. Set its start command to:
`python monitor_worker.py`

Do not set a public domain for the worker. Set worker replicas to 1 to avoid duplicate polling and emails. Give it the same `DATABASE_URL`, `GROQ_API_KEY`, `GROQ_MODEL`, `SECRET_KEY` and email-provider variables as the web service. Add:
- `AI_MONITOR_ENABLED=true`
- `AI_MONITOR_INTERVAL_SECONDS=1800` (30 minutes)
- `LOG_LEVEL=INFO`

The worker needs outbound access to `api.groq.com` and the configured Brevo/email provider. If Brevo IP allowlisting is enabled, allow the worker's Railway outbound IP too.

## 3. What the worker does
Every 30 minutes by default, it reads each active project's tenant-scoped snapshot, asks the configured Groq model for evidence-based risks, and stores deduplicated alerts in `ai_project_alerts`. New high/critical alerts are emailed to active, verified company admins/project managers. Project workspaces show open alerts and authorised managers can mark them reviewed/resolved.

## 4. Safety and operating limits
- Keep exactly one worker replica unless distributed locking is added.
- The worker never edits tasks, budgets, invoices, payments or approvals.
- AI findings are recommendations and must be verified by a person.
- It analyses the latest stored records; it cannot detect real-world site conditions that have not been entered.
- Alert emails are sent only for newly created high/critical alerts; repeated matching open alerts are updated instead of emailed again.
- Groq/API failures are logged and retried on the next monitoring cycle.
- Monitor usage depends on number of active projects and frequency. Increase the interval if API limits or costs are a concern.

## 5. Verify
Check worker logs for `Starting ContractorFlow AI monitor` and `Monitoring cycle complete`. Then open a project and inspect the `Project risks and alerts` section. Test with known sample data in a staging project before relying on alerts in production.
