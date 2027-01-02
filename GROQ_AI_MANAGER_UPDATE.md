# Groq AI Manager update

- Replaced direct one-shot task creation with a two-step Groq interview and plan-generation flow.
- Added project-specific clarification questions and dynamic answer fields.
- Stores generated draft stages/subtasks in PostgreSQL; approval links subtasks to the existing Tasks table.
- Expanded project AI context and added a company portfolio snapshot for company-wide questions.
- The universal assistant analyses current database snapshots on request. It does not claim continuous background monitoring.
- No database reset or destructive schema migration is included.
- Requires existing `GROQ_API_KEY` and `GROQ_MODEL` Railway variables. Rotate any previously exposed keys.
