"""
Free cloud LLM for the Vercel web version.

Any OpenAI-compatible chat completions endpoint works. Providers are picked
from the environment, in this order:

1. LLM_BASE_URL + LLM_API_KEY (+ LLM_MODEL): any compatible provider
2. GEMINI_API_KEY: Google Gemini free tier (default, no credit card)
3. GROQ_API_KEY: Groq free tier (small per-minute token limit)
4. AI_GATEWAY_API_KEY: Vercel AI Gateway
"""
import os

import requests

from .prompt import build_prompt

PROVIDERS = {
    "gemini": {
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
        "key_env": "GEMINI_API_KEY",
        "model": "gemini-3.8-flash",
        # Large context window: send plenty of code.
        "context_chars": 120_000,
        "readme_chars": 12_000,
    },
    "groq": {
        "base_url": "https://api.groq.com/openai/v1",
        "key_env": "GROQ_API_KEY",
        "model": "openai/gpt-oss-120b",
        # Free tier allows ~8k tokens per minute, so keep the prompt small.
        "context_chars": 16_000,
        "readme_chars": 3_000,
    },
    "gateway": {
        "base_url": "https://ai-gateway.vercel.sh/v1",
        "key_env": "AI_GATEWAY_API_KEY",
        "model": "anthropic/claude-haiku-5.5",
        "context_chars": 120_000,
        "readme_chars": 12_000,
    },
}

REQUEST_TIMEOUT = int(os.getenv("LLM_TIMEOUT", "90"))
MAX_OUTPUT_TOKENS = int(os.getenv("LLM_MAX_TOKENS", "1800"))


def active_provider() -> dict | None:
    """Return the configured provider, or None if no key is set."""
    if os.getenv("LLM_BASE_URL") and os.getenv("LLM_API_KEY"):
        return {
            "name": "custom",
            "base_url": os.environ["LLM_BASE_URL"].rstrip("/"),
            "api_key": os.environ["LLM_API_KEY"],
            "model": os.getenv("LLM_MODEL", "gpt-4o-mini"),
            "context_chars": int(os.getenv("LLM_CONTEXT_CHARS", "60000")),
            "readme_chars": 8_000,
        }

    for name, cfg in PROVIDERS.items():
        key = os.getenv(cfg["key_env"])
        if key:
            return {
                "name": name,
                "base_url": cfg["base_url"],
                "api_key": key,
                "model": os.getenv("LLM_MODEL", cfg["model"]),
                "context_chars": int(
                    os.getenv("LLM_CONTEXT_CHARS", cfg["context_chars"])
                ),
                "readme_chars": cfg["readme_chars"],
            }
    return None


def model_label() -> str:
    provider = active_provider()
    return provider["model"] if provider else "not configured"


def explain_repository(data: dict) -> str:
    provider = active_provider()
    if provider is None:
        raise RuntimeError(
            "No AI key is configured. Add a free GEMINI_API_KEY "
            "(from aistudio.google.com) to the Vercel project's "
            "environment variables and redeploy."
        )

    prompt = build_prompt(
        data,
        context_chars=provider["context_chars"],
        readme_chars=provider["readme_chars"],
    )

    try:
        response = requests.post(
            f"{provider['base_url']}/chat/completions",
            headers={
                "Authorization": f"Bearer {provider['api_key']}",
                "Content-Type": "application/json",
            },
            json={
                "model": provider["model"],
                "messages": [
                    {
                        "role": "system",
                        "content": "You explain software repositories "
                        "accurately and simply. Do not invent features.",
                    },
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.2,
                "max_tokens": MAX_OUTPUT_TOKENS,
            },
            timeout=REQUEST_TIMEOUT,
        )
    except requests.RequestException as exc:
        raise RuntimeError(f"Could not reach the AI provider: {exc}") from exc

    if response.status_code == 429:
        raise RuntimeError(
            "The free AI quota is used up for now (rate limit). "
            "Please try again in a minute."
        )
    if response.status_code in {401, 403}:
        raise RuntimeError(
            "The AI provider rejected the API key. Check the key in the "
            "Vercel project's environment variables."
        )
    if response.status_code != 200:
        raise RuntimeError(
            f"The AI provider returned HTTP {response.status_code}: "
            f"{response.text[:300]}"
        )

    try:
        text = response.json()["choices"][0]["message"]["content"] or ""
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise RuntimeError("The AI provider returned an unexpected response.") from exc

    text = text.strip()
    if not text:
        raise RuntimeError("The AI provider returned an empty explanation.")
    return text
