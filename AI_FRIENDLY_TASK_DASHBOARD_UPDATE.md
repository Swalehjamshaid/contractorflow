# ContractorFlow – Friendly Groq project and task dashboard

## What changed
- Groq project interviews now show one question at a time. Each answer is saved in the signed session while the interview is in progress; after the final answer, the user generates the plan.
- Groq still creates a draft work breakdown with project stages, actionable subtasks, descriptions, cost allowances, vendor details supplied by the user, dependencies and date windows.
- A project manager can review and approve all generated stages in one action. Approval creates the linked Task records and Project Line work packages without duplicating already-linked records.
- The project task dashboard shows each task and lets permitted project managers / site supervisors update its status to Not started, In progress, Completed or On hold.
- Project completion percentage is calculated from tasks explicitly marked Completed. AI generation never marks work complete.
- Portfolio cards show completed-task count and progress for each project.
- Projects can now select USD, PKR, CAD, AED, SAR, GBP or EUR. Existing projects default to USD. Changing a project's currency changes the display label only; it does not convert existing amounts.
- Existing Brevo and Groq integrations are retained. Database changes are additive; no table or record reset is performed.

## Important operating notes
- AI vendor names, contact details and contract amounts are only stored when the user supplies them. Groq must not invent a real vendor, phone number, email or signed contract value.
- AI cost outputs are planning allowances, not supplier quotations. Review vendor contracts, dates, quantities, permits and safety requirements before approval.
- Task completion is a human status update. Groq does not automatically mark tasks complete.
- The current interview's interim answers are kept in the user's signed web session until plan generation; the generated project stages and tasks are persisted in PostgreSQL.
- Changing currency does not perform foreign-exchange conversion. Keep all project amounts in the selected currency.

## Deployment
Upload the ZIP to the existing Railway service / GitHub repository and deploy normally. Keep the existing PostgreSQL service and `DATABASE_URL` reference. Do not delete or reset the database. Keep the existing `GROQ_API_KEY`, Groq model setting, Brevo API key and Brevo email variables configured privately in Railway Variables.
