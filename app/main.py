from pathlib import Path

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


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def home(
    request: Request,
    q: str = Query(default="", max_length=100),
    genre: str = Query(default="", max_length=40),
    decade: str = Query(default="", max_length=16),
    sort: str = Query(default="popular", max_length=20),
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=24, ge=12, le=120),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    if not current_user:
        return RedirectResponse(url="/login", status_code=303)

    clean_query = q.strip()
    has_filter = bool(clean_query) or (genre and genre != "ALL") or (decade and decade != "ALL")
    fetch_limit = 10000 if has_filter else 200

    if clean_query:
        raw_movies = db.execute(
            SEARCH_MOVIES,
            {"pattern": f"%{clean_query}%", "limit": fetch_limit},
        ).mappings().all()
    else:
        raw_movies = db.execute(
            FEATURED_MOVIES,
            {"limit": fetch_limit},
        ).mappings().all()

    movies = [dict(m) for m in raw_movies]

    if genre and genre != "ALL":
        genre_l = genre.lower()
        movies = [m for m in movies if genre_l in (m["genres"] or "").lower()]

    if decade and decade != "ALL":
        decade_clean = decade.rstrip("s").strip()
        try:
            d_start = int(decade_clean)
            filtered = []
            for m in movies:
                title = m["title"] or ""
                if "(" in title and ")" in title:
                    yr_str = title[title.rfind("(") + 1 : title.rfind(")")]
                    yr_digits = "".join(ch for ch in yr_str if ch.isdigit())[:4]
                    if len(yr_digits) == 4 and d_start <= int(yr_digits) < d_start + 10:
                        filtered.append(m)
            movies = filtered
        except ValueError:
            pass

    if sort == "rating":
        movies.sort(key=lambda m: (m["average_rating"], m["rating_count"]), reverse=True)
    elif sort == "title":
        movies.sort(key=lambda m: m["title"])
    else:
        movies.sort(key=lambda m: (m["rating_count"], m["average_rating"]), reverse=True)

    total_matched = len(movies)
    total_pages = max(1, (total_matched + per_page - 1) // per_page)
    page = min(page, total_pages)
    start_idx = (page - 1) * per_page
    paged_movies = movies[start_idx : start_idx + per_page]

    stats = db.execute(DATASET_STATS).mappings().first()

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "query": clean_query,
            "genre": genre or "ALL",
            "decade": decade or "ALL",
            "sort": sort,
            "movies": paged_movies,
            "total_matched": total_matched,
            "page": page,
            "per_page": per_page,
            "total_pages": total_pages,
            "stats": dict(stats) if stats else {},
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

    recommendations = db.execute(
        GET_SIMILAR_MOVIES,
        {"movie_id": movie_id, "limit": 20},
    ).mappings().all()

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
            "movie": dict(movie),
            "recommendations": [dict(r) for r in recommendations],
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


@app.get("/api/movies", tags=["Movies"])
def search_movies_api(
    q: str = Query(min_length=1, max_length=100),
    limit: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db),
):
    rows = db.execute(
        SEARCH_MOVIES,
        {"pattern": f"%{q.strip()}%", "limit": limit},
    ).mappings().all()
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

    rows = db.execute(
        GET_SIMILAR_MOVIES,
        {"movie_id": movie_id, "limit": limit},
    ).mappings().all()
    return {
        "movie": dict(movie),
        "recommendations": [dict(row) for row in rows],
    }


@app.get("/health", include_in_schema=False)
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok", "database": "connected"}
