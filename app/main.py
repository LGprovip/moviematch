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
    GET_MOVIE,
    GET_SIMILAR_MOVIES,
    IS_FAVORITE,
    LIST_USER_FAVORITES,
    REMOVE_FAVORITE,
    SEARCH_MOVIES,
)
from app.security import IS_HTTPS, SESSION_SECRET

BASE_DIR = Path(__file__).resolve().parent

app = FastAPI(
    title="MovieMatch",
    description="He thong goi y phim MovieLens theo item-item collaborative filtering.",
    version="1.1.0",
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
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    movies = []
    clean_query = q.strip()
    if clean_query:
        movies = db.execute(
            SEARCH_MOVIES,
            {"pattern": f"%{clean_query}%", "limit": 20},
        ).mappings().all()

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "query": clean_query,
            "movies": movies,
            "current_user": current_user,
        },
    )


@app.get("/recommendations/{movie_id}", response_class=HTMLResponse, include_in_schema=False)
def recommendation_page(
    request: Request,
    movie_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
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
            "movie": movie,
            "recommendations": recommendations,
            "current_user": current_user,
            "is_favorite": is_favorite,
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
        context={"current_user": current_user, "favorites": favorites},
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
