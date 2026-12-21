from sqlalchemy import text

SEARCH_MOVIES = text("""
    SELECT movie_id, title, genres, average_rating, rating_count
    FROM movies
    WHERE LOWER(title) LIKE LOWER(:pattern)
    ORDER BY rating_count DESC, average_rating DESC
    LIMIT :limit
""")

GET_MOVIE = text("""
    SELECT movie_id, title, genres, average_rating, rating_count
    FROM movies
    WHERE movie_id = :movie_id
""")

GET_SIMILAR_MOVIES = text("""
    SELECT
        m.movie_id,
        m.title,
        m.genres,
        m.average_rating,
        m.rating_count,
        s.similarity,
        s.common_raters,
        s.rank
    FROM movie_similarities AS s
    JOIN movies AS m ON m.movie_id = s.similar_movie_id
    WHERE s.movie_id = :movie_id
    ORDER BY s.rank
    LIMIT :limit
""")

GET_USER_BY_EMAIL = text("""
    SELECT id, email, password_hash, created_at
    FROM users
    WHERE LOWER(email) = LOWER(:email)
""")

GET_USER_BY_ID = text("""
    SELECT id, email, created_at
    FROM users
    WHERE id = :user_id
""")

CREATE_USER = text("""
    INSERT INTO users (email, password_hash)
    VALUES (LOWER(:email), :password_hash)
    RETURNING id, email, created_at
""")

IS_FAVORITE = text("""
    SELECT 1
    FROM user_favorites
    WHERE user_id = :user_id AND movie_id = :movie_id
""")

ADD_FAVORITE = text("""
    INSERT INTO user_favorites (user_id, movie_id)
    VALUES (:user_id, :movie_id)
    ON CONFLICT (user_id, movie_id) DO NOTHING
""")

REMOVE_FAVORITE = text("""
    DELETE FROM user_favorites
    WHERE user_id = :user_id AND movie_id = :movie_id
""")

LIST_USER_FAVORITES = text("""
    SELECT m.movie_id, m.title, m.genres, m.average_rating, m.rating_count, uf.created_at
    FROM user_favorites AS uf
    JOIN movies AS m ON m.movie_id = uf.movie_id
    WHERE uf.user_id = :user_id
    ORDER BY uf.created_at DESC
""")
