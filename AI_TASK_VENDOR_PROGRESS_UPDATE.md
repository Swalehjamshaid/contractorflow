# AI Task, Vendor and Progress Dashboard Update

- Groq's project interview requests vendor details against individual work items or stages: real vendor/company name, contact details, agreed amount, start date, completion date and working days.
- Groq's work-breakdown response can assign a real vendor to each subtask. If the owner has not supplied a vendor, the task remains visibly unassigned and includes a suggested trade; the app does not invent a company, contact, quote or contract value.
- AI task vendor, contact, contract amount, start/end dates, duration and dependency are copied into the task register when a stage is approved.
- Each task has a progress percentage. Updating a task synchronizes its stage's Project Line progress. Project progress is the average of task progress values; completed tasks count as 100%.
- Existing database tables are changed only through the application's additive missing-column migration. No table or record reset is performed.
- Existing Brevo, Groq and PostgreSQL configuration is retained.

## Validation

- Python compilation passed.
- Groq planner and assistant static tests passed in the local test environment.
- A local isolated end-to-end test passed: AI stage approval copied per-task vendor/contact/contract/timeline fields, and updating a task to 40% updated its linked Project Line stage to 40%.
- Live Railway, PostgreSQL, Groq and Brevo services were not tested.
