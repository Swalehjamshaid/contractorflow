# ContractorFlow – consolidated Groq project questionnaire update

## What changed
- Replaces the one-question-at-a-time start screen with a single Groq-generated questionnaire tailored to the selected project and the work scope entered by the project manager.
- Each generated question includes a plain-language explanation and a sample answer.
- The form asks about relevant stages, individual tasks/subtasks, quantities, materials, labour, equipment, vendors and contacts, task-level quotations, dependencies, working calendar, dates, durations, milestones, procurement lead times, inspections and safety where relevant.
- All submitted answers are stored in PostgreSQL in the `ai_project_interviews` table, scoped by company and project. Incomplete required answers are retained as a draft.
- After saving, the user can ask Groq to create the existing detailed Work Breakdown Structure and task schedule. Existing task/stage approval and project dashboard flows remain in place.
- Groq is instructed not to invent vendor identities, contacts, quotations or confirmed dates. Suggested schedules and cost allowances remain drafts for human review.

## Deployment
1. Back up the Railway PostgreSQL database before deploying any application update.
2. Replace the repository contents with this update and deploy through GitHub/Railway.
3. Keep existing Railway environment variables, especially `DATABASE_URL`, `GROQ_API_KEY`, `GROQ_MODEL`, Brevo settings, and authentication/session settings. Do not add secrets to GitHub.
4. The application uses SQLAlchemy `Base.metadata.create_all(engine)` at startup; the new interview table is created without deleting or resetting existing tables or records.
5. Open a project, go to **AI Project Planner**, enter the work scope, generate the complete questionnaire, fill it, save all answers, then click **Generate complete task plan and AI schedule**.
6. Review the AI-generated stages/tasks and confirm vendor information, quantities, dates, costs and dependencies before approving them.

## Validation performed in this package
- Python syntax compilation of `app.py`.
- Jinja syntax parsing of all HTML templates.

A live Railway/Groq/PostgreSQL deployment test has not been performed from this environment. The AI questionnaire requires a valid Groq API key and a model enabled for the account.
