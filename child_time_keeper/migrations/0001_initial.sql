-- Initial schema.
-- Migrations are applied in file name order at start-up (yoyo-migrations).
-- Never edit a released migration: add 0002_<name>.sql (and .rollback.sql)
-- with "-- depends: 0001_initial" instead.

CREATE TABLE settings (
    id                     INTEGER PRIMARY KEY CHECK (id = 1),
    laptop_name            TEXT    NOT NULL CHECK (length(laptop_name) BETWEEN 1 AND 40),
    default_unlock_minutes INTEGER NOT NULL CHECK (default_unlock_minutes BETWEEN 1 AND 1440),
    maximize_foreground    INTEGER NOT NULL CHECK (maximize_foreground IN (0, 1)),
    block_action           TEXT    NOT NULL
                           CHECK (block_action IN ('lock', 'suspend', 'shutdown', 'none')),
    grace_seconds          INTEGER NOT NULL CHECK (grace_seconds BETWEEN 10 AND 600),
    timer_seconds          INTEGER NOT NULL CHECK (timer_seconds BETWEEN 1 AND 600),
    paused                 INTEGER NOT NULL CHECK (paused IN (0, 1)),
    pause_until            REAL    NOT NULL DEFAULT 0,
    CHECK (timer_seconds <= grace_seconds)
);

CREATE TABLE sessions (
    id                 TEXT    PRIMARY KEY,
    position           INTEGER NOT NULL,
    name               TEXT    NOT NULL UNIQUE COLLATE NOCASE
                       CHECK (length(name) BETWEEN 1 AND 30),
    minutes            INTEGER NOT NULL CHECK (minutes BETWEEN 1 AND 1440),
    unlock_secret      TEXT    NOT NULL,
    settings_secret    TEXT    NOT NULL CHECK (settings_secret <> unlock_secret),
    last_unlock_step   INTEGER NOT NULL DEFAULT -1,
    last_settings_step INTEGER NOT NULL DEFAULT -1
);

CREATE TABLE voice_messages (
    id             TEXT    PRIMARY KEY,
    position       INTEGER NOT NULL,
    trigger        TEXT    NOT NULL CHECK (trigger IN ('before', 'on_block')),
    file           TEXT    NOT NULL,
    minutes_before INTEGER NOT NULL CHECK (minutes_before BETWEEN 1 AND 1440)
);

CREATE TABLE state (
    id        INTEGER PRIMARY KEY CHECK (id = 1),
    state     TEXT,
    remaining REAL    NOT NULL DEFAULT 0,
    session   TEXT,
    saved_at  REAL    NOT NULL DEFAULT 0
);
