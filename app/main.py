import os
from pathlib import Path

from fastapi import FastAPI, Query, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.cito import CitoClient, CitoError, FighterNotFound
from app.demo import FIGHTERS, DemoClient
from app.stats import compare, summarize
from app.store import Store

HERE = Path(__file__).parent
templates = Jinja2Templates(directory=HERE / "templates")


def make_client():
    api_key = os.getenv("CITO_API_KEY", "").strip()
    if not api_key:
        return DemoClient()
    return CitoClient(
        api_key,
        Store(os.getenv("DB_PATH", "data/tape.db")),
        monthly_limit=int(os.getenv("MONTHLY_CALL_LIMIT", "450")),
        cache_days=float(os.getenv("CACHE_DAYS", "7")),
    )


def create_app(client=None) -> FastAPI:
    app = FastAPI(title="Tale of the Tape", docs_url=None, redoc_url=None, openapi_url=None)
    app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
    client = client or make_client()
    demo = isinstance(client, DemoClient)

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/", response_class=HTMLResponse)
    def home(
        request: Request,
        red: str = Query("", max_length=80),
        blue: str = Query("", max_length=80),
    ):
        red, blue = red.strip(), blue.strip()
        page = {
            "red_name": red,
            "blue_name": blue,
            "demo": demo,
            "demo_names": [profile["name"] for profile, _ in FIGHTERS.values()] if demo else [],
        }
        status = 200
        if red and blue:
            try:
                a = summarize(*client.fighter(red))
                b = summarize(*client.fighter(blue))
                page |= {"red": a, "blue": b, "rows": compare(a, b)}
            except FighterNotFound as error:
                page["error"] = f"No fighter found for “{error}”. Check the spelling and use their full name."
                status = 404
            except CitoError as error:
                page["error"] = str(error)
                status = 503
        elif red or blue:
            page["error"] = "Enter a fighter for both corners."
            status = 400
        return templates.TemplateResponse(request, "index.html", page, status_code=status)

    return app


app = create_app()
