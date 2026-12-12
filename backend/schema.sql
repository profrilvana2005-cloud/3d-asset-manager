-- Database schema (SQLite). Created automatically when the server starts.

CREATE TABLE IF NOT EXISTS projects (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS assets (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id     INTEGER NOT NULL REFERENCES projects(id),
    filename       TEXT NOT NULL,          -- original file name
    stored_path    TEXT NOT NULL,          -- path inside data/uploads
    format         TEXT NOT NULL,          -- GLB / GLTF / OBJ
    file_size      INTEGER NOT NULL,       -- bytes
    category       TEXT,                   -- vehicle, character, furniture ...
    confidence     REAL,                   -- 0..1 how sure the tagger is
    tags_json      TEXT,                   -- JSON list of tags
    evidence_json  TEXT,                   -- JSON list: why that category was chosen
    description    TEXT,                   -- generated one-line description
    tag_source     TEXT,                   -- rules | vision | manual
    metadata_json  TEXT,                   -- JSON: triangles, colours, size, parts ...
    has_thumbnail  INTEGER DEFAULT 0,
    version        INTEGER DEFAULT 1,
    uploaded_at    REAL NOT NULL           -- unix time
);

CREATE INDEX IF NOT EXISTS idx_assets_category ON assets(category);

CREATE TABLE IF NOT EXISTS activity (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    asset_id    INTEGER REFERENCES assets(id),
    action      TEXT NOT NULL,             -- uploaded | ai-tagged | edited
    detail      TEXT,
    created_at  REAL NOT NULL
);
