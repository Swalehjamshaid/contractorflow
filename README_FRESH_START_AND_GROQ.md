# ContractorFlow — Fresh Start + Groq AI

This package replaces the old ContractorFlow application code with the updated US construction management version and adds a Groq AI chatbot/workspace.

## IMPORTANT: Fresh database reset

You selected a completely fresh start. This means the reset utility permanently deletes existing records in the ContractorFlow application tables, including company accounts, users, projects, tasks, reports, change orders, invoices, payments, expenses, attachments and AI drafts.

**Back up Railway PostgreSQL first.** This cannot be undone.

The reset utility does not delete the Railway PostgreSQL service itself or unrelated tables. It drops and recreates the tables defined by this ContractorFlow application. The application then starts with empty tables and you register a new company administrator.

### Reset steps (one-time)
1. In Railway, open the existing ContractorFlow service and confirm its `DATABASE_URL` points to the intended PostgreSQL database.
2. Create/download a PostgreSQL backup before proceeding.
3. Deploy this updated application package to your existing GitHub repository/Railway service.
4. Open the Railway service shell/command environment where the app files are available.
5. Run:

   ```bash
   CONFIRM_DATABASE_RESET=DELETE_ALL_CONTRACTORFLOW_DATA python reset_database.py
   ```

6. When prompted, type exactly:

   ```text
   DELETE ALL CONTRACTORFLOW DATA
   ```

7. Confirm the script reports that ContractorFlow tables were recreated empty.
8. Open the app and register a new company administrator.

Do not run the reset command again after you begin using the new system. Normal application deployment does not run the reset utility.

## Railway variables

Keep your current database and Brevo email variables. Do not delete or rename the existing Brevo variables.

Add:
- `GROQ_API_KEY` — private Groq API key from https://console.groq.com/keys
- `GROQ_MODEL` — `llama-3.3-70b-versatile` (optional; change to a model available to your Groq account)

Keep:
- `DATABASE_URL` — existing Railway PostgreSQL reference
- `BREVO_API_KEY`, `BREVO_API_URL` and existing sender/email variables
- `SECRET_KEY` and other existing application settings

Never put API keys in source code or GitHub.

## AI features
- Groq chatbot available from the AI Assistant navigation.
- Structured draft workflows: project setup, estimating, tasks/work breakdown, schedule, daily report, change order, financial analysis and management report.
- The chatbot can use a limited company-scoped snapshot of recent project details.
- AI outputs are stored in PostgreSQL `ai_work_drafts`.
- All AI output requires review. Accept/reject only records review status; it does not automatically apply proposed values to operational records.

## Scope and deployment notes
- The reset creates a fresh set of the tables currently defined in the application. It does not create a separate Railway PostgreSQL service.
- Existing Brevo integration code is retained.
- Existing app functions and routes from the supplied source package are retained.
- The AI integration requires a valid Groq API key and a model currently available to your account.
- Package syntax and ZIP integrity are checked. Live Railway, PostgreSQL, Groq and Brevo end-to-end testing has not been performed in this environment.
