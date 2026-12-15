-- Install new versions automatically (on by default).
-- depends: 0003_appearance

ALTER TABLE settings ADD COLUMN auto_update INTEGER NOT NULL DEFAULT 1
    CHECK (auto_update IN (0, 1));
