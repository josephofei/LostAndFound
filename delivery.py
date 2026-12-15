"""No SMTP connections unless explicitly enabled in production."""

from concurrent.futures import ThreadPoolExecutor
from flask import current_app
from flask_mail import Mail

mail = Mail()
_workers = ThreadPoolExecutor(max_workers=2)


def deliver(message):
    app = current_app._get_current_object()

    def send():
        with app.app_context():
            try:
                mail.send(message)
            except Exception as exc:
                app.logger.error("Mail delivery failed (%s)", type(exc).__name__)

    if app.config["MAIL_SUPPRESS_SEND"]:
        # Suppressed Flask-Mail still fires its signal for isolated integration tests.
        send()
    else:
        _workers.submit(send)
