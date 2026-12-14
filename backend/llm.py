import os
from functools import lru_cache

import requests

OLLAMA_URL = os.getenv(
    "OLLAMA_URL",
    "http://127.0.0.1:11434/api/generate",
)
OLLAMA_TAGS_URL = os.getenv(
    "OLLAMA_TAGS_URL",
    "http://127.0.0.1:11434/api/tags",
)

LLM_PROVIDER = os.getenv(
    "LLM_PROVIDER",
    "huggingface" if os.getenv("STREAMLIT_CLOUD") else "ollama",
).lower()

OLLAMA_MODEL = os.getenv(
    "OLLAMA_MODEL",
    "qwen2.5:3b",
)
OLLAMA_NUM_CTX = int(os.getenv("OLLAMA_NUM_CTX", "8192"))

# Small CPU-friendly model for Streamlit Community Cloud.
# 135M parameters keeps inference far below the memory footprint of the
# 0.5B Qwen cloud configuration that was causing the app to disappear.
HF_MODEL = os.getenv(
    "HF_MODEL",
    "HuggingFaceTB/SmolLM2-135M-Instruct",
)


def ollama_is_available() -> bool:
    try:
        response = requests.get(
            OLLAMA_TAGS_URL,
            timeout=5,
        )
        if response.status_code != 200:
            return False

        models = response.json().get("models", [])
        target = OLLAMA_MODEL.split(":")[0]

        return any(
            item.get("name", "").split(":")[0] == target
            for item in models
        )
    except requests.RequestException:
        return False


def local_model_name() -> str:
    if LLM_PROVIDER == "huggingface":
        return HF_MODEL
    return OLLAMA_MODEL


INSTRUCTIONS = """
You are a senior software engineer explaining a GitHub repository to a beginner.
Use ONLY the repository content provided below. Do not invent functionality.

Answer with exactly these Markdown sections, in this order:

## PROJECT OVERVIEW
What the repository does, in 3-5 simple sentences.

## MAIN FEATURES
3-7 bullet points.

## MAIN TECHNOLOGIES
Important languages, frameworks, libraries, databases and tools.

## HOW IT WORKS
The flow from input/request to output.

## IMPORTANT FILES
Important files and their purpose, as a bullet list.

## SIMPLE ARCHITECTURE
How the major components interact.

Keep it beginner-friendly and concise.
""".strip()

# Character budgets for repository content. Ollama models have a large
# context; the small cloud model gets a token-checked budget instead.
DEFAULT_CONTEXT_CHARS = 18000
DEFAULT_README_CHARS = 6000

HF_MAX_INPUT_TOKENS = int(os.getenv("HF_MAX_INPUT_TOKENS", "2048"))
HF_MAX_NEW_TOKENS = int(os.getenv("HF_MAX_NEW_TOKENS", "700"))


def build_prompt(
    data: dict,
    context_chars: int = DEFAULT_CONTEXT_CHARS,
    readme_chars: int = DEFAULT_README_CHARS,
) -> str:
    """
    Instructions come first and are repeated briefly at the end, so that
    trimming repository content can never remove what the model must do.
    """
    source_sections = []

    for item in data["files"]:
        source_sections.append(
            f"\n--- FILE: {item['path']} ---\n"
            f"{item['content']}\n"
            f"--- END FILE ---"
        )

    repository_context = "".join(source_sections)[:context_chars]
    readme = (data.get("readme") or "")[:readme_chars]

    return f"""{INSTRUCTIONS}

Repository: {data["full_name"]}
Description: {data["description"]}
Primary language: {data["language"]}

README:
{readme}

REPOSITORY FILES:
{repository_context}

Now write the explanation using the six sections listed at the top.""".strip()


@lru_cache(maxsize=1)
def _hf_components():
    """
    Lazy-load the local Hugging Face model ONLY when an explanation is requested.
    This prevents model loading during Streamlit health checks/startup.
    """
    try:
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer
    except ImportError as exc:
        raise RuntimeError(
            "Hugging Face local inference requires torch and transformers."
        ) from exc

    # Restrict CPU parallelism to reduce memory/CPU spikes on Community Cloud.
    try:
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
    except RuntimeError:
        pass

    tokenizer = AutoTokenizer.from_pretrained(HF_MODEL)

    model = AutoModelForCausalLM.from_pretrained(
        HF_MODEL,
        dtype=torch.float32,
        low_cpu_mem_usage=False,
    )

    model.eval()
    return tokenizer, model, torch


def _render_chat(tokenizer, prompt: str) -> str:
    messages = [
        {
            "role": "system",
            "content": (
                "You explain software repositories accurately and simply. "
                "Do not invent features."
            ),
        },
        {
            "role": "user",
            "content": prompt,
        },
    ]

    if getattr(tokenizer, "chat_template", None):
        return tokenizer.apply_chat_template(
            messages,
            tokenize=False,
            add_generation_prompt=True,
        )

    return (
        "System: Explain software repositories accurately and simply.\n\n"
        f"User:\n{prompt}\n\nAssistant:"
    )


def _fit_prompt_to_tokens(tokenizer, data: dict) -> str:
    """
    Shrink the repository content until the whole chat prompt, including
    the generation marker at the end, fits the model's input budget.
    Truncating the tokenized prompt would cut off the instructions.
    """
    context_chars = DEFAULT_CONTEXT_CHARS
    readme_chars = DEFAULT_README_CHARS

    while True:
        rendered = _render_chat(
            tokenizer,
            build_prompt(data, context_chars, readme_chars),
        )
        token_count = len(tokenizer(rendered)["input_ids"])

        if token_count <= HF_MAX_INPUT_TOKENS or context_chars <= 0:
            return rendered

        overflow = token_count / HF_MAX_INPUT_TOKENS
        context_chars = int(context_chars / overflow * 0.9) - 200
        readme_chars = min(readme_chars, max(context_chars // 3, 0))
        context_chars = max(context_chars, 0)


def _explain_with_hugging_face(data: dict) -> str:
    tokenizer, model, torch = _hf_components()

    rendered = _fit_prompt_to_tokens(tokenizer, data)

    inputs = tokenizer(
        rendered,
        return_tensors="pt",
    )

    with torch.no_grad():
        output_ids = model.generate(
            **inputs,
            max_new_tokens=HF_MAX_NEW_TOKENS,
            repetition_penalty=1.1,
            do_sample=False,
            use_cache=True,
        )

    new_tokens = output_ids[0][inputs["input_ids"].shape[1]:]
    text = tokenizer.decode(
        new_tokens,
        skip_special_tokens=True,
    ).strip()

    if not text:
        raise RuntimeError(
            "Hugging Face local inference returned no generated text."
        )

    return text


def _explain_with_ollama(prompt: str) -> str:
    payload = {
        "model": OLLAMA_MODEL,
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": 0.2,
            # Ollama's default context window is small; without this the
            # start of a long prompt (the instructions) is silently dropped.
            "num_ctx": OLLAMA_NUM_CTX,
        },
    }

    try:
        response = requests.post(
            OLLAMA_URL,
            json=payload,
            timeout=300,
        )
    except requests.RequestException as exc:
        raise RuntimeError(
            f"Cannot connect to Ollama. Make sure '{OLLAMA_MODEL}' is installed."
        ) from exc

    if response.status_code != 200:
        raise RuntimeError(
            f"Ollama returned HTTP {response.status_code}: "
            f"{response.text[:500]}"
        )

    try:
        result = response.json()
    except ValueError as exc:
        raise RuntimeError("Ollama returned an invalid response.") from exc

    explanation = result.get("response", "").strip()

    if not explanation:
        raise RuntimeError("Ollama returned an empty explanation.")

    return explanation


def explain_repository(data: dict) -> str:
    if LLM_PROVIDER == "huggingface":
        return _explain_with_hugging_face(data)

    return _explain_with_ollama(build_prompt(data))
