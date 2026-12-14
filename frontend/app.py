import html
import json
import os
import re
from datetime import datetime
from pathlib import Path

import requests
import streamlit as st

BACKEND_URL = "http://127.0.0.1:8001"

# This file runs directly (`streamlit run frontend/app.py`) and through
# streamlit_app.py via exec(), where __file__ is the repository root file.
_here = Path(__file__).resolve().parent
ROOT = _here.parent if _here.name == "frontend" else _here
ASSETS = ROOT / "frontend" / "assets"
# 3D hero, effects script and favicon are shared with the Vercel web version.
SHARED = ROOT / "web" / "public" / "assets"

EXAMPLES = [
    "https://github.com/psf/requests",
    "https://github.com/pallets/flask",
    "https://github.com/expressjs/express",
]

st.set_page_config(
    page_title="CodeExplainer · Understand any GitHub repo",
    page_icon=str(SHARED / "favicon.png"),
    layout="wide",
    initial_sidebar_state="collapsed",
)

for key, default in {
    "repo_url": "",
    "analysis": None,
    "error": None,
    "run_requested": False,
    "scroll_to_results": False,
}.items():
    st.session_state.setdefault(key, default)


# --------------------------------------------------------------------------
# Assets
# --------------------------------------------------------------------------

@st.cache_data(show_spinner=False)
def read_asset(name: str) -> str:
    path = ASSETS / name
    if not path.exists():
        path = SHARED / name
    return path.read_text(encoding="utf-8")


st.markdown(
    f"<style>{read_asset('style.css')}</style>",
    unsafe_allow_html=True,
)

# Our own script (not user input): adds tilt, glare, scroll reveal and
# count-up effects to the page.
st.html(
    f"<script>{read_asset('enhance.js')}</script>",
    unsafe_allow_javascript=True,
)


# --------------------------------------------------------------------------
# Icons (inline SVG, Lucide-style strokes)
# --------------------------------------------------------------------------

def icon(name: str) -> str:
    paths = {
        "download": '<path d="M12 3v12"/><path d="m7 10 5 5 5-5"/><path d="M5 21h14"/>',
        "scan": '<path d="M3 7V5a2 2 0 0 1 2-2h2"/><path d="M17 3h2a2 2 0 0 1 2 2v2"/><path d="M21 17v2a2 2 0 0 1-2 2h-2"/><path d="M7 21H5a2 2 0 0 1-2-2v-2"/><path d="M7 12h10"/>',
        "spark": '<path d="M12 3l1.9 5.8L20 10l-6.1 1.2L12 17l-1.9-5.8L4 10l6.1-1.2z"/><path d="M19 17l.8 2.2L22 20l-2.2.8L19 23l-.8-2.2L16 20l2.2-.8z"/>',
        "star": '<path d="m12 2 3.1 6.3 6.9 1-5 4.9 1.2 6.8L12 17.8 5.8 21l1.2-6.8-5-4.9 6.9-1z"/>',
        "fork": '<circle cx="6" cy="5" r="2"/><circle cx="18" cy="5" r="2"/><circle cx="12" cy="19" r="2"/><path d="M6 7v2a3 3 0 0 0 3 3h6a3 3 0 0 0 3-3V7"/><path d="M12 12v5"/>',
        "file": '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/>',
        "code": '<path d="m16 18 6-6-6-6"/><path d="m8 6-6 6 6 6"/>',
        "eye": '<path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
        "list": '<path d="M9 6h12"/><path d="M9 12h12"/><path d="M9 18h12"/><path d="m3 6 1 1 2-2"/><path d="m3 12 1 1 2-2"/><path d="m3 18 1 1 2-2"/>',
        "layers": '<path d="m12 2 10 5-10 5L2 7z"/><path d="m2 17 10 5 10-5"/><path d="m2 12 10 5 10-5"/>',
        "flow": '<circle cx="5" cy="6" r="2.5"/><circle cx="19" cy="18" r="2.5"/><path d="M7.5 6H14a3 3 0 0 1 3 3v6.5"/><path d="m14 13 3 3 3-3"/>',
        "folder": '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
        "network": '<rect x="9" y="2" width="6" height="5" rx="1"/><rect x="2" y="17" width="6" height="5" rx="1"/><rect x="16" y="17" width="6" height="5" rx="1"/><path d="M12 7v5"/><path d="M5 17v-2a3 3 0 0 1 3-3h8a3 3 0 0 1 3 3v2"/>',
        "alert": '<path d="M12 3 2 21h20z"/><path d="M12 10v4"/><path d="M12 17.5v.5"/>',
        "logo": '<path d="m8 7-5 5 5 5"/><path d="m16 7 5 5-5 5"/><path d="m13.5 4-3 16"/>',
    }
    return (
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        f'{paths[name]}</svg>'
    )


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------

LANGUAGES = {
    ".py": ("Python", "#3572A5", "python"),
    ".js": ("JavaScript", "#f1e05a", "javascript"),
    ".jsx": ("JavaScript", "#f1e05a", "jsx"),
    ".ts": ("TypeScript", "#3178c6", "typescript"),
    ".tsx": ("TypeScript", "#3178c6", "tsx"),
    ".java": ("Java", "#b07219", "java"),
    ".c": ("C", "#555555", "c"),
    ".h": ("C", "#555555", "c"),
    ".cpp": ("C++", "#f34b7d", "cpp"),
    ".hpp": ("C++", "#f34b7d", "cpp"),
    ".cs": ("C#", "#178600", "csharp"),
    ".go": ("Go", "#00ADD8", "go"),
    ".rs": ("Rust", "#dea584", "rust"),
    ".php": ("PHP", "#4F5D95", "php"),
    ".rb": ("Ruby", "#701516", "ruby"),
    ".swift": ("Swift", "#F05138", "swift"),
    ".kt": ("Kotlin", "#A97BFF", "kotlin"),
    ".kts": ("Kotlin", "#A97BFF", "kotlin"),
    ".sql": ("SQL", "#e38c00", "sql"),
    ".html": ("HTML", "#e34c26", "html"),
    ".css": ("CSS", "#663399", "css"),
    ".scss": ("SCSS", "#c6538c", "scss"),
    ".vue": ("Vue", "#41b883", "html"),
    ".dart": ("Dart", "#00B4AB", "dart"),
    ".r": ("R", "#198CE7", "r"),
    ".sh": ("Shell", "#89e051", "bash"),
    ".md": ("Markdown", "#9aa0b4", "markdown"),
    ".json": ("JSON", "#cbcb41", "json"),
    ".yml": ("YAML", "#cb171e", "yaml"),
    ".yaml": ("YAML", "#cb171e", "yaml"),
    ".toml": ("TOML", "#9c4221", "toml"),
    ".xml": ("XML", "#0060ac", "xml"),
}


def lang_of(extension: str):
    return LANGUAGES.get(extension.lower(), ("Other", "#6b7088", "text"))


def esc(value) -> str:
    return html.escape(str(value if value is not None else ""))


def format_date(value):
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return dt.strftime("%d %b %Y")
    except ValueError:
        return str(value)


@st.cache_data(ttl=10, show_spinner=False)
def backend_health():
    try:
        response = requests.get(f"{BACKEND_URL}/health", timeout=1.5)
        if response.ok:
            return response.json()
    except requests.RequestException:
        pass
    return None


# --------------------------------------------------------------------------
# Top bar
# --------------------------------------------------------------------------

def render_nav():
    health = backend_health()
    cloud = bool(os.getenv("STREAMLIT_CLOUD"))

    if health:
        dot, label = "on", "Online"
        model = health.get("model", "")
    elif cloud:
        dot, label = "idle", "Starts on first run"
        model = os.getenv("HF_MODEL", "SmolLM2-135M").split("/")[-1]
    else:
        dot, label = "off", "Backend offline"
        model = "qwen2.5:3b"

    st.markdown(
        f"""
        <div class="cx-nav">
          <div class="cx-brand">
            <div class="cx-logo">{icon("logo")}</div>
            <div>Code<span class="light">Explainer</span></div>
          </div>
          <div class="cx-pill">
            <span class="cx-dot {dot}"></span>
            <b>{esc(label)}</b>
            <span>· {esc(model)}</span>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


# --------------------------------------------------------------------------
# Hero + search
# --------------------------------------------------------------------------

def request_run():
    st.session_state.run_requested = True


def use_example(url: str):
    st.session_state.repo_url = url
    st.session_state.run_requested = True


def render_hero():
    # Static asset from this repository, never user-supplied HTML.
    st.iframe(read_asset("hero.html"), height=560)

    with st.container(key="cx_search"):
        st.markdown(
            '<div class="cx-search-label">Public GitHub repository</div>',
            unsafe_allow_html=True,
        )
        field, action = st.columns([5, 1.35], gap="small",
                                   vertical_alignment="center")
        with field:
            st.text_input(
                "Repository URL",
                key="repo_url",
                placeholder="https://github.com/owner/repository",
                label_visibility="collapsed",
                on_change=request_run,
            )
        with action:
            st.button(
                "Explain repository  →",
                type="primary",
                width="stretch",
                on_click=request_run,
            )

        with st.container(key="cx_examples", horizontal=True,
                          vertical_alignment="center", gap="small"):
            st.markdown('<div class="cx-try">Try</div>',
                        unsafe_allow_html=True)
            for url in EXAMPLES:
                st.button(
                    url.removeprefix("https://github.com/"),
                    key=f"ex_{url}",
                    on_click=use_example,
                    args=(url,),
                )


def render_how_it_works():
    steps = [
        ("download", "Fetch the repository",
         "Clones the public repo with GitPython, or downloads the archive "
         "when Git isn't available."),
        ("scan", "Read what matters",
         "Prioritises the README, entry points and configs, and skips "
         "binaries, builds and dependency folders."),
        ("spark", "Explain it simply",
         "A local AI model writes an overview, features, architecture and "
         "key files, grounded only in the code."),
    ]
    cards = "".join(
        f'<div class="cx-card cx-step cx-tilt cx-reveal" data-delay="{i * 120}">'
        f'<div class="num">0{i + 1}</div>'
        f'<div class="ico">{icon(ic)}</div>'
        f'<h4>{esc(title)}</h4><p>{esc(body)}</p></div>'
        for i, (ic, title, body) in enumerate(steps)
    )
    st.markdown(
        '<div class="cx-h2 cx-reveal">How it <span class="grad">works</span></div>'
        '<div class="cx-lead cx-reveal">Three steps, all on your machine. '
        'No API keys and no code leaves your computer.</div>'
        f'<div class="cx-steps">{cards}</div>',
        unsafe_allow_html=True,
    )


# --------------------------------------------------------------------------
# Analysis
# --------------------------------------------------------------------------

LOADER_HTML = """
<div class="smooth-loader">
  <div class="cx-cube-wrap">
    <div class="cx-orbit"></div>
    <div class="cx-cube"><i></i><i></i><i></i><i></i><i></i><i></i></div>
  </div>
  <div class="cx-loader-title">Analyzing repository</div>
  <div class="cx-loader-sub"><code>{repo}</code> · this usually takes 20–90 seconds</div>
  <div class="cx-progress"><span></span></div>
  <div class="cx-stages">
    <span class="cx-stage">Fetching repository</span>
    <span class="cx-stage">Reading source files</span>
    <span class="cx-stage">Generating explanation</span>
  </div>
</div>
"""


def error_from_response(response) -> dict:
    try:
        detail = response.json().get("detail", response.text)
    except ValueError:
        detail = response.text

    if isinstance(detail, list):
        # Pydantic validation errors
        return {
            "title": "That doesn't look like a valid URL",
            "message": "Enter a full repository link.",
            "hint": "Example: https://github.com/owner/repository",
        }

    detail = str(detail)
    lowered = detail.lower()

    if response.status_code == 400:
        title, hint = "We couldn't analyze that repository", \
            "Check the link points to a public GitHub repository."
    elif "rate limit" in lowered:
        title, hint = "GitHub rate limit reached", \
            "Wait a few minutes, or set GITHUB_TOKEN for the backend."
    elif "ollama" in lowered:
        title, hint = "The local AI model isn't running", \
            "Start Ollama and run: ollama pull qwen2.5:3b"
    elif "not found" in lowered:
        title, hint = "Repository not found", \
            "Make sure the repository exists and is public."
    else:
        title, hint = "Something went wrong", \
            "Try again, or try a smaller repository."

    return {"title": title, "message": detail, "hint": hint}


def run_analysis(slot):
    st.session_state.error = None
    url = st.session_state.repo_url.strip()

    if not url:
        st.session_state.error = {
            "title": "Paste a repository link first",
            "message": "Enter the URL of a public GitHub repository.",
            "hint": "Or pick one of the examples under the search box.",
        }
        return

    # Cloud mode: start the in-process FastAPI service only when needed.
    cloud_starter = globals().get("start_backend")
    if cloud_starter is not None and os.getenv("STREAMLIT_CLOUD"):
        try:
            cloud_starter()
        except Exception as exc:
            st.session_state.error = {
                "title": "Could not start the analysis service",
                "message": str(exc),
                "hint": "Reboot the app and try again.",
            }
            return

    repo_label = url.removeprefix("https://").removeprefix("github.com/")
    slot.markdown(LOADER_HTML.replace("{repo}", esc(repo_label)),
                  unsafe_allow_html=True)

    try:
        response = requests.post(
            f"{BACKEND_URL}/explain",
            json={"repo_url": url},
            timeout=600,
        )
    except requests.RequestException as exc:
        slot.empty()
        st.session_state.error = {
            "title": "Can't reach the backend",
            "message": f"The FastAPI service on port 8001 didn't respond ({exc.__class__.__name__}).",
            "hint": "Start it with run_backend.bat, then try again.",
        }
        return

    slot.empty()

    if not response.ok:
        st.session_state.error = error_from_response(response)
        return

    st.session_state.analysis = response.json()
    st.session_state.scroll_to_results = True
    backend_health.clear()


def render_error(err: dict):
    st.markdown(
        f"""
        <div class="cx-card cx-error">
          <div class="ico">{icon("alert")}</div>
          <div>
            <h4>{esc(err["title"])}</h4>
            <p>{esc(err["message"])}</p>
            <div class="hint">{esc(err.get("hint", ""))}</div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


# --------------------------------------------------------------------------
# Results
# --------------------------------------------------------------------------

SECTION_STYLE = {
    "PROJECT OVERVIEW": ("eye", "Overview", "#ff3d5a", "#ff8a3d"),
    "MAIN FEATURES": ("list", "Features", "#ff8a3d", "#ffc857"),
    "MAIN TECHNOLOGIES": ("layers", "Stack", "#7c5cff", "#3de0ff"),
    "HOW IT WORKS": ("flow", "Flow", "#3de0ff", "#2ee59d"),
    "IMPORTANT FILES": ("folder", "Files", "#ff3d5a", "#7c5cff"),
    "SIMPLE ARCHITECTURE": ("network", "Architecture", "#2ee59d", "#7c5cff"),
}


def parse_sections(text: str):
    """Split the model's Markdown into (title, body) pairs by heading."""
    sections = []
    current_title, buffer = None, []

    for line in (text or "").splitlines():
        match = re.match(r"^\s*#{1,4}\s+(.+?)\s*#*\s*$", line)
        if match:
            if current_title is not None or "".join(buffer).strip():
                sections.append((current_title, "\n".join(buffer).strip()))
            current_title = match.group(1).strip().strip("*").strip()
            buffer = []
        else:
            buffer.append(line)

    if current_title is not None or "".join(buffer).strip():
        sections.append((current_title, "\n".join(buffer).strip()))

    return [
        (title or "Explanation", body)
        for title, body in sections
        if body or title
    ]


def render_section(index: int, title: str, body: str):
    key_title = re.sub(r"[^A-Z ]", "", title.upper()).strip()
    ico, kicker, c1, c2 = SECTION_STYLE.get(
        key_title, ("spark", "Insight", "#ff3d5a", "#7c5cff")
    )
    with st.container(key=f"cx_sec_{index}"):
        st.markdown(
            f'<div class="cx-sec-head">'
            f'<div class="cx-sec-ico" style="--c1:{c1};--c2:{c2}">{icon(ico)}</div>'
            f'<div><div class="cx-sec-kicker">{esc(kicker)}</div>'
            f'<div class="cx-sec-title">{esc(title.title())}</div></div></div>',
            unsafe_allow_html=True,
        )
        st.markdown(body or "_No details were generated for this section._")


def render_repo_header(data: dict):
    avatar = data.get("avatar_url") or f"https://github.com/{data['owner']}.png"
    tags = []
    if data.get("language") and data["language"] != "N/A":
        tags.append(f'<span class="cx-tag">{esc(data["language"])}</span>')
    for topic in (data.get("topics") or [])[:5]:
        tags.append(f'<span class="cx-tag n">#{esc(topic)}</span>')
    if data.get("license"):
        tags.append(f'<span class="cx-tag n">{esc(data["license"])}</span>')
    updated = format_date(data.get("updated_at"))
    if updated:
        tags.append(f'<span class="cx-tag n">Updated {esc(updated)}</span>')

    st.markdown(
        f"""
        <div id="cx-results"></div>
        <div class="cx-card cx-repo cx-tilt">
          <img class="cx-avatar" src="{esc(avatar)}" alt="">
          <div class="meta">
            <div class="owner">{esc(data["owner"])} /</div>
            <h2>{esc(data["repository"])}</h2>
            <div class="desc">{esc(data["description"])}</div>
            <div class="cx-tags">{"".join(tags)}</div>
          </div>
          <a class="cx-gh" href="{esc(data["html_url"])}" target="_blank" rel="noopener">View on GitHub ↗</a>
        </div>
        """,
        unsafe_allow_html=True,
    )

    stats = [
        ("Stars", data.get("stars", 0), "star"),
        ("Forks", data.get("forks", 0), "fork"),
        ("Files analyzed", data.get("files_analyzed", 0), "file"),
        ("Lines of code", data.get("lines_of_code", 0), "code"),
    ]
    tiles = "".join(
        f'<div class="cx-card cx-stat cx-tilt cx-reveal" data-delay="{i * 90}">'
        f'<div class="ico">{icon(ic)}</div>'
        f'<div class="lbl">{esc(label)}</div>'
        f'<div class="val cx-count" data-to="{int(value or 0)}">{int(value or 0):,}</div>'
        f'<div class="bar"></div></div>'
        for i, (label, value, ic) in enumerate(stats)
    )
    st.markdown(f'<div class="cx-stats">{tiles}</div>',
                unsafe_allow_html=True)

    # Language breakdown by lines across analyzed files
    totals = {}
    for item in data.get("files", []):
        name, color, _ = lang_of(item.get("extension", ""))
        bucket = totals.setdefault(name, [0, color])
        bucket[0] += max(item.get("lines", 0), 1)
    grand = sum(v[0] for v in totals.values()) or 1
    ranked = sorted(totals.items(), key=lambda kv: kv[1][0], reverse=True)
    top, rest = ranked[:6], ranked[6:]
    if rest:
        top.append(("Other", [sum(v[0] for _, v in rest), "#6b7088"]))

    bar = "".join(
        f'<span style="width:{v[0] / grand * 100:.2f}%;background:{v[1]};'
        f'animation-delay:{i * 80}ms" title="{esc(n)}"></span>'
        for i, (n, v) in enumerate(top)
    )
    legend = "".join(
        f'<span><i style="background:{v[1]}"></i>{esc(n)}'
        f'<b>{v[0] / grand * 100:.1f}%</b></span>'
        for n, v in top
    )
    st.markdown(
        f'<div class="cx-card cx-langs cx-reveal">'
        f'<div class="cx-sec-kicker">Composition of analyzed files</div>'
        f'<div class="cx-langbar">{bar}</div>'
        f'<div class="cx-legend">{legend}</div></div>',
        unsafe_allow_html=True,
    )


def build_tree(paths):
    tree = {}
    for path in paths:
        node = tree
        for part in path.split("/"):
            node = node.setdefault(part, {})
    return tree


def render_tree_html(tree, prefix="") -> str:
    lines = []
    entries = sorted(tree.items(), key=lambda kv: (not kv[1], kv[0].lower()))
    for i, (name, child) in enumerate(entries):
        last = i == len(entries) - 1
        branch = "└── " if last else "├── "
        if child:
            lines.append(
                f'<span class="g">{esc(prefix + branch)}</span>'
                f'<span class="d">{esc(name)}/</span>'
            )
            lines.append(
                render_tree_html(child, prefix + ("    " if last else "│   "))
            )
        else:
            color = lang_of(Path(name).suffix)[1]
            lines.append(
                f'<span class="g">{esc(prefix + branch)}</span>'
                f'<i style="background:{color}"></i>{esc(name)}'
            )
    return "\n".join(line for line in lines if line)


def render_results(data: dict):
    render_repo_header(data)

    tab_explain, tab_files, tab_structure, tab_export = st.tabs([
        ":material/auto_awesome: Explanation",
        ":material/code: Files",
        ":material/account_tree: Structure",
        ":material/download: Export",
    ])

    with tab_explain:
        sections = parse_sections(data.get("explanation", ""))
        if not sections:
            st.info("The model returned an empty explanation.")
        else:
            render_section(0, *sections[0])
            rest = list(enumerate(sections[1:], start=1))
            # Long sections get the full width; short ones pair up.
            row = []
            for index, (title, body) in rest:
                wide = "HOW IT WORKS" in title.upper() or len(body) > 900
                if wide:
                    if row:
                        cols = st.columns(len(row), gap="medium")
                        for col, item in zip(cols, row):
                            with col:
                                render_section(*item)
                        row = []
                    render_section(index, title, body)
                else:
                    row.append((index, title, body))
                    if len(row) == 2:
                        cols = st.columns(2, gap="medium")
                        for col, item in zip(cols, row):
                            with col:
                                render_section(*item)
                        row = []
            if row:
                cols = st.columns(2, gap="medium")
                for col, item in zip(cols, row):
                    with col:
                        render_section(*item)

    with tab_files:
        files = data.get("files", [])
        if not files:
            st.info("No readable files were extracted.")
        else:
            left, right = st.columns([1, 2.1], gap="medium")
            names = [item["path"] for item in files]
            with left:
                st.markdown(
                    '<div class="cx-card cx-tree">'
                    + render_tree_html(build_tree(names))
                    + "</div>",
                    unsafe_allow_html=True,
                )
            with right:
                # Open the README (or first source file) by default.
                default = next(
                    (i for i, f in enumerate(files)
                     if Path(f["path"]).name.lower().startswith("readme")
                     and "/" not in f["path"]),
                    next((i for i, f in enumerate(files)
                          if f.get("is_source")), 0),
                )
                selected = st.selectbox("Open file", names, index=default)
                chosen = next(i for i in files if i["path"] == selected)
                language = lang_of(chosen.get("extension", ""))[2]
                st.code(chosen["content"], language=language,
                        line_numbers=True, height=520)

    with tab_structure:
        source = sum(1 for f in data.get("files", []) if f.get("is_source"))
        folders = {
            str(Path(f["path"]).parent)
            for f in data.get("files", [])
            if "/" in f["path"]
        }
        c1, c2 = st.columns([1.3, 1], gap="medium")
        with c1:
            st.markdown(
                '<div class="cx-card cx-tree cx-reveal" style="max-height:640px">'
                f'<span class="d">{esc(data["repository"])}/</span>\n'
                + render_tree_html(build_tree([f["path"] for f in data.get("files", [])]))
                + "</div>",
                unsafe_allow_html=True,
            )
        with c2:
            facts = [
                ("Default branch", data.get("default_branch")),
                ("Source files", source),
                ("Folders", len(folders)),
                ("Repository type", data.get("repo_type")),
                ("Fetched with", data.get("acquisition_method")),
            ]
            rows = "".join(
                f'<div style="display:flex;justify-content:space-between;'
                f'padding:12px 0;border-bottom:1px solid var(--line)">'
                f'<span style="color:var(--muted)">{esc(k)}</span>'
                f'<b style="font-weight:600">{esc(v)}</b></div>'
                for k, v in facts
            )
            st.markdown(
                f'<div class="cx-card cx-reveal" style="padding:8px 22px 10px">{rows}</div>',
                unsafe_allow_html=True,
            )

    with tab_export:
        explanation = data.get("explanation", "")
        report = (
            f"# {data['full_name']}\n\n"
            f"{data['html_url']}\n\n"
            f"{data['description']}\n\n"
            f"{explanation}\n"
        )
        meta = {k: v for k, v in data.items() if k not in {"files", "readme"}}
        meta["files"] = [f["path"] for f in data.get("files", [])]

        b1, b2, _ = st.columns([1, 1, 2], gap="small")
        b1.download_button(
            "Download Markdown",
            report,
            file_name=f"{data['repository']}_explanation.md",
            mime="text/markdown",
            width="stretch",
        )
        b2.download_button(
            "Download JSON",
            json.dumps(meta, indent=2),
            file_name=f"{data['repository']}_analysis.json",
            mime="application/json",
            width="stretch",
        )
        st.code(report, language="markdown")


def render_footer():
    st.markdown(
        """
        <div class="cx-footer">
          <span>CodeExplainer · FastAPI, Streamlit and a local LLM</span>
          <span><a href="https://github.com/piyushT3003/Github-Repo-Explainer" target="_blank" rel="noopener">Source on GitHub ↗</a></span>
        </div>
        """,
        unsafe_allow_html=True,
    )


# --------------------------------------------------------------------------
# Page
# --------------------------------------------------------------------------

render_nav()
render_hero()

loader_slot = st.empty()

if st.session_state.run_requested:
    st.session_state.run_requested = False
    run_analysis(loader_slot)

if st.session_state.error:
    render_error(st.session_state.error)

if st.session_state.analysis:
    render_results(st.session_state.analysis)
    if st.session_state.scroll_to_results:
        st.session_state.scroll_to_results = False
        st.html(
            """<script>
            setTimeout(function () {
              var el = document.getElementById("cx-results");
              if (el) el.scrollIntoView({behavior: "smooth", block: "start"});
            }, 450);
            </script>""",
            unsafe_allow_javascript=True,
        )
else:
    render_how_it_works()

render_footer()
