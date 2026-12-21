"""Bind email alerts to confirmed account addresses."""

from alembic import op

revision = "r2"
down_revision = "r1"


def upgrade():
    op.execute("""
    alter table accounts add column confirmed timestamptz, add column challenge text, add column challenge_until timestamptz;
    update accounts set mail=false;
    alter table accounts add constraint verified_recipient check(not mail or confirmed is not null);
    grant update(confirmed,challenge,challenge_until) on accounts to service;
    create index on sources(trip) where trip is not null;
    create index on deliveries(due) where status='Queued';
    create index on alerts(created desc);
    """)


def downgrade():
    raise RuntimeError("Restore previous snapshot into a new database")
