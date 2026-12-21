import os

from alembic import context
from dotenv import load_dotenv
from sqlalchemy import create_engine

load_dotenv(".local/dev.env")
engine = create_engine(
    os.environ["RS_ADMIN"].replace("postgresql://", "postgresql+psycopg://"), hide_parameters=True
)
with engine.begin() as con:
    con.exec_driver_sql("SET LOCAL lock_timeout='4s'")
    context.configure(connection=con)
    context.run_migrations()
