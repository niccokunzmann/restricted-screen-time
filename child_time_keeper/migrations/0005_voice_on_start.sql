-- Play the "when the lock becomes active" messages also when the app starts
-- with the lock (for example after a reboot). Off by default.
-- depends: 0004_auto_update

ALTER TABLE settings ADD COLUMN voice_on_start INTEGER NOT NULL DEFAULT 0
    CHECK (voice_on_start IN (0, 1));
