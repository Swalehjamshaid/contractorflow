# Project workspace HTTP 500 fix

## Symptom
Opening `/projects/{pid}` returned HTTP 500. The available Railway log fragment pointed to the `project_documents` SELECT query but did not include the full PostgreSQL error text.

## Root cause addressed
The SQLAlchemy model defines `project_documents.company_id` and `project_documents.project_id` as integer columns. Existing/legacy PostgreSQL installations may have one or both columns stored as TEXT. Comparing a TEXT column directly with an integer parameter can cause PostgreSQL's `operator does not exist: text = integer` error.

## Safe code correction
The project document query now casts both ownership columns to text before comparing them with the authenticated company and selected project IDs. This supports legacy TEXT and current INTEGER column representations without changing the database schema or deleting data.

## Verification performed
- Python compilation: PASS.
- Reproduced a legacy TEXT/TEXT `project_documents` table and verified the casted filter returns the matching record: PASS.
- `tests_project_workspace.py`: PASS using a temporary test-only `pwdlib` compatibility shim because `pwdlib` was not installed in the execution environment. The shim is not included in this ZIP.

## Deployment
1. Back up Railway PostgreSQL.
2. Deploy this code update.
3. Open a project and verify the workspace loads.
4. If it still fails, retrieve the complete Railway traceback, including the PostgreSQL `DETAIL` and `LINE` text. Do not run a destructive schema change based on a truncated log.

This fix does not modify database tables, records, Brevo settings, Groq settings, or credentials.


## Additional task-planning and project-deletion safeguards
- The project planner form explicitly asks for the main task / initial construction work first.
- Groq then proposes stages and subtasks as a reviewable draft; it does not silently approve or create committed financial transactions.
- Project deletion removes AI plan records and legacy project document rows before deleting the project, avoiding foreign-key conflicts.
