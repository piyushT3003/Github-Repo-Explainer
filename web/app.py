"""
Vercel entrypoint: a FastAPI function for the API, with the static site in
public/ served by Vercel's CDN.

Local run (from the web/ folder):
    pip install -r requirements.txt
    set GEMINI_API_KEY=...        (PowerShell: $env:GEMINI_API_KEY="...")
    uvicorn app:app --port 8002
then open http://127.0.0.1:8002
"""
import os
from pathlib import Path

# Vercel has no git executable, and the free AI models have large context
# windows: fetch archives and read a bit more code than the local app.
os.environ.setdefault("REPO_FETCH", "archive")
os.environ.setdefault("MAX_TOTAL_CODE", "150000")

from fastapi import FastAPI, HTTPException  # noqa: E402
from pydantic import BaseModel, HttpUrl  # noqa: E402

from explainer.cloud_llm import active_provider, explain_repository, model_label  # noqa: E402
from explainer.repo_processor import analyze_repository  # noqa: E402

app = FastAPI(
    title="CodeExplainer API",
    version="4.0.0",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
)


class ExplainRequest(BaseModel):
    repo_url: HttpUrl


@app.get("/api/health")
def health():
    provider = active_provider()
    return {
        "status": "ok",
        "provider": provider["name"] if provider else None,
        "model": model_label(),
        "configured": provider is not None,
    }


@app.post("/api/explain")
def explain(request: ExplainRequest):
    try:
        data = analyze_repository(str(request.repo_url))
        data["explanation"] = explain_repository(data)
        # The UI never shows the README separately; keep the response small.
        data.pop("readme", None)
        return data
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except Exception as exc:  # pragma: no cover
        raise HTTPException(status_code=500, detail=f"Unexpected server error: {exc}")


# On Vercel, public/ is served by the CDN. Locally, serve it from here.
if not os.getenv("VERCEL"):
    from fastapi.staticfiles import StaticFiles

    app.mount(
        "/",
        StaticFiles(directory=Path(__file__).parent / "public", html=True),
        name="site",
    )
