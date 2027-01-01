"""Send a real Brevo API test email using Railway environment variables.

Usage: python test_brevo_email.py recipient@example.com
Never pass API keys on the command line or commit them to source control.
"""
import sys
from email.message import EmailMessage

import config
from app import _brevo_api_send_message

if len(sys.argv) != 2 or '@' not in sys.argv[1]:
    raise SystemExit('Usage: python test_brevo_email.py recipient@example.com')

if not config.BREVO_API_KEY:
    raise SystemExit('BREVO_API_KEY is missing from the environment.')

msg = EmailMessage()
msg['Subject'] = 'ContractorFlow Brevo delivery test'
msg.set_content(
    'This is a test message from ContractorFlow. If you received it, '
    'the Brevo API configuration can deliver email.'
)
if _brevo_api_send_message(msg, sys.argv[1].strip()):
    print('PASS: Brevo accepted the test email. Check the recipient inbox and spam folder.')
else:
    raise SystemExit(
        'FAIL: Brevo did not accept the test email. Check Railway deployment logs, '
        'Brevo API key validity, sender verification, and account sending status.'
    )
