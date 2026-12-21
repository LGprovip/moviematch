# MovieMatch

Hệ thống gợi ý phim sử dụng MovieLens Latest Small, item-item adjusted cosine + significance weighting, FastAPI, Jinja2, Auth (Argon2 + Session) và PostgreSQL.

## Chạy cục bộ
1. Tạo virtual environment Python 3.12 và kích hoạt.
2. `pip install -r requirements-train.txt`
3. Đảm bảo `data/ml-latest-small/movies.csv` và `ratings.csv` đã có.
4. `python scripts/build_recommendations.py`
5. Khai báo `DATABASE_URL` và `SESSION_SECRET`.
6. `python scripts/load_to_postgres.py`
7. `uvicorn app.main:app --reload`
