# Estimate / BOQ schema rollout

This release adds two new tables only:

- `project_estimates`
- `estimate_lines`

The application uses SQLAlchemy `Base.metadata.create_all()` to create missing tables at startup. It does not drop, truncate, or rewrite existing company, user, project, invoice, payment, expense, document or task records. Existing legacy estimate rows in `project_entries` remain intact and visible as a legacy register.

## Before production deployment

1. Take a Railway PostgreSQL backup.
2. Test this ZIP against a staging copy of the database.
3. Confirm the Railway database user has permission to create new tables and indexes.
4. Deploy and inspect startup logs.
5. Verify the two new tables exist and the old record counts remain unchanged.
6. Create a disposable test estimate and BOQ lines in a staging project.
7. Test proposal print/PDF and estimate status locking.
8. Only then promote to production.

Useful read-only PostgreSQL checks:

```sql
SELECT table_name
FROM information_schema.tables
WHERE table_schema = 'public'
  AND table_name IN ('project_estimates', 'estimate_lines');

SELECT COUNT(*) AS companies FROM companies;
SELECT COUNT(*) AS users FROM users;
SELECT COUNT(*) AS projects FROM projects;
SELECT COUNT(*) AS invoices FROM invoices;
SELECT COUNT(*) AS payments FROM payments;
```

Do not run a database reset script. Do not use `DROP`, `TRUNCATE`, or destructive migration statements for this release.
