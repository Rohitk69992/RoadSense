"""Loopback-only private development cluster. Run from backend with uv run python local.py."""

import os
import secrets
import socket
import subprocess
import sys
from pathlib import Path

import psycopg
from dotenv import dotenv_values

root = Path(".local").resolve()
data = root / "pgdata"
cfg = root / "dev.env"


def run(*args):
    subprocess.run(args, check=True)


def port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def start():
    if subprocess.run(["pg_ctl", "-D", data, "status"], stdout=subprocess.DEVNULL).returncode:
        run(
            "pg_ctl",
            "-D",
            data,
            "-l",
            root / "pg.log",
            "-o",
            f"-p {dotenv_values(cfg)['PG_PORT']} -h 127.0.0.1 -c shared_buffers=32MB -c max_connections=40",
            "-w",
            "start",
        )


if __name__ == "__main__":
    op = sys.argv[1]
    if op == "stop":
        run("pg_ctl", "-D", data, "-m", "fast", "-w", "stop")
    elif op == "start":
        start()
    elif op == "init":
        root.mkdir(exist_ok=True, mode=0o700)
        if os.name == "nt":
            user = subprocess.check_output(["whoami"], text=True).strip()
            run("icacls", root, "/inheritance:r", "/grant:r", user + ":(OI)(CI)F")
        if not cfg.exists():
            admin, app = (secrets.token_urlsafe(36) for _ in range(2))
            p = port()
            cfg.write_text(
                f"PG_PORT={p}\nRS_ADMIN=postgresql://cluster:{admin}@127.0.0.1:{p}/roadsense\nRS_DB=postgresql://service:{app}@127.0.0.1:{p}/roadsense\nRS_ORIGIN=http://127.0.0.1:{int(os.getenv('RS_PORT', '8123'))}\n"
            )
        env = {k: v for k, v in dotenv_values(cfg).items() if v is not None}
        if not (data / "PG_VERSION").exists():
            pw = root / "init.secret"
            pw.write_text(str(psycopg.conninfo.conninfo_to_dict(env["RS_ADMIN"])["password"]))
            try:
                run(
                    "initdb",
                    "-D",
                    data,
                    "-U",
                    "cluster",
                    "-A",
                    "scram-sha-256",
                    "--pwfile",
                    pw,
                    "-E",
                    "UTF8",
                    "--locale=C",
                )
            finally:
                pw.unlink(missing_ok=True)
        start()
        with psycopg.connect(env["RS_ADMIN"], dbname="postgres", autocommit=True) as db:
            if not db.execute("select 1 from pg_roles where rolname='service'").fetchone():
                db.execute(
                    psycopg.sql.SQL("create role service login password {}").format(
                        psycopg.sql.Literal(psycopg.conninfo.conninfo_to_dict(env["RS_DB"])["password"])
                    )
                )
            if not db.execute("select 1 from pg_database where datname='roadsense'").fetchone():
                db.execute("create database roadsense")
        run(sys.executable, "-m", "alembic", "upgrade", "head")
    else:
        sys.exit("Expected init, start or stop")
