"""Offline encrypted custom-format backups and isolated restore comparison for small installations."""

import hashlib
import os
import subprocess
import sys
import time
from pathlib import Path
from uuid import uuid4

import psycopg
from cryptography.fernet import Fernet
from dotenv import load_dotenv
from psycopg import sql


def manifest(db):
    result = {}
    with psycopg.connect(db) as c:
        for (name,) in c.execute(
            "select tablename from pg_tables where schemaname='public' order by 1"
        ).fetchall():
            sha = hashlib.sha256()
            count = 0
            for (row,) in c.execute(
                sql.SQL("select to_jsonb(t)::text from {} t order by 1").format(sql.Identifier(name))
            ):
                count += 1
                sha.update(row.encode() + b"\n")
            result[name] = (count, sha.hexdigest())
    return result


def verify(directory, key, archive=None):
    start = time.monotonic()
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    db = os.environ["RS_ADMIN"]
    args = psycopg.conninfo.conninfo_to_dict(db)
    env = {
        **os.environ,
        **{
            "PG" + k.upper(): str(v)
            for k, v in args.items()
            if k in ["host", "port", "user", "password"]
        },
    }
    if not key.exists() and archive is None:
        with key.open("xb") as f:
            f.write(Fernet.generate_key())
        key.chmod(0o600)
    cipher = Fernet(key.read_bytes())
    if archive is None:
        dump = subprocess.check_output(
            ["pg_dump", "-Fc", "--no-owner", "--no-password", str(args["dbname"])], env=env
        )
        archive = directory / (uuid4().hex + ".fernet")
        archive.write_bytes(cipher.encrypt(dump))
    data = cipher.decrypt(archive.read_bytes())
    name = "restore_" + uuid4().hex
    with psycopg.connect(db, dbname="postgres", autocommit=True) as c:
        c.execute(sql.SQL("create database {}").format(sql.Identifier(name)))
        try:
            subprocess.run(
                ["pg_restore", "--no-owner", "--exit-on-error", "--single-transaction", "-d", name],
                env=env,
                input=data,
                check=True,
            )
            restored = manifest(db.rsplit("/", 1)[0] + "/" + name)
            if restored != manifest(db):
                raise RuntimeError("Snapshot differs. Quiesce writes before comparison.")
            print(
                "Round trip verified",
                len(restored),
                "tables",
                sum(n for n, _ in restored.values()),
                "rows",
                len(data),
                "dump bytes",
                round(time.monotonic() - start, 2),
                "seconds",
            )
        finally:
            c.execute(sql.SQL("drop database {}").format(sql.Identifier(name)))


if __name__ == "__main__":
    load_dotenv(".local/dev.env")
    verify(
        Path(os.getenv("RS_BACKUPS", ".local/backups")),
        Path(os.getenv("RS_BACKUP_KEY", ".local/backup.key")),
        Path(sys.argv[1]) if len(sys.argv) > 1 else None,
    )
