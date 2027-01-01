# ContractorFlow Groq AI and Chatbot

## Railway environment variables
Add these variables to the existing ContractorFlow web service:

- `GROQ_API_KEY` = your private Groq API key (create it in your Groq account; never paste it into chat or commit it)
- `GROQ_MODEL` = `llama-3.3-70b-versatile` (optional; use a model currently enabled for your Groq account)
- `APP_ENV` = `production` (retain your existing setting)
- `DATABASE_URL` = keep the existing Railway PostgreSQL reference exactly as currently configured

Do not delete or rename any existing `BREVO_API_KEY`, `BREVO_API_URL`, sender, or email-provider variables. This implementation does not modify the Brevo integration.

## Features
- AI Assistant page at `/ai`, linked from the app navigation.
- Groq-powered chatbot for US construction workflows.
- Structured draft generation for project setup, estimates, work breakdown/tasks, schedules, daily site reports, change orders, financial analysis and management reporting.
- Company-scoped recent-project context is supplied to the chatbot.
- AI outputs are stored in PostgreSQL `ai_work_drafts`, scoped to the signed-in company and user.
- All outputs start as `pending`. A user can mark a draft accepted/rejected. Marking accepted is a review status only; it does not silently write AI-generated values into project, budget, invoice, payment or other operational tables.

## Deploy
1. Back up the Railway PostgreSQL database before deployment.
2. Upload/push this package to the existing repository and deploy the same Railway service.
3. Add `GROQ_API_KEY` and optionally `GROQ_MODEL` in Railway Variables.
4. Keep all current database and Brevo variables unchanged.
5. After deployment, sign in and open `/ai`.
6. Test with a non-sensitive sample prompt. Check Railway logs if Groq returns an error.

The application creates SQLAlchemy metadata tables on startup, so `ai_work_drafts` is created without dropping existing records. Do not run `reset_database.py` for this update.

## Important limits
- Groq usage is subject to the model's current account access, rate limits and service terms.
- The model name above may need changing if Groq retires or restricts it; set `GROQ_MODEL` to a currently supported chat model.
- This integration does not make autonomous approvals or direct financial transactions.
- Draft review is stored, but accepting a draft does not yet map its JSON fields into operational records. That mapping should be implemented module-by-module with validation and explicit confirmation.
- Live Railway, Groq and Brevo delivery tests require your own production credentials and environment. This package was syntax/structure checked, not production-end-to-end tested.
