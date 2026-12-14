CREATE TABLE IF NOT EXISTS users (
    id            TEXT PRIMARY KEY,
    username      TEXT NOT NULL,
    username_key  TEXT NOT NULL,
    display_name  TEXT NOT NULL,
    avatar        TEXT NOT NULL DEFAULT '',
    created_at    INTEGER NOT NULL,
    last_seen     INTEGER NOT NULL DEFAULT 0,
    game_name     TEXT NOT NULL DEFAULT '',
    game_started  INTEGER NOT NULL DEFAULT 0,
    music_title   TEXT NOT NULL DEFAULT '',
    music_artist  TEXT NOT NULL DEFAULT '',
    music_source  TEXT NOT NULL DEFAULT '',
    presence_at   INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_users_key ON users(username_key);

CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id    TEXT NOT NULL,
    created_at INTEGER NOT NULL,
    expires_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id);

CREATE TABLE IF NOT EXISTS friendships (
    user_a       TEXT NOT NULL,
    user_b       TEXT NOT NULL,
    status       TEXT NOT NULL,
    requested_by TEXT NOT NULL,
    created_at   INTEGER NOT NULL,
    updated_at   INTEGER NOT NULL,
    PRIMARY KEY (user_a, user_b)
);
CREATE INDEX IF NOT EXISTS idx_friends_a ON friendships(user_a);
CREATE INDEX IF NOT EXISTS idx_friends_b ON friendships(user_b);
