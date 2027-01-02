# ContractorFlow adaptive Groq interview fix — 2027-01-02

## What changed
- Replaced the fixed 5–10 question batch with an adaptive Groq interview.
- The start button now asks Groq for exactly one first question.
- After every submitted answer, the server sends the complete interview transcript to Groq and asks it to choose the next relevant question or declare the interview ready for a draft.
- Groq is instructed to gather enough detail to create every relevant stage, main task and subtask, dependencies, durations/dates, materials/labour/equipment needs, and vendor assignment details (actual company/contact/amount/dates where supplied).
- The interview is capped at 30 questions; any remaining unknowns must be listed in the generated draft for human review.
- Added a visible project-page status/error notice so a missing/invalid GROQ_API_KEY, model/API failure or malformed response is not silently hidden.
- On a transient follow-up API error, the current question and previously submitted answers remain in session so the user can retry.

## Safety and data
- No database reset or destructive migration was added.
- Existing Groq gateway, Brevo email integration, PostgreSQL models and project/task approval flow were retained.
- AI vendor names, contacts, quotes and dates must not be invented; the user must review/approve the draft.

## Validation
- Python compilation passed for app.py.
- tests_groq_planner.py: 7 passed (using a local pwdlib test stub because pwdlib is not installed in the validation container).
- Live Railway/Groq API operation was not tested. Railway must have a valid GROQ_API_KEY and supported GROQ_MODEL configured.
