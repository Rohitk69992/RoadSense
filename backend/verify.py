"""Create a disposable empty database. Never run test writes in the configured application DB."""

import os
import secrets
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from uuid import uuid4

import psycopg
from dotenv import load_dotenv
from psycopg import sql

load_dotenv(".local/dev.env")
name = "rs_verify_" + uuid4().hex
root = Path(".local").resolve()
target = root / name


def command(*args):
    subprocess.run([sys.executable, *args], check=True)


def isolated():
    src = os.environ["RS_ADMIN"]
    for key in ["RS_DB", "RS_ADMIN"]:
        os.environ[key] = os.environ[key].rsplit("/", 1)[0] + "/" + name
    os.environ.update(RS_STORAGE=str(target), RS_SMTP_HOST="", RS_GPU="false")
    command("-m", "alembic", "upgrade", "head")
    command("-m", "alembic", "upgrade", "head")
    if "--model" in sys.argv:
        with psycopg.connect(src) as source, psycopg.connect(os.environ["RS_ADMIN"]) as dest:
            for table in ["experiments", "models", "deployments"]:
                with (
                    source.cursor().copy(
                        sql.SQL("copy {} to stdout").format(sql.Identifier(table))
                    ) as rd,
                    dest.cursor().copy(
                        sql.SQL("copy {} from stdin").format(sql.Identifier(table))
                    ) as wr,
                ):
                    for buf in rd:
                        wr.write(buf)
            for (digest,) in dest.execute("select digest from models"):
                os.link(root / (digest + ".onnx"), target / (digest + ".onnx"))
        for p in ("frame.jpg", "check.mp4"):
            shutil.copyfile(root / p, target / p)
    if "--benchmark" in sys.argv:
        command("benchmark.py")
        return
    if "--browser" in sys.argv:
        from auth import Credentials, provision

        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        os.environ.update(
            RS_ORIGIN=f"http://127.0.0.1:{port}", RS_TEST_PASSWORD=secrets.token_urlsafe(25)
        )
        with psycopg.connect(os.environ["RS_ADMIN"]) as c:
            provision(c, Credentials(email="ops@example.org", password=os.environ["RS_TEST_PASSWORD"]))
        with (target / "app.log").open("w") as log:
            procs = [
                subprocess.Popen([sys.executable, p], stdout=log, stderr=log)
                for p in ("serve.py", "worker.py")
            ]
            try:
                for _ in range(90):
                    try:
                        with urllib.request.urlopen(
                            os.environ["RS_ORIGIN"] + "/health/ready", timeout=2
                        ):
                            break
                    except OSError:
                        time.sleep(1)
                else:
                    raise RuntimeError("Readiness timeout")
                env = {
                    k: v
                    for k, v in os.environ.items()
                    if not k.startswith("RS_") or k in ["RS_TEST_PASSWORD", "RS_ORIGIN"]
                }
                env["FIXTURES"] = str(root)
                subprocess.run(["node", "integration.mjs"], cwd="../frontend", env=env, check=True)
            finally:
                for proc in procs:
                    proc.terminate()
                    proc.wait(timeout=15)
    else:
        command("-m", "pytest", "-q", "--tb=short", "-p", "no:cacheprovider")


if __name__ == "__main__":
    with psycopg.connect(os.environ["RS_ADMIN"], dbname="postgres", autocommit=True) as admin:
        admin.execute(sql.SQL("create database {}").format(sql.Identifier(name)))
        target.mkdir()
        try:
            isolated()
        finally:
            admin.execute(sql.SQL("drop database {} with (force)").format(sql.Identifier(name)))
            if target.parent == root and target.name == name:
                shutil.rmtree(target)
