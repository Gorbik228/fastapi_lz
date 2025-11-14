from fastapi import FastAPI, HTTPException, Request, Form, UploadFile, File
from fastapi.responses import HTMLResponse, RedirectResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.exceptions import RequestValidationError
import uuid
import pandas as pd
from datetime import datetime, timedelta
import hashlib
import os
import shutil
import csv
import uvicorn

app = FastAPI()

app.mount('/static', StaticFiles(directory='static'), name='static')
app.mount('/assets', StaticFiles(directory='assets'), name='assets')
templates = Jinja2Templates(directory="templates")

USERS = 'users.csv'
LOGS = 'logs.csv'
sessions = {}
SESSION_TTL = timedelta(minutes=3)
white_urls = {"/", "/login", "/logout", "/register"}

AVATAR_DIR = "static/avatars"
os.makedirs(AVATAR_DIR, exist_ok=True)

ADMIN_LOGIN = "admin"
ADMIN_PASSWORD = "12345"


def write_log(level: str, event: str, username: str = "", extra: str = ""):
    file_exists = os.path.exists(LOGS)
    with open(LOGS, mode="a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if not file_exists:
            writer.writerow(["time", "level", "event", "username", "extra"])
        writer.writerow([
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            level, event, username, extra
        ])


def ensure_users_csv():
    if not os.path.exists(USERS):
        df = pd.DataFrame(columns=["user", "password", "avatar", "role"])
        df.to_csv(USERS, index=False, encoding="utf-8")


def ensure_admin_user():
    ensure_users_csv()
    users = pd.read_csv(USERS, encoding="utf-8")
    if ADMIN_LOGIN not in users["user"].values:
        admin_hash = hashlib.sha256(ADMIN_PASSWORD.encode()).hexdigest()
        new_admin = pd.DataFrame([[ADMIN_LOGIN, admin_hash, "", "admin"]],
                                 columns=["user", "password", "avatar", "role"])
        users = pd.concat([users, new_admin], ignore_index=True)
        users.to_csv(USERS, index=False, encoding="utf-8")
        write_log("INFO", "Создан админ по умолчанию", ADMIN_LOGIN)


def get_session_user(request: Request):
    session_id = request.cookies.get('session_id')
    if not session_id or session_id not in sessions:
        return None
    created = sessions[session_id]["created"]
    if datetime.now() - created > SESSION_TTL:
        del sessions[session_id]
        return None
    sessions[session_id]["created"] = datetime.now()
    return sessions[session_id]["username"]


@app.middleware("http")
async def check_session(request: Request, call_next):
    path = request.url.path
    if path.startswith('/static') or path.startswith('/assets') or path in white_urls:
        return await call_next(request)
    if path.startswith("/main"):
        return await call_next(request)

    session_user = get_session_user(request)
    if not session_user:
        return RedirectResponse(url='/login')

    return await call_next(request)


@app.get("/", response_class=HTMLResponse)
def root_login(request: Request):
    ensure_admin_user()
    return templates.TemplateResponse("login.html", {"request": request})


@app.get("/login", response_class=HTMLResponse)
def get_login(request: Request):
    ensure_admin_user()
    return templates.TemplateResponse("login.html", {"request": request})


@app.post("/login")
def post_login(request: Request, username: str = Form(...), password: str = Form(...)):
    username = username.strip()
    password = password.strip()

    ensure_admin_user()
    users = pd.read_csv(USERS, encoding="utf-8")

    if username in users['user'].values:
        hashed_password = hashlib.sha256(password.encode()).hexdigest()
        stored_password = users.loc[users["user"] == username, "password"].values[0]

        if stored_password == hashed_password:
            session_id = str(uuid.uuid4())
            sessions[session_id] = {"created": datetime.now(), "username": username}
            response = RedirectResponse(url=f"/welcome/{username}", status_code=302)
            response.set_cookie(key='session_id', value=session_id)
            return response

        return templates.TemplateResponse(
            "login.html",
            {'request': request, 'error': 'Неверный пароль'},
            status_code=200
        )

    return templates.TemplateResponse(
        "login.html",
        {'request': request, 'error': 'Неверный логин'},
        status_code=200
    )


@app.get("/register", response_class=HTMLResponse)
def get_register_page(request: Request):
    ensure_admin_user()
    return templates.TemplateResponse("registr.html", {"request": request})


@app.post("/register")
def register(request: Request,
             username: str = Form(...),
             password: str = Form(...),
             admin_login: str = Form(...),
             admin_password: str = Form(...),
             avatar: UploadFile = File(None)):

    username = username.strip()
    password = password.strip()

    if admin_login != ADMIN_LOGIN or admin_password != ADMIN_PASSWORD:
        return templates.TemplateResponse("registr.html", {
            "request": request,
            "error": "Неверные данные администратора"
        }, status_code=200)

    ensure_admin_user()
    users = pd.read_csv(USERS, encoding="utf-8")

    if username in users["user"].values:
        return templates.TemplateResponse("registr.html", {
            "request": request,
            "error": "Пользователь уже существует"
        }, status_code=200)

    hashed_password = hashlib.sha256(password.encode()).hexdigest()
    avatar_path = ""
    if avatar and avatar.filename:
        avatar_filename = f"{username}_{uuid.uuid4().hex}{os.path.splitext(avatar.filename)[1]}"
        avatar_fs_path = os.path.join(AVATAR_DIR, avatar_filename)
        with open(avatar_fs_path, "wb") as buffer:
            shutil.copyfileobj(avatar.file, buffer)
        avatar_path = "/" + avatar_fs_path.replace("\\", "/")

    role = "admin" if username == ADMIN_LOGIN else "user"
    new_user = pd.DataFrame([[username, hashed_password, avatar_path, role]],
                            columns=["user", "password", "avatar", "role"])
    users = pd.concat([users, new_user], ignore_index=True)
    users.to_csv(USERS, index=False, encoding="utf-8")

    session_id = str(uuid.uuid4())
    sessions[session_id] = {"created": datetime.now(), "username": username}
    response = RedirectResponse(url=f"/welcome/{username}", status_code=302)
    response.set_cookie(key="session_id", value=session_id)
    return response


@app.get("/welcome/{username}", response_class=HTMLResponse)
def welcome_page(request: Request, username: str):
    ensure_admin_user()
    users = pd.read_csv(USERS, encoding="utf-8")
    user_row = users.loc[users["user"] == username]

    if user_row.empty:
        raise HTTPException(status_code=404, detail="Пользователь не найден")

    avatar_path = user_row["avatar"].values[0]
    return templates.TemplateResponse("welcome.html", {
        'request': request,
        'username': username,
        'avatar': avatar_path
    })


@app.get("/logout", response_class=HTMLResponse)
def logout(request: Request):
    session_id = request.cookies.get("session_id")
    if session_id and session_id in sessions:
        del sessions[session_id]

    return templates.TemplateResponse(
        "login.html",
        {'request': request, 'message': 'сессия завершена'},
        status_code=200
    )


@app.get("/main/{username}", response_class=HTMLResponse)
def get_main_page(request: Request, username: str):
    ensure_admin_user()
    users = pd.read_csv(USERS, encoding="utf-8")
    user_row = users.loc[users["user"] == username]

    if user_row.empty:
        raise HTTPException(status_code=404, detail="Пользователь не найден")

    role = user_row["role"].values[0]
    if role != "admin":
        return templates.TemplateResponse("403.html", {'request': request}, status_code=403)

    return templates.TemplateResponse("main.html", {"request": request, "username": username})


@app.exception_handler(404)
def not_found(request: Request, exc):
    return templates.TemplateResponse("404.html", {"request": request}, status_code=404)


@app.exception_handler(RequestValidationError)
def validation_exception_handler(request: Request, exc):
    return PlainTextResponse("Ошибка запроса", status_code=400)


if __name__ == "__main__":
    mode = os.getenv("APP_MODE", "prod")
    if mode == "test":
        ensure_admin_user()
        uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
    else:
        ensure_admin_user()
        uvicorn.run(
            "main:app",
            host="127.0.0.1",
            port=443,
            ssl_certfile="cert.pem",
            ssl_keyfile="key.pem",
        )