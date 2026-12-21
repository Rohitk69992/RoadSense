from alembic import op

revision = "r1"
down_revision = None


def upgrade():
    op.execute("""
    revoke create on schema public from public;
    create table accounts(
     id uuid primary key default gen_random_uuid(), email text unique not null, password text not null,
     owner boolean not null default false, buzzer boolean not null default false, mail boolean not null default false,
     recovery text unique, deadline timestamptz, created timestamptz default now() not null);
    create table sessions(id uuid primary key default gen_random_uuid(), uid uuid references accounts on delete cascade not null,
     digest text unique not null, device text not null, created timestamptz default now(), expires timestamptz not null);
    create index devices on sessions(uid,expires);
    create table audit(id bigint generated always as identity primary key, uid uuid references accounts on delete set null,
      action text not null, created timestamptz default now());
    create table limits(bucket text primary key, hits int not null, expires timestamptz not null);
    create table experiments(name text primary key, architecture text not null, status text not null, snapshot jsonb not null,
      imported timestamptz default now());
    create table models(id uuid primary key default gen_random_uuid(),experiment text references experiments not null,
      digest text unique not null check(length(digest)=64), checkpoint text not null, size int not null check(size between 32 and 1280),
      bytes bigint not null, created timestamptz default now());
    create table deployments(id bigint generated always as identity primary key, model uuid references models not null,
      actor uuid references accounts on delete set null,created timestamptz default now());
    create table trips(id uuid primary key default gen_random_uuid(),uid uuid references accounts on delete cascade not null,
      started timestamptz not null default now(), ended timestamptz, distance double precision check(distance>=0),unique(id,uid));
    create unique index active_trip on trips(uid) where ended is null;
    create index history on trips(uid, started desc);
    create table sources(id uuid primary key default gen_random_uuid(),uid uuid references accounts on delete cascade not null,
      trip uuid, model uuid references models not null,kind text not null check(kind in ('live','video')),
      created timestamptz default now(), touched timestamptz default now(), stopped timestamptz, seq int default -1,
      last_alert timestamptz,consent boolean not null default false, request_key uuid, unique(uid,request_key),
      foreign key(trip,uid) references trips(id,uid) on delete cascade);
    create index personal on sources(uid,created desc);
    create unique index live_source on sources(uid) where kind='live' and stopped is null;
    create table samples(id uuid primary key default gen_random_uuid(), source uuid references sources on delete cascade not null,
      lat double precision not null check(lat between -90 and 90),lng double precision not null check(lng between -180 and 180),
      accuracy real not null check(accuracy>0), observed timestamptz not null,unique(source,observed));
    create index viewport on samples using gist(point(lng,lat));
    do $$ begin
     if exists(select from pg_available_extensions where name='postgis') then
       create extension if not exists postgis;
       execute 'alter table samples add column geo geography(point,4326) generated always as (ST_SetSRID(ST_MakePoint(lng,lat),4326)::geography) stored';
       execute 'create index nearby on samples using gist(geo)';
     end if;
    end $$;
    create table jobs(id uuid primary key references sources on delete cascade, status text default 'queued' not null
      check(status in ('queued','running','complete','failed','cancelled')), progress real check(progress between 0 and 1),
      attempts int default 0, due timestamptz default now(), lease uuid, error text, meta jsonb);
    create index queue on jobs(status,due);
    create table frames(id uuid primary key default gen_random_uuid(), source uuid references sources on delete cascade not null,
      seq int not null, seen timestamptz, seconds double precision, width int not null,height int not null,
      ms real not null, sample uuid references samples on delete set null,unique(source,seq));
    create table tracks(id uuid primary key,source uuid references sources on delete cascade not null,
      last_seq int not null,hits int not null, last_box jsonb not null, updated double precision not null);
    create index recent on tracks(source,updated);
    create table observations(id uuid primary key default gen_random_uuid(),frame uuid references frames on delete cascade not null,
      track uuid references tracks on delete cascade not null, confidence real not null check(confidence between 0 and 1),
      box jsonb not null, created timestamptz default now(),unique(track,frame));
    create index evidence on observations(frame);
    create table alerts(id uuid primary key default gen_random_uuid(),track uuid unique references tracks on delete cascade not null,
      observation uuid references observations on delete cascade not null, created timestamptz default now(),ack timestamptz);
    create table deliveries(alert uuid primary key references alerts on delete cascade,
      status text check(status in ('Queued','Attempting','Accepted','Failed')), attempts int default 0,due timestamptz default now(),error text);
    create table workers(id uuid primary key, touched timestamptz default now(),model uuid references models);
    grant select,insert,update,delete on accounts,sessions,limits,trips,sources,samples,jobs,frames,tracks,observations,alerts,deliveries,workers to service;
    grant select on experiments,models to service;
    grant select,insert on audit,deployments to service;
    revoke update on accounts from service;
    grant update(password,buzzer,mail,recovery,deadline) on accounts to service;
    revoke insert on accounts from service;
    grant insert(email,password) on accounts to service;
    """)


def downgrade():
    raise RuntimeError("Restore verified prior snapshot in isolation before switching databases")
