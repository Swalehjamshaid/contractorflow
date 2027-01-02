# Groq AI Construction Task Planner

The project workspace now includes a Groq-powered construction task planner.

## Workflow
1. A project manager enters a task/work item, for example `Basement construction`.
2. The application sends project name, location, budget, task name and optional scope to the configured single Groq model.
3. Groq returns a structured work breakdown structure with stages and subtasks, cost categories, quantities, units, indicative costs and suggested subcontractor trades.
4. Results are stored as draft rows in the additive `project_ai_plan_items` table.
5. The project manager reviews the plan and approves each stage. Approval creates linked records in the existing `tasks` table for each subtask, so they appear in the existing project task register.
6. The project manager can assign subcontractor/vendor names to subtasks or delete draft/approved plan items.

## Contract removal safety

The project manager can describe which uploaded customer or subcontractor contract should be removed. Groq may identify a candidate only from the current project's contract-document list. Groq never performs the deletion. The user must review the candidate and type the exact filename to confirm. The endpoint checks company, project, document type, permissions and exact filename before deleting the document record and its stored file.

## Important
- Configure `GROQ_API_KEY` and `GROQ_MODEL` in Railway private variables.
- AI-generated cost values are planning allowances, not vendor quotes or verified costs. Review quantities and rates before approval.
- The new table is created by SQLAlchemy `create_all`; no existing tables or records are dropped or reset.
- The AI plan is scoped to the authenticated user's company and selected project.
