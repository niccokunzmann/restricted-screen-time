-- Every session gets the computer's settings code back.
CREATE TABLE sessions_old (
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
INSERT INTO sessions_old
    SELECT s.id, s.position, s.name, s.minutes, s.unlock_secret,
           (SELECT settings_secret FROM settings WHERE id = 1), s.last_unlock_step,
           coalesce((SELECT last_settings_step FROM settings WHERE id = 1), -1)
    FROM sessions AS s;
DROP TABLE sessions;
ALTER TABLE sessions_old RENAME TO sessions;

ALTER TABLE settings DROP COLUMN last_settings_step;
ALTER TABLE settings DROP COLUMN settings_secret;
