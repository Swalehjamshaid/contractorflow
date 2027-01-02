# ContractorFlow Groq AI Project Manager

## Project task planning
1. An authorised project manager describes a project or work package.
2. The backend sends the selected project details and scope to the configured Groq model.
3. Groq returns tailored clarification questions. The user's answers are kept in the authenticated server session.
4. Groq creates a structured draft work breakdown: stages, subtasks, descriptions, cost categories, quantities, unit costs, estimated costs, suggested subcontractor trades, dependencies, durations, assumptions and missing information.
5. Draft stages and subtasks are stored in PostgreSQL in `project_ai_plan_items`, scoped to the current company and project.
6. An authorised user reviews and approves a stage. Its subtasks are then linked into the existing `tasks` table. AI drafts do not silently become approved budgets or actual costs.

## Project and company AI analysis
The universal Groq assistant can receive a tenant-scoped project snapshot or, when no project is selected, a tenant-scoped company portfolio snapshot. Available context includes project records, tasks, work packages, AI work breakdown items, project register entries (including procurement/workforce entries), estimates, expenses, invoices, payments, change orders and recent daily reports. The model can answer questions and flag issues grounded in that snapshot.

## Important boundaries
- Groq does not continuously monitor in the background. The assistant analyses the latest database snapshot when the user asks a question. True scheduled alerts require a separately deployed scheduler/worker and notification workflow.
- AI estimates and suggestions are drafts, not supplier quotations, engineering designs or verified construction rates.
- Database writes, approvals, payments, invoices and deletions remain controlled by authorised backend workflows.
- Company/project scoping is enforced by backend queries; the model is not given credentials or unrestricted database access.
- Live Groq API and Railway production behaviour must be verified after deployment with a rotated API key.

## Scheduled monitoring and alerts
A separate `monitor_worker.py` Railway service can poll active projects at a configurable interval, request evidence-based Groq risk findings, deduplicate and store alerts in `ai_project_alerts`, and email authorised company managers about newly created high/critical alerts. The web workspace displays open alerts and authorised managers can resolve them. Configure a single worker replica and follow `RAILWAY_AI_MONITOR_SETUP.md`. This is scheduled snapshot analysis, not real-world sensor monitoring.
