"""管理画面。画面のどこからもリンクせず、ADMIN_PASSWORD を知っている人だけが入れる。"""

from typing import Annotated

from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from app.disaster import end_disaster, get_disaster, start_disaster
from app.security import (
    ADMIN_COOKIE,
    admin_password,
    admin_session_value,
    check_admin_password,
    is_admin,
    is_secure_env,
)
from app.web import SessionDep, templates

router = APIRouter(prefix="/admin")

ADMIN_COOKIE_MAX_AGE = 60 * 60 * 12  # 12 時間


def require_enabled() -> None:
    # 未設定なら管理画面の存在自体を見せない
    if not admin_password():
        raise HTTPException(status_code=404)


def require_admin(request: Request) -> None:
    require_enabled()
    if not is_admin(request.cookies.get(ADMIN_COOKIE)):
        raise HTTPException(status_code=403)


@router.get("", response_class=HTMLResponse)
def admin_page(request: Request, session: SessionDep):
    require_enabled()
    if not is_admin(request.cookies.get(ADMIN_COOKIE)):
        return templates.TemplateResponse(request, "admin_login.html")
    return templates.TemplateResponse(
        request, "admin.html", {"disaster": get_disaster(session)}
    )


@router.post("/login")
def login(request: Request, password: Annotated[str, Form()]):
    require_enabled()
    if not check_admin_password(password):
        return templates.TemplateResponse(
            request,
            "admin_login.html",
            {"error": "パスワードが違います"},
            status_code=401,
        )
    response = RedirectResponse("/admin", status_code=303)
    response.set_cookie(
        ADMIN_COOKIE,
        admin_session_value(admin_password()),
        max_age=ADMIN_COOKIE_MAX_AGE,
        httponly=True,
        samesite="strict",  # 他サイトからの操作で災害状態を切り替えられないようにする
        secure=is_secure_env(),
    )
    return response


@router.post("/logout")
def logout() -> Response:
    response = RedirectResponse("/admin", status_code=303)
    response.delete_cookie(ADMIN_COOKIE)
    return response


@router.post("/disaster")
def toggle_disaster(request: Request, session: SessionDep, action: Annotated[str, Form()]):
    require_admin(request)
    if action == "start":
        start_disaster(session)
    elif action == "end":
        end_disaster(session)
    else:
        raise HTTPException(status_code=422)
    return RedirectResponse("/admin", status_code=303)
