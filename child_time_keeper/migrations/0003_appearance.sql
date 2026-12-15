-- Light or dark colours: like the system (default), light or dark.
-- depends: 0002_single_settings_code

ALTER TABLE settings ADD COLUMN appearance TEXT NOT NULL DEFAULT 'system'
    CHECK (appearance IN ('system', 'light', 'dark'));
