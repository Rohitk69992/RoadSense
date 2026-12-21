"""Initialize the dedicated deployment DB role before Alembic. Runs only in the migration container."""

import os
import subprocess
import sys

import psycopg
from psycopg import sql

if __name__ == "__main__":
    details = psycopg.conninfo.conninfo_to_dict(os.environ["RS_DB"])
    if details["user"] != "service":
        raise ValueError("Expected service role")
    with psycopg.connect(os.environ["RS_ADMIN"]) as db:
        if not db.execute("select 1 from pg_roles where rolname='service'").fetchone():
            db.execute(
                sql.SQL("create role service login password {}").format(sql.Literal(details["password"]))
            )
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], check=True)
