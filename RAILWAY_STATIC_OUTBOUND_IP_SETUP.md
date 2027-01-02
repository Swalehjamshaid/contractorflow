# Railway static outbound IP setup for ContractorFlow

## Important distinction

Railway's Static Outbound IP feature provides stable IPv4 addresses for traffic leaving the ContractorFlow service (for example, HTTPS requests to Brevo). It does not provide a fixed inbound/public IP for people visiting the ContractorFlow website. Keep using the Railway domain or a custom domain for inbound traffic.

## Current Railway behavior

According to Railway's current documentation, Static Outbound IPs:

- Require the Railway Pro plan.
- Are enabled per service in Settings -> Networking -> Enable Static IPs.
- Currently assign a set of three outbound IPv4 addresses and load-balance outbound traffic across them. This is not a single-IP setting.
- Must all be allowlisted by third-party services such as Brevo.
- Remain stable across redeploys/restarts while enabled and while the service remains in the same Railway region.
- Change if the service is moved to another region. Do not move ContractorFlow out of Southeast Asia after allowlisting unless you plan to update Brevo.
- Are outbound-only and cannot receive inbound connections.
- Are not guaranteed to be exclusive/dedicated to one customer; Railway says they may be shared with other customers.

Official docs: https://docs.railway.com/networking/static-outbound-ips

## Enable for ContractorFlow

1. Confirm the ContractorFlow service is deployed in the intended region (currently Southeast Asia).
2. Upgrade the Railway workspace to Pro if needed.
3. Open the ContractorFlow service -> Settings -> Networking.
4. Enable Static IPs.
5. Redeploy the ContractorFlow service.
6. Copy every IPv4 address shown in the Networking section (currently three).
7. Add all listed addresses to Brevo's Authorized IPs page: https://app.brevo.com/security/authorised_ips
8. Keep the region unchanged. If the region changes, repeat the allowlisting process with the new addresses.
9. Test registration, OTP delivery and resend from the deployed application.

## If exactly one dedicated IP is mandatory

Railway does not currently promise a single static outbound IP or a fully dedicated IP. If a provider requires exactly one exclusive IP, use a separately contracted dedicated egress gateway/proxy that explicitly guarantees one dedicated static IPv4, and route only the relevant outbound API calls through it. Confirm the provider's security, availability, data-processing and cost terms before use.

## Brevo note

Prefer Brevo's HTTPS API (`EMAIL_PROVIDER=brevo_api`) over SMTP for Railway Hobby/Free-type environments. Railway's documentation says SMTP availability is restricted by plan; HTTPS transactional email APIs are recommended. Static outbound IP allowlisting is still useful for Brevo API security policies.
