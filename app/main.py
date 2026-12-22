from pathlib import Path
import re

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import text
from sqlalchemy.orm import Session
from starlette.middleware.sessions import SessionMiddleware

from app.auth import get_current_user, router as auth_router
from app.database import get_db
from app.queries import (
    ADD_FAVORITE,
    DATASET_STATS,
    FEATURED_MOVIES,
    GET_MOVIE,
    GET_SIMILAR_MOVIES,
    IS_FAVORITE,
    LIST_USER_FAVORITES,
    RANDOM_POPULAR_MOVIE,
    REMOVE_FAVORITE,
    SEARCH_MOVIES,
)
from app.security import IS_HTTPS, SESSION_SECRET

BASE_DIR = Path(__file__).resolve().parent

app = FastAPI(
    title="MovieMatch Studio",
    description="Cinema Recommender Studio - MovieLens item-item adjusted cosine.",
    version="2.0.0",
)

app.add_middleware(
    SessionMiddleware,
    secret_key=SESSION_SECRET,
    same_site="lax",
    https_only=IS_HTTPS,
    max_age=60 * 60 * 24 * 7,
)

app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "templates")

app.include_router(auth_router)

_YEAR_RE = re.compile(r"\((\d{4})\)\s*$")
_VALID_SORTS = {"popular", "rating", "newest"}

FALLBACK_SIMILAR_MOVIES = text("""
    SELECT
        m.movie_id,
        m.title,
        m.genres,
        COALESCE(m.average_rating, 0.0) AS average_rating,
        COALESCE(m.rating_count, 0) AS rating_count,
        0.0::float AS similarity,
        0::int AS common_raters,
        ROW_NUMBER() OVER (
            ORDER BY
                (
                    (COALESCE(m.rating_count, 0)::float / (COALESCE(m.rating_count, 0) + 25.0))
                    * COALESCE(m.average_rating, 0.0)
                    + (25.0 / (COALESCE(m.rating_count, 0) + 25.0)) * 3.5
                ) DESC,
                COALESCE(m.rating_count, 0) DESC,
                m.title ASC
        ) AS rank
    FROM movies AS m
    WHERE m.movie_id != :movie_id
      AND COALESCE(m.rating_count, 0) >= 10
      AND (
          :primary_genre = ''
          OR m.genres ILIKE :genre_pattern
      )
    LIMIT :limit
""")


def _extract_year(title: str | None) -> int | None:
    if not title:
        return None
    m = _YEAR_RE.search(title.strip())
    if m:
        return int(m.group(1))
    if "(" in title and ")" in title:
        yr_str = title[title.rfind("(") + 1 : title.rfind(")")]
        yr_digits = "".join(ch for ch in yr_str if ch.isdigit())[:4]
        if len(yr_digits) == 4:
            return int(yr_digits)
    return None


def _bayesian_score(movie: dict, m: float = 25.0, c: float = 3.5) -> float:
    v = float(movie.get("rating_count") or 0)
    r = float(movie.get("average_rating") or 0.0)
    if v <= 0:
        return 0.0
    return (v / (v + m)) * r + (m / (v + m)) * c


def _search_patterns(query: str) -> tuple[str, str]:
    q = " ".join(query.strip().split())
    pattern = f"%{q}%"
    lower = q.lower()
    for article in ("the ", "a ", "an "):
        if lower.startswith(article):
            base = q[len(article) :].strip()
            cap_article = q[: len(article) - 1]
            inverted = f"%{base}, {cap_article}%"
            return pattern, inverted
    return pattern, pattern


def _filter_and_sort_movies(
    db: Session,
    *,
    q: str = "",
    genre: str = "ALL",
    decade: str = "ALL",
    sort: str = "popular",
) -> tuple[list[dict], int]:
    clean_query = q.strip()
    clean_genre = (genre or "ALL").strip()
    clean_decade = (decade or "ALL").strip()
    clean_sort = sort if sort in _VALID_SORTS else "popular"

    fetch_limit = 50000
    if clean_query:
        pattern, pattern_inverted = _search_patterns(clean_query)
        raw_movies = (
            db.execute(
                SEARCH_MOVIES,
                {
                    "pattern": pattern,
                    "pattern_inverted": pattern_inverted,
                    "limit": fetch_limit,
                },
            )
            .mappings()
            .all()
        )
    else:
        raw_movies = (
            db.execute(
                FEATURED_MOVIES,
                {"limit": fetch_limit},
            )
            .mappings()
            .all()
        )

    movies = [dict(m) for m in raw_movies]

    if clean_genre and clean_genre.upper() != "ALL":
        genre_l = clean_genre.lower()
        movies = [m for m in movies if genre_l in (m.get("genres") or "").lower()]

    if clean_decade and clean_decade.upper() != "ALL":
        decade_norm = clean_decade.lower().rstrip("s").strip()
        if decade_norm == "classic":
            filtered = []
            for m in movies:
                yr = _extract_year(m.get("title"))
                if yr is not None and yr < 1980:
                    filtered.append(m)
            movies = filtered
        else:
            try:
                d_start = int(decade_norm)
                filtered = []
                for m in movies:
                    yr = _extract_year(m.get("title"))
                    if yr is not None and d_start <= yr < d_start + 10:
                        filtered.append(m)
                movies = filtered
            except ValueError:
                pass

    if clean_sort == "rating":
        min_votes = 20
        movies = [m for m in movies if int(m.get("rating_count") or 0) >= min_votes]
        movies.sort(
            key=lambda m: (
                _bayesian_score(m, m=25.0, c=3.5),
                float(m.get("average_rating") or 0.0),
                int(m.get("rating_count") or 0),
            ),
            reverse=True,
        )
    elif clean_sort == "newest":
        movies.sort(
            key=lambda m: (
                _extract_year(m.get("title")) or -1,
                int(m.get("rating_count") or 0),
                float(m.get("average_rating") or 0.0),
            ),
            reverse=True,
        )
    else:
        movies.sort(
            key=lambda m: (
                int(m.get("rating_count") or 0),
                float(m.get("average_rating") or 0.0),
            ),
            reverse=True,
        )

    return movies, len(movies)


def _get_recommendations_with_fallback(
    db: Session,
    *,
    movie_id: int,
    genres: str | None,
    limit: int = 20,
) -> tuple[list[dict], bool]:
    rows = (
        db.execute(
            GET_SIMILAR_MOVIES,
            {"movie_id": movie_id, "limit": limit},
        )
        .mappings()
        .all()
    )
    if rows:
        return [dict(r) for r in rows], False

    genre_parts = [
        g.strip()
        for g in (genres or "").split("|")
        if g.strip() and g.strip() != "(no genres listed)"
    ]
    primary_genre = genre_parts[0] if genre_parts else ""
    fallback_rows = (
        db.execute(
            FALLBACK_SIMILAR_MOVIES,
            {
                "movie_id": movie_id,
                "primary_genre": primary_genre,
                "genre_pattern": f"%{primary_genre}%",
                "limit": min(limit, 12),
            },
        )
        .mappings()
        .all()
    )
    if fallback_rows:
        return [dict(r) for r in fallback_rows], True

    # Dự phòng cuối cùng nếu thể loại đặc thù không có đủ phim >= 10 lượt đánh giá
    broad_rows = (
        db.execute(
            FALLBACK_SIMILAR_MOVIES,
            {
                "movie_id": movie_id,
                "primary_genre": "",
                "genre_pattern": "%",
                "limit": min(limit, 12),
            },
        )
        .mappings()
        .all()
    )
    return [dict(r) for r in broad_rows], bool(broad_rows)


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def home(
    request: Request,
    q: str = Query(default="", max_length=100),
    genre: str = Query(default="ALL", max_length=40),
    decade: str = Query(default="ALL", max_length=16),
    sort: str = Query(default="popular", max_length=20),
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=24, ge=12, le=120),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    if not current_user:
        return RedirectResponse(url="/login", status_code=303)

    clean_query = q.strip()
    clean_genre = genre.strip() or "ALL"
    clean_decade = decade.strip() or "ALL"
    clean_sort = sort if sort in _VALID_SORTS else "popular"

    movies, total_matched = _filter_and_sort_movies(
        db,
        q=clean_query,
        genre=clean_genre,
        decade=clean_decade,
        sort=clean_sort,
    )

    total_pages = max(1, (total_matched + per_page - 1) // per_page)
    page = min(page, total_pages)
    start_idx = (page - 1) * per_page
    paged_movies = movies[start_idx : start_idx + per_page]

    stats_row = db.execute(DATASET_STATS).mappings().first()
    stats = dict(stats_row) if stats_row else {}
    total_catalog = int(stats.get("total_movies") or 9742)

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "query": clean_query,
            "genre": clean_genre,
            "decade": clean_decade,
            "sort": clean_sort,
            "movies": paged_movies,
            "total_matched": total_matched,
            "total_catalog": total_catalog,
            "page": page,
            "per_page": per_page,
            "total_pages": total_pages,
            "stats": stats,
            "current_user": current_user,
            "active_tab": "explore",
        },
    )


@app.get("/random", include_in_schema=False)
def random_movie(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    if not current_user:
        return RedirectResponse(url="/login", status_code=303)
    row = db.execute(RANDOM_POPULAR_MOVIE).mappings().first()
    if not row:
        return RedirectResponse(url="/", status_code=303)
    return RedirectResponse(url=f"/recommendations/{row['movie_id']}", status_code=303)


@app.get("/blend", response_class=HTMLResponse, include_in_schema=False)
def blend_page(
    request: Request,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    if not current_user:
        return RedirectResponse(url="/login", status_code=303)
    featured = db.execute(FEATURED_MOVIES, {"limit": 30}).mappings().all()
    return templates.TemplateResponse(
        request=request,
        name="blend.html",
        context={
            "movies": [dict(m) for m in featured],
            "current_user": current_user,
            "active_tab": "blend",
        },
    )


@app.get("/stats", response_class=HTMLResponse, include_in_schema=False)
def stats_page(
    request: Request,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    if not current_user:
        return RedirectResponse(url="/login", status_code=303)
    stats = db.execute(DATASET_STATS).mappings().first()
    top_movies = db.execute(FEATURED_MOVIES, {"limit": 12}).mappings().all()
    return templates.TemplateResponse(
        request=request,
        name="stats.html",
        context={
            "stats": dict(stats) if stats else {},
            "top_movies": [dict(m) for m in top_movies],
            "current_user": current_user,
            "active_tab": "stats",
        },
    )


@app.get("/recommendations/{movie_id}", response_class=HTMLResponse, include_in_schema=False)
def recommendation_page(
    request: Request,
    movie_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    if not current_user:
        return RedirectResponse(url="/login", status_code=303)
    movie = db.execute(GET_MOVIE, {"movie_id": movie_id}).mappings().first()
    if movie is None:
        raise HTTPException(status_code=404, detail="Khong tim thay phim.")

    movie_dict = dict(movie)
    recommendations, is_fallback = _get_recommendations_with_fallback(
        db,
        movie_id=movie_id,
        genres=movie_dict.get("genres"),
        limit=20,
    )

    is_favorite = False
    if current_user:
        is_favorite = (
            db.execute(
                IS_FAVORITE,
                {"user_id": current_user["id"], "movie_id": movie_id},
            ).first()
            is not None
        )

    return templates.TemplateResponse(
        request=request,
        name="recommendations.html",
        context={
            "movie": movie_dict,
            "recommendations": recommendations,
            "is_fallback": is_fallback,
            "current_user": current_user,
            "is_favorite": is_favorite,
            "active_tab": "explore",
        },
    )


@app.post("/favorites/{movie_id}/toggle", include_in_schema=False)
def toggle_favorite(
    movie_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    if not current_user:
        return RedirectResponse(url="/login", status_code=303)

    movie = db.execute(GET_MOVIE, {"movie_id": movie_id}).mappings().first()
    if movie is None:
        raise HTTPException(status_code=404, detail="Khong tim thay phim.")

    exists = (
        db.execute(
            IS_FAVORITE,
            {"user_id": current_user["id"], "movie_id": movie_id},
        ).first()
        is not None
    )

    if exists:
        db.execute(REMOVE_FAVORITE, {"user_id": current_user["id"], "movie_id": movie_id})
    else:
        db.execute(ADD_FAVORITE, {"user_id": current_user["id"], "movie_id": movie_id})
    db.commit()

    return RedirectResponse(url=f"/recommendations/{movie_id}", status_code=303)


@app.get("/favorites", response_class=HTMLResponse, include_in_schema=False)
def favorites_page(
    request: Request,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    if not current_user:
        return RedirectResponse(url="/login", status_code=303)

    favorites = db.execute(
        LIST_USER_FAVORITES,
        {"user_id": current_user["id"]},
    ).mappings().all()

    return templates.TemplateResponse(
        request=request,
        name="favorites.html",
        context={
            "current_user": current_user,
            "favorites": [dict(f) for f in favorites],
            "active_tab": "favorites",
        },
    )


@app.get("/api/movies/explore", tags=["Movies"])
def explore_movies_api(
    q: str = Query(default="", max_length=100),
    genre: str = Query(default="ALL", max_length=40),
    decade: str = Query(default="ALL", max_length=16),
    sort: str = Query(default="popular", max_length=20),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=24, ge=1, le=120),
    db: Session = Depends(get_db),
):
    movies, total_matched = _filter_and_sort_movies(
        db,
        q=q,
        genre=genre,
        decade=decade,
        sort=sort,
    )
    batch = movies[offset : offset + limit]
    return {
        "total_matched": total_matched,
        "offset": offset,
        "limit": limit,
        "has_more": offset + len(batch) < total_matched,
        "movies": batch,
    }


@app.get("/api/movies", tags=["Movies"])
def search_movies_api(
    q: str = Query(min_length=1, max_length=100),
    limit: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db),
):
    pattern, pattern_inverted = _search_patterns(q)
    rows = (
        db.execute(
            SEARCH_MOVIES,
            {
                "pattern": pattern,
                "pattern_inverted": pattern_inverted,
                "limit": limit,
            },
        )
        .mappings()
        .all()
    )
    return [dict(row) for row in rows]


@app.get("/api/movies/{movie_id}/similar", tags=["Recommendations"])
def similar_movies_api(
    movie_id: int,
    limit: int = Query(default=20, ge=1, le=20),
    db: Session = Depends(get_db),
):
    movie = db.execute(GET_MOVIE, {"movie_id": movie_id}).mappings().first()
    if movie is None:
        raise HTTPException(status_code=404, detail="Khong tim thay phim.")

    movie_dict = dict(movie)
    rows, is_fallback = _get_recommendations_with_fallback(
        db,
        movie_id=movie_id,
        genres=movie_dict.get("genres"),
        limit=limit,
    )
    return {
        "movie": movie_dict,
        "is_fallback": is_fallback,
        "recommendations": rows,
    }


@app.get("/health", include_in_schema=False)
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok", "database": "connected"}
