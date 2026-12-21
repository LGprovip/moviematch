BEGIN;

CREATE TABLE IF NOT EXISTS movies (
    movie_id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    genres TEXT NOT NULL DEFAULT '',
    average_rating REAL NOT NULL DEFAULT 0,
    rating_count INTEGER NOT NULL DEFAULT 0,
    CHECK (average_rating >= 0 AND average_rating <= 5),
    CHECK (rating_count >= 0)
);

CREATE TABLE IF NOT EXISTS movie_similarities (
    movie_id INTEGER NOT NULL
        REFERENCES movies (movie_id) ON DELETE CASCADE,
    similar_movie_id INTEGER NOT NULL
        REFERENCES movies (movie_id) ON DELETE CASCADE,
    similarity REAL NOT NULL,
    common_raters SMALLINT NOT NULL,
    rank SMALLINT NOT NULL,
    PRIMARY KEY (movie_id, similar_movie_id),
    CHECK (movie_id <> similar_movie_id),
    CHECK (similarity >= -1 AND similarity <= 1),
    CHECK (common_raters >= 0),
    CHECK (rank >= 1)
);

CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS user_favorites (
    user_id INTEGER NOT NULL
        REFERENCES users (id) ON DELETE CASCADE,
    movie_id INTEGER NOT NULL
        REFERENCES movies (movie_id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (user_id, movie_id)
);

CREATE INDEX IF NOT EXISTS idx_movies_lower_title
    ON movies (LOWER(title));

CREATE UNIQUE INDEX IF NOT EXISTS idx_similarity_movie_rank
    ON movie_similarities (movie_id, rank);

CREATE UNIQUE INDEX IF NOT EXISTS idx_users_lower_email
    ON users (LOWER(email));

COMMIT;
