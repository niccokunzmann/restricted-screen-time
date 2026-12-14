-- One settings code for the computer instead of one per session.
-- The parent already has the first session's settings code in the
-- authenticator app, so that one becomes the settings code of the computer.
-- depends: 0001_initial

ALTER TABLE settings ADD COLUMN settings_secret TEXT;
ALTER TABLE settings ADD COLUMN last_settings_step INTEGER NOT NULL DEFAULT -1;

UPDATE settings SET
    settings_secret = (SELECT settings_secret FROM sessions ORDER BY position LIMIT 1),
    last_settings_step = coalesce(
        (SELECT last_settings_step FROM sessions ORDER BY position LIMIT 1), -1);

-- SQLite cannot drop a column that a CHECK constraint uses: rebuild the table.
CREATE TABLE sessions_new (
    id               TEXT    PRIMARY KEY,
    position         INTEGER NOT NULL,
    name             TEXT    NOT NULL UNIQUE COLLATE NOCASE
                     CHECK (length(name) BETWEEN 1 AND 30),
    minutes          INTEGER NOT NULL CHECK (minutes BETWEEN 1 AND 1440),
    unlock_secret    TEXT    NOT NULL,
    last_unlock_step INTEGER NOT NULL DEFAULT -1
);
INSERT INTO sessions_new (id, position, name, minutes, unlock_secret, last_unlock_step)
    SELECT id, position, name, minutes, unlock_secret, last_unlock_step FROM sessions;
DROP TABLE sessions;
ALTER TABLE sessions_new RENAME TO sessions;
