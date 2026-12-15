-- The language of the app: "system" (follow the operating system) or a code
-- like "de". See child_time_keeper/i18n.py.
-- depends: 0005_voice_on_start

ALTER TABLE settings ADD COLUMN language TEXT NOT NULL DEFAULT 'system';
