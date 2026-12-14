# Local GitHub Repository Code Explainer

## Objective

Build a local GenAI application that accepts a public GitHub repository URL and generates a simple-language explanation of the codebase.

## Required Flow

GitHub Repository
→ Repository Processing
→ Code Extraction
→ Local LLM
→ FastAPI Backend
→ Streamlit Frontend
→ Explanation

## Technology Stack

### Local GenAI
- Python
- Hugging Face Transformers
- One small open-source LLM
- Ollama local inference (default)
- Default local model: Qwen 2.5 3B

A Hugging Face Transformers local-inference adapter is also included and can
be enabled with:

```powershell
$env:LLM_PROVIDER="huggingface"
```

The optional Hugging Face adapter uses:

```text
HuggingFaceTB/SmolLM2-135M-Instruct
```

and requires a local PyTorch installation.

### Backend
- FastAPI
- Pydantic
- Uvicorn

### Repository Processing
- GitPython
- Python
- Basic file handling

### Frontend
- Streamlit

## Repository Acquisition

GitPython is the primary repository-cloning implementation.

```python
git.Repo.clone_from(...)
```

If the machine does not have a usable system Git executable, the application
automatically falls back to the public GitHub repository archive endpoint so
the demo remains usable.

This means the required GitPython implementation is present while the final
application remains practical on machines where Git is not installed.

## UI

A single focused page with a premium 3D look:

- **3D hero** built with Three.js: a glowing glass core, a rotating
  "dependency graph" of linked nodes, orbit rings with travelling light
  packets, a deep star field, bloom post-processing and mouse parallax
  (`frontend/assets/hero.html`). It pauses when off-screen and falls back to
  a CSS orb if WebGL or the CDN is unavailable.
- **Glass search card** overlapping the hero, with an animated gradient
  border and one-click example repositories.
- **3D tilt cards with glare** that follow the cursor, scroll-reveal
  animations, count-up statistics and a cursor spotlight
  (`frontend/assets/enhance.js`).
- **Animated loader**: a rotating 3D cube with stage indicators.
- **Results**: repository header, stat tiles, a language composition bar,
  and tabs for the AI explanation (one card per section), a file tree with a
  syntax-highlighted code viewer, the folder structure, and Markdown/JSON
  export.
- Friendly error cards (invalid URL, rate limit, Ollama offline, too large).
- Respects `prefers-reduced-motion` and works on mobile.

Styling lives in `frontend/assets/style.css`; the base theme is in
`.streamlit/config.toml`.

## Ports

- FastAPI: `http://127.0.0.1:8001`
- Streamlit: normally `http://localhost:8501`
- Ollama: `http://127.0.0.1:11434`

Port 8000 is intentionally unused.

## Setup

```powershell
.\setup.bat
```

Make sure the local model exists:

```powershell
ollama pull qwen2.5:3b
```

## Run

Terminal 1:

```powershell
.\run_backend.bat
```

Terminal 2:

```powershell
.\run_frontend.bat
```

Open:

```text
http://localhost:8501
```

## Test

Example public repository:

```text
https://github.com/octocat/Hello-World
```

A normal source-code repository is recommended for demonstrating code
explanation.

## API

FastAPI documentation:

```text
http://127.0.0.1:8001/docs
```

Health:

```text
http://127.0.0.1:8001/health
```

## Configuration

All optional, set as environment variables before starting the backend:

| Variable | Default | Purpose |
| --- | --- | --- |
| `GITHUB_TOKEN` | none | Raises the GitHub API limit from 60 to 5,000 requests/hour |
| `OLLAMA_MODEL` | `qwen2.5:3b` | Local Ollama model |
| `OLLAMA_NUM_CTX` | `8192` | Ollama context window, so long prompts aren't cut |
| `LLM_PROVIDER` | `ollama` | `huggingface` for in-process Transformers |
| `HF_MODEL` | `HuggingFaceTB/SmolLM2-135M-Instruct` | Transformers model |
| `HF_MAX_INPUT_TOKENS` | `2048` | Prompt budget; repository content is trimmed to fit |
| `HF_MAX_NEW_TOKENS` | `700` | Length of the generated explanation |
| `MAX_REPO_SIZE_KB` | `200000` | Larger repositories are rejected before download |

## API Keys

No cloud LLM API key is required.

The LLM explanation is generated locally using Ollama by default.

## Important Notes

- Public GitHub repositories are supported.
- Binary files, dependency folders, caches and build folders are skipped.
- Large repositories are limited before local LLM inference.
- The explanation is generated dynamically and is not hard-coded.

## Web version on Vercel (free)

`web/` is a version of the app that runs on Vercel's free Hobby plan:

- `web/public/`: the same 3D interface as static HTML/CSS/JS (served by Vercel's CDN)
- `web/app.py`: a FastAPI function with `/api/explain` and `/api/health`
- `web/explainer/`: repository processing and the prompt, shared with the local backend
- AI: Google Gemini's free tier through its OpenAI-compatible API (no credit card)

Vercel can't run Streamlit or a local model, so the web version uses a free
cloud model instead. The local Ollama app is unchanged.

### Deploy

1. Get a free API key at <https://aistudio.google.com/apikey> (Google account, no card).
2. Import this repository in Vercel and set **Root Directory** to `web`.
3. Add the environment variable `GEMINI_API_KEY` with your key and deploy.

Optional variables: `LLM_MODEL` (default `gemini-3.8-flash`), `GITHUB_TOKEN`
(raises GitHub's API limit; without it, details like stars may be missing
when the shared limit is hit, but the analysis still works), and `GROQ_API_KEY`
or `LLM_BASE_URL` + `LLM_API_KEY` for another OpenAI-compatible provider.

### Run the web version locally

```powershell
cd web
pip install -r requirements.txt
$env:GEMINI_API_KEY="your-key"
uvicorn app:app --port 8002
```

Open <http://127.0.0.1:8002>.

## Streamlit Community Cloud

For deployment on Streamlit Community Cloud, use `streamlit_app.py` as the
entrypoint. Cloud mode starts the FastAPI service inside the same Streamlit
process and switches local inference to Hugging Face Transformers with
`HuggingFaceTB/SmolLM2-135M-Instruct`, because a cloud worker cannot reach Ollama on a
personal computer.

See `DEPLOY_STREAMLIT.md` for the deployment steps.

## Deploying on Streamlit Community Cloud

Use `streamlit_app.py` as the Community Cloud entrypoint. The entrypoint starts the FastAPI backend on loopback within the same cloud worker and selects the Hugging Face Transformers provider with `HuggingFaceTB/SmolLM2-135M-Instruct` for cloud-local inference. The regular local run still uses Ollama + Qwen 2.5 3B.

Required deployment files:

- `streamlit_app.py`
- `requirements.txt`
- `packages.txt`
- `.streamlit/config.toml`
- `backend/`
- `frontend/`

No secrets are required for the default cloud mode.
