"""Run with python tests/postgres.py /path/to/postgresql/bin."""

import os
import signal
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import psycopg2
import pytest


def run():
    root = Path(__file__).resolve().parents[1]
    binary = Path(sys.argv[1]).resolve()
    os.umask(0o077)
    for key in list(os.environ):
        if key.startswith("PG"):
            del os.environ[key]
    with tempfile.TemporaryDirectory(dir=root / ".venv", prefix="pgtest-") as tmp:
        data = Path(tmp) / "data"
        subprocess.run(
            [
                binary / "initdb",
                "-D",
                data,
                "-U",
                "postgres",
                "-A",
                "trust",
                "-E",
                "UTF8",
                "--no-locale",
            ],
            check=True,
            stdout=subprocess.DEVNULL,
        )
        server = subprocess.Popen(
            [
                binary / "postgres",
                "-D",
                data,
                "-c",
                "listen_addresses=",
                "-k",
                tmp,
                "-c",
                "log_statement=none",
                "-c",
                "log_min_error_statement=panic",
            ]
        )
        try:
            for _ in range(100):
                if server.poll() is not None:
                    raise RuntimeError("PostgreSQL startup failed")
                try:
                    conn = psycopg2.connect(
                        host=tmp, user="postgres", dbname="postgres"
                    )
                    break
                except psycopg2.OperationalError:
                    time.sleep(0.1)
            else:
                raise RuntimeError("Timed out")
            conn.autocommit = True
            with conn.cursor() as cur:
                cur.execute("SHOW server_version")
                print("Isolated PostgreSQL", cur.fetchone()[0], flush=True)
                cur.execute("CREATE DATABASE portfolio_test")
            conn.close()
            sys.path.insert(0, str(root))

            os.environ["PORTFOLIO_TEST_SOCKET"] = tmp
            return pytest.main(["-q", "--tb=short", str(root / "tests")])
        finally:
            if server.poll() is None:
                server.send_signal(signal.SIGINT)
                server.wait()


if __name__ == "__main__":
    sys.exit(run())
