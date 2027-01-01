ONE-TIME RAILWAY DATABASE RESET — READ BEFORE RUNNING

This package does NOT erase data merely because it is deployed. To reset the
intended Railway PostgreSQL database, open a shell for the ContractorFlow
service that has the correct DATABASE_URL, set the temporary variable below,
and run the script once:

CONFIRM_DATABASE_RESET=ERASE ALL RAILWAY DATA
python reset_database.py

The script prints the target database name, user and server, then asks you to
type the exact confirmation. It drops and recreates the entire PostgreSQL
public schema. This deletes ALL objects and records in public, including every
old user/login, company, project, vendor, task, invoice, payment and unrelated
public-schema tables. Back up first. Do not run against a shared database.

After success, remove CONFIRM_DATABASE_RESET from Railway variables and
redeploy/restart the app. Do not leave the reset command in the start command.
The reset is not automatic on subsequent deployments.

The Railway PostgreSQL service itself and its credentials are not deleted.
Private object-storage files or local uploads outside PostgreSQL are not
removed by this script; delete those separately if a full file purge is needed.
