"""
Repository processing lives in web/explainer/repo_processor.py so the local
FastAPI backend and the Vercel web version share one implementation.
"""
from web.explainer.repo_processor import (  # noqa: F401
    MAX_FILE_SIZE,
    MAX_TOTAL_CODE,
    RateLimited,
    _read_files,
    acquire_repository,
    analyze_repository,
    github_metadata,
    parse_github_url,
)
