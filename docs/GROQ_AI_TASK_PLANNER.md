# Groq AI project task planner

Inside a selected project, the manager enters the **main task / initial construction work**
(for example, "Construct the basement"). The existing Groq model (`GROQ_MODEL`) proposes
an ordered work breakdown: construction stages, actionable subtasks, descriptions, cost
categories, quantities/units where supportable, estimated allowances and suggested
subcontractor trades.

The generated plan is saved as a draft. A project manager reviews the assumptions and
costs, assigns actual subcontractors, edits/removes unsuitable items, and explicitly
approves each stage. Approval creates project tasks for its subtasks. AI allowances are
not vendor quotes or verified actual costs. Missing inputs must remain visible for human
completion; do not treat invented rates as confirmed costs.

## Project workspace reliability

The project document list and contract review/delete queries compare `company_id` and
`project_id` as text values. This supports legacy databases where either ownership
column was created as TEXT, as well as current integer columns, without altering data.

When deleting a project, its AI plan rows are removed before linked tasks, and project
document rows are removed using the same type-safe ownership filter. Project deletion
remains a destructive, permission-restricted action and must require exact project-name
confirmation in the existing UI.

## Deployment

Back up the Railway PostgreSQL database before deployment. Replace repository source
files with this ZIP, retain existing Railway environment variables, and verify project
workspace opening and AI generation in staging before production use.
