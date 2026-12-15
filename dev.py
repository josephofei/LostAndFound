"""Local-only runner with no external database or SMTP access."""

import os
from pathlib import Path
import sys


def offline(event, args):
    if event == "socket.getaddrinfo" and args[0] == "127.0.0.1":
        return
    if event in {
        "socket.connect",
        "socket.getaddrinfo",
        "socket.sendto",
        "smtplib.connect",
    }:
        raise PermissionError("Offline development server")


if __name__ == "__main__":
    os.umask(0o077)
    root = Path(__file__).resolve().parent
    os.chdir(root)
    sys.addaudithook(offline)
    database = root / "instance" / "modernization.sqlite3"
    if database.parent.is_symlink() or database.is_symlink():
        raise RuntimeError("Use a local instance directory")
    os.environ.update(
        APP_ENV="local",
        DATABASE_URL="sqlite:///" + str(database),
        ENABLE_MAIL="0",
        MAIL_USERNAME="local@example.invalid",
        MAIL_PASSWORD="",
        FLASK_DEBUG="0",
    )
    from app import create_app

    app = create_app("local")
    from migrate import initialize

    app.config["TRUSTED_HOSTS"] = ["127.0.0.1", "localhost"]

    @app.after_request
    def offline_browser(response):
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self' 'unsafe-inline'; "
            "script-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; form-action 'self'; frame-ancestors 'none'"
        )
        return response

    with app.app_context():
        initialize()
    app.run(
        host="127.0.0.1",
        port=5055,
        debug=False,
        use_debugger=False,
        use_reloader=False,
        load_dotenv=False,
    )
