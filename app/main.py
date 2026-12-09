import base64
import binascii
import hmac
from pathlib import Path
from typing import Dict, List

from fastapi import FastAPI, File, UploadFile
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app import datasets
from app.agent import answer_question
from app.settings import APP_ENV, APP_PASSWORD, OPENAI_API_KEY, ROOT_DIR


STATIC_DIR = ROOT_DIR / "app" / "static"
app = FastAPI(
    title="Data Analyst AI Agent",
    description="A local-first data analyst that profiles uploaded datasets and answers questions with read-only SQL.",
    version="1.0.0",
)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.on_event("startup")
def validate_deployment_settings() -> None:
    if APP_ENV == "production" and len(APP_PASSWORD) < 16:
        raise RuntimeError("Set APP_PASSWORD to a random value with at least 16 characters before production startup.")


@app.middleware("http")
async def require_app_password(request, call_next):
    # Keep a minimal health endpoint open for the host's health check. Every
    # page, static asset, and dataset/API route requires HTTP Basic auth.
    if request.url.path == "/api/health" or not APP_PASSWORD:
        return await call_next(request)

    header = request.headers.get("authorization", "")
    username = password = ""
    if header.lower().startswith("basic "):
        try:
            decoded = base64.b64decode(header.split(None, 1)[1], validate=True).decode("utf-8")
            username, separator, password = decoded.partition(":")
            if not separator:
                password = ""
        except (binascii.Error, UnicodeDecodeError, IndexError):
            pass

    valid_user = hmac.compare_digest(username, "analyst")
    valid_password = hmac.compare_digest(password, APP_PASSWORD)
    if not (valid_user and valid_password):
        return PlainTextResponse(
            "Sign in required.",
            status_code=401,
            headers={"WWW-Authenticate": 'Basic realm="Data Analyst AI Agent", charset="UTF-8"'},
        )
    return await call_next(request)


class ChatRequest(BaseModel):
    dataset_id: str = Field(min_length=32, max_length=32)
    message: str = Field(min_length=1, max_length=4000)
    history: List[Dict[str, str]] = Field(default_factory=list)


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(str(STATIC_DIR / "index.html"))


@app.get("/api/health")
def health() -> Dict[str, object]:
    return {"status": "ok", "ai_enabled": bool(OPENAI_API_KEY), "app": "Data Analyst AI Agent"}


@app.get("/api/datasets")
def get_datasets() -> List[Dict[str, object]]:
    return datasets.list_datasets()


@app.post("/api/datasets")
def upload_dataset(file: UploadFile = File(...)) -> Dict[str, object]:
    return datasets.create_from_upload(file)


@app.post("/api/demo-dataset")
def demo_dataset() -> Dict[str, object]:
    return datasets.create_demo_dataset()


@app.get("/api/datasets/{dataset_id}")
def get_dataset(dataset_id: str) -> Dict[str, object]:
    return datasets.get_dataset(dataset_id)


@app.delete("/api/datasets/{dataset_id}")
def delete_dataset(dataset_id: str) -> Dict[str, str]:
    datasets.delete_dataset(dataset_id)
    return {"status": "deleted", "dataset_id": dataset_id}


@app.post("/api/chat")
def chat(payload: ChatRequest) -> Dict[str, object]:
    return answer_question(payload.dataset_id, payload.message, payload.history)
