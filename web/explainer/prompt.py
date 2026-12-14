"""Prompt shared by the local backend and the Vercel web version."""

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

# Default character budgets for repository content.
DEFAULT_CONTEXT_CHARS = 18000
DEFAULT_README_CHARS = 6000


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
