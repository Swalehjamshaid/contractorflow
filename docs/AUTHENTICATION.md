# APVE: Authentication, Provisioning, Verification and Enrollment

1. **Authentication:** the user submits full name, email, password and company name.
2. **Provisioning:** ContractorFlow creates the company and a pending owner account. The account is not allowed to log in.
3. **Verification:** a cryptographically random six-digit code is generated. Only its Argon2 password hash is stored. The code expires after 10 minutes by default.
4. **Enrollment:** successful code verification marks the user verified and enables sign-in.

Resend is limited by a 60-second cooldown and five sends per hour by default. Incorrect attempts are limited to five per issued code. Values are configurable in `config.py`. SMTP credentials must be configured as Railway service variables.

The existing app uses additive `ALTER TABLE ... ADD COLUMN IF NOT EXISTS` statements for the OTP fields, preserving existing records. For production teams, convert these additive startup migrations into reviewed Alembic revisions before scaling multiple replicas.
