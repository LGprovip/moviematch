from pathlib import Path

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.queries import CREATE_USER, GET_USER_BY_EMAIL, GET_USER_BY_ID
from app.security import hash_password, verify_password

BASE_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=BASE_DIR / "templates")

router = APIRouter(tags=["Auth"])


def get_current_user(request: Request, db: Session = Depends(get_db)):
    user_id = request.session.get("user_id")
    if not user_id:
        return None
    return db.execute(GET_USER_BY_ID, {"user_id": int(user_id)}).mappings().first()


@router.get("/register", response_class=HTMLResponse, include_in_schema=False)
def register_page(request: Request, current_user=Depends(get_current_user)):
    if current_user:
        return RedirectResponse(url="/", status_code=303)
    return templates.TemplateResponse(
        request=request,
        name="register.html",
        context={"current_user": None, "error": None, "email": ""},
    )


@router.post("/register", response_class=HTMLResponse, include_in_schema=False)
def register_submit(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
    password_confirm: str = Form(...),
    db: Session = Depends(get_db),
):
    clean_email = email.strip().lower()
    if len(clean_email) < 5 or "@" not in clean_email:
        return templates.TemplateResponse(
            request=request,
            name="register.html",
            status_code=400,
            context={"current_user": None, "error": "Email không hợp lệ.", "email": clean_email},
        )
    if len(password) < 8:
        return templates.TemplateResponse(
            request=request,
            name="register.html",
            status_code=400,
            context={"current_user": None, "error": "Mật khẩu phải có ít nhất 8 ký tự.", "email": clean_email},
        )
    if password != password_confirm:
        return templates.TemplateResponse(
            request=request,
            name="register.html",
            status_code=400,
            context={"current_user": None, "error": "Mật khẩu xác nhận không khớp.", "email": clean_email},
        )

    existing = db.execute(GET_USER_BY_EMAIL, {"email": clean_email}).mappings().first()
    if existing:
        return templates.TemplateResponse(
            request=request,
            name="register.html",
            status_code=400,
            context={"current_user": None, "error": "Email đã được đăng ký.", "email": clean_email},
        )

    try:
        user = db.execute(
            CREATE_USER,
            {"email": clean_email, "password_hash": hash_password(password)},
        ).mappings().first()
        db.commit()
    except IntegrityError:
        db.rollback()
        return templates.TemplateResponse(
            request=request,
            name="register.html",
            status_code=400,
            context={"current_user": None, "error": "Email đã được đăng ký.", "email": clean_email},
        )

    request.session.clear()
    request.session["user_id"] = user["id"]
    return RedirectResponse(url="/", status_code=303)


@router.get("/login", response_class=HTMLResponse, include_in_schema=False)
def login_page(request: Request, current_user=Depends(get_current_user)):
    if current_user:
        return RedirectResponse(url="/", status_code=303)
    return templates.TemplateResponse(
        request=request,
        name="login.html",
        context={"current_user": None, "error": None, "email": ""},
    )


@router.post("/login", response_class=HTMLResponse, include_in_schema=False)
def login_submit(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db),
):
    clean_email = email.strip().lower()
    user = db.execute(GET_USER_BY_EMAIL, {"email": clean_email}).mappings().first()
    if not user or not verify_password(password, user["password_hash"]):
        return templates.TemplateResponse(
            request=request,
            name="login.html",
            status_code=401,
            context={"current_user": None, "error": "Sai email hoặc mật khẩu.", "email": clean_email},
        )

    request.session.clear()
    request.session["user_id"] = user["id"]
    return RedirectResponse(url="/", status_code=303)


@router.post("/logout", include_in_schema=False)
def logout_submit(request: Request):
    request.session.clear()
    return RedirectResponse(url="/login", status_code=303)
