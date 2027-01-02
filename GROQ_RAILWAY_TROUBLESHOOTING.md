# Groq on Railway – troubleshooting

## Railway Variables

In the Railway Variables UI, enter values without surrounding quotation marks:

- `GROQ_MODEL` = `openai/gpt-oss-120b`
- `GROQ_API_KEY` = your newly generated Groq API key
- `DATABASE_URL` = `${{Postgres.DATABASE_URL}}`

Do not paste a complete `.env` line into a value field. Put the variable name in the name field and only its value in the value field. This app version also trims accidental matching quote characters, but the recommended setup is still unquoted values.

## Security

If an API key has been pasted into a chat, issue, screenshot, or public repository, revoke it at the provider and create a replacement. Store the replacement only in Railway private Variables. Never put keys in source code or GitHub.

## Diagnosing the Groq error

This update logs the Groq HTTP status and the provider's diagnostic message without logging the API key. After deploying, open Railway → service → Deployments → latest deployment → Logs, then test the AI assistant once.

Interpret common statuses:
- `401`: key is invalid, revoked, copied incorrectly, or contains extra characters.
- `403`: account, model, or organization access is restricted.
- `404`: model ID or endpoint is unavailable.
- `400`: request/model parameter is not accepted.
- `429`: rate or quota limit.
- Connection/timeout: outbound networking or provider availability.

If it still fails, share only the status code and diagnostic message. Do not share API keys or full request headers.
