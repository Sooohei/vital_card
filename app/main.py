from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, PlainTextResponse
from fastapi.templating import Jinja2Templates

from app.security import BasicAuthMiddleware

BASE_DIR = Path(__file__).resolve().parent

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(BasicAuthMiddleware)

templates = Jinja2Templates(directory=BASE_DIR / "templates")


@app.get("/robots.txt", response_class=PlainTextResponse)
def robots() -> str:
    return (BASE_DIR / "static" / "robots.txt").read_text()


@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    return templates.TemplateResponse(request, "index.html")
