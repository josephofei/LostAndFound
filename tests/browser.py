"""Launch the browser suite against a private, short-lived Flask test instance."""

import os
import subprocess
import tempfile
import threading
import sys
from pathlib import Path
from werkzeug.serving import make_server

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from app import create_app
from migrate import initialize

if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir=root / ".venv") as folder:
        app = create_app("test", upload_folder=folder)
        app.config["CAMPUS_DOMAIN"]="example.invalid"
        with app.app_context():
            initialize()
        server = make_server("127.0.0.1", 0, app)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            env = dict(
                os.environ,
                E2E_URL=f"http://127.0.0.1:{server.server_port}",
                E2E_SETUP=app.config["ADMIN_SETUP_KEY"],
            )
            sys.exit(
                subprocess.call(["npm", "run", "e2e"], env=env, cwd=root / "frontend")
            )
        finally:
            server.shutdown()
            server.server_close()
            thread.join()
