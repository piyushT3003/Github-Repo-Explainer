// CodeExplainer web client: calls the FastAPI function and renders results.
(function () {
  "use strict";

  const $ = (sel, root = document) => root.querySelector(sel);
  const form = $("#search-form");
  const input = $("#repo-url");
  const submit = $("#submit");
  const loader = $("#loader");
  const errorBox = $("#error");
  const results = $("#results");
  const how = $("#how");

  // ---------------------------------------------------------------- utils
  const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const num = (v) => { const n = parseInt(v, 10); return Number.isFinite(n) ? n : 0; };

  const ICONS = {
    star: '<path d="m12 2 3.1 6.3 6.9 1-5 4.9 1.2 6.8L12 17.8 5.8 21l1.2-6.8-5-4.9 6.9-1z"/>',
    fork: '<circle cx="6" cy="5" r="2"/><circle cx="18" cy="5" r="2"/><circle cx="12" cy="19" r="2"/><path d="M6 7v2a3 3 0 0 0 3 3h6a3 3 0 0 0 3-3V7"/><path d="M12 12v5"/>',
    file: '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/>',
    code: '<path d="m16 18 6-6-6-6"/><path d="m8 6-6 6 6 6"/>',
    eye: '<path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
    list: '<path d="M9 6h12"/><path d="M9 12h12"/><path d="M9 18h12"/><path d="m3 6 1 1 2-2"/><path d="m3 12 1 1 2-2"/><path d="m3 18 1 1 2-2"/>',
    layers: '<path d="m12 2 10 5-10 5L2 7z"/><path d="m2 17 10 5 10-5"/><path d="m2 12 10 5 10-5"/>',
    flow: '<circle cx="5" cy="6" r="2.5"/><circle cx="19" cy="18" r="2.5"/><path d="M7.5 6H14a3 3 0 0 1 3 3v6.5"/><path d="m14 13 3 3 3-3"/>',
    folder: '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
    network: '<rect x="9" y="2" width="6" height="5" rx="1"/><rect x="2" y="17" width="6" height="5" rx="1"/><rect x="16" y="17" width="6" height="5" rx="1"/><path d="M12 7v5"/><path d="M5 17v-2a3 3 0 0 1 3-3h8a3 3 0 0 1 3 3v2"/>',
    spark: '<path d="M12 3l1.9 5.8L20 10l-6.1 1.2L12 17l-1.9-5.8L4 10l6.1-1.2z"/>',
    tree: '<rect x="3" y="3" width="6" height="5" rx="1"/><rect x="15" y="10" width="6" height="5" rx="1"/><rect x="15" y="17" width="6" height="5" rx="1"/><path d="M6 8v9a2 2 0 0 0 2 2h7"/><path d="M6 12h9"/>',
    download: '<path d="M12 3v12"/><path d="m7 10 5 5 5-5"/><path d="M5 21h14"/>',
    alert: '<path d="M12 3 2 21h20z"/><path d="M12 10v4"/><path d="M12 17.5v.5"/>',
  };
  const icon = (name) => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${ICONS[name]}</svg>`;

  const LANGS = {
    ".py": ["Python", "#3572A5", "python"], ".js": ["JavaScript", "#f1e05a", "javascript"], ".jsx": ["JavaScript", "#f1e05a", "javascript"],
    ".ts": ["TypeScript", "#3178c6", "typescript"], ".tsx": ["TypeScript", "#3178c6", "typescript"], ".java": ["Java", "#b07219", "java"],
    ".c": ["C", "#555555", "c"], ".h": ["C", "#555555", "c"], ".cpp": ["C++", "#f34b7d", "cpp"], ".hpp": ["C++", "#f34b7d", "cpp"],
    ".cs": ["C#", "#178600", "csharp"], ".go": ["Go", "#00ADD8", "go"], ".rs": ["Rust", "#dea584", "rust"], ".php": ["PHP", "#4F5D95", "php"],
    ".rb": ["Ruby", "#701516", "ruby"], ".swift": ["Swift", "#F05138", "swift"], ".kt": ["Kotlin", "#A97BFF", "kotlin"], ".kts": ["Kotlin", "#A97BFF", "kotlin"],
    ".sql": ["SQL", "#e38c00", "sql"], ".html": ["HTML", "#e34c26", "xml"], ".css": ["CSS", "#663399", "css"], ".scss": ["SCSS", "#c6538c", "scss"],
    ".vue": ["Vue", "#41b883", "xml"], ".dart": ["Dart", "#00B4AB", "dart"], ".r": ["R", "#198CE7", "r"], ".sh": ["Shell", "#89e051", "bash"],
    ".md": ["Markdown", "#9aa0b4", "markdown"], ".json": ["JSON", "#cbcb41", "json"], ".yml": ["YAML", "#cb171e", "yaml"], ".yaml": ["YAML", "#cb171e", "yaml"],
    ".toml": ["TOML", "#9c4221", "ini"], ".xml": ["XML", "#0060ac", "xml"],
  };
  const langOf = (ext) => LANGS[(ext || "").toLowerCase()] || ["Other", "#6b7088", "plaintext"];
  const extOf = (name) => { const i = name.lastIndexOf("."); return i > 0 ? name.slice(i) : ""; };

  function renderMarkdown(md) {
    if (window.marked && window.DOMPurify) {
      return window.DOMPurify.sanitize(window.marked.parse(md || "", { gfm: true, breaks: false }));
    }
    return `<p>${esc(md).replace(/\n{2,}/g, "</p><p>").replace(/\n/g, "<br>")}</p>`;
  }

  // ---------------------------------------------------------------- status
  async function loadStatus() {
    const pill = $("#status");
    try {
      const res = await fetch("/api/health");
      const data = await res.json();
      if (data.configured) {
        pill.innerHTML = `<span class="cx-dot on"></span><b>Online</b><span>· ${esc(data.model)}</span>`;
      } else {
        pill.innerHTML = '<span class="cx-dot idle"></span><b>AI key missing</b>';
      }
    } catch (e) {
      pill.innerHTML = '<span class="cx-dot off"></span><b>Offline</b>';
    }
  }

  // ---------------------------------------------------------------- errors
  function showError(title, message, hint) {
    errorBox.innerHTML = `
      <div class="cx-card cx-error">
        <div class="ico">${icon("alert")}</div>
        <div><h4>${esc(title)}</h4><p>${esc(message)}</p>${hint ? `<div class="hint">${esc(hint)}</div>` : ""}</div>
      </div>`;
  }

  function classifyError(status, detail) {
    const text = String(detail || "");
    const low = text.toLowerCase();
    if (Array.isArray(detail) || status === 422) return ["That doesn't look like a valid URL", "Enter a full repository link.", "Example: https://github.com/owner/repository"];
    if (status === 400) return ["We couldn't analyze that repository", text, "Check the link points to a public GitHub repository."];
    if (low.includes("rate limit") || low.includes("quota")) return ["Free limit reached", text, "Wait a minute and try again."];
    if (low.includes("api key") || low.includes("no ai key")) return ["AI isn't configured yet", text, "Add GEMINI_API_KEY in the Vercel project settings."];
    if (low.includes("not found")) return ["Repository not found", text, "Make sure the repository exists and is public."];
    if (status === 504) return ["That took too long", "The analysis timed out.", "Try a smaller repository."];
    return ["Something went wrong", text || `HTTP ${status}`, "Try again, or try a smaller repository."];
  }

  // ---------------------------------------------------------------- analyze
  async function analyze(url) {
    errorBox.innerHTML = "";
    url = (url || "").trim();
    if (!url) { showError("Paste a repository link first", "Enter the URL of a public GitHub repository.", "Or pick one of the examples."); return; }

    $("#loader-repo").textContent = url.replace(/^https?:\/\//, "").replace(/^github\.com\//, "");
    loader.classList.remove("cx-hidden");
    submit.disabled = true;
    loader.scrollIntoView({ behavior: "smooth", block: "center" });

    try {
      const res = await fetch("/api/explain", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ repo_url: url }),
      });
      let body = null;
      try { body = await res.json(); } catch (e) { /* non-JSON error page */ }
      if (!res.ok) {
        const [t, m, h] = classifyError(res.status, body && body.detail);
        showError(t, m, h);
        return;
      }
      renderResults(body);
      history.replaceState(null, "", `?repo=${encodeURIComponent(url)}`);
    } catch (e) {
      showError("Can't reach the server", "The request failed before a response arrived.", "Check your connection and try again.");
    } finally {
      loader.classList.add("cx-hidden");
      submit.disabled = false;
    }
  }

  form.addEventListener("submit", (e) => { e.preventDefault(); analyze(input.value); });
  document.querySelectorAll(".cx-chip").forEach((chip) => chip.addEventListener("click", () => {
    input.value = chip.dataset.url;
    analyze(chip.dataset.url);
  }));

  // ---------------------------------------------------------------- results
  const SECTION_STYLE = {
    "PROJECT OVERVIEW": ["eye", "Overview", "#ff3d5a", "#ff8a3d"],
    "MAIN FEATURES": ["list", "Features", "#ff8a3d", "#ffc857"],
    "MAIN TECHNOLOGIES": ["layers", "Stack", "#7c5cff", "#3de0ff"],
    "HOW IT WORKS": ["flow", "Flow", "#3de0ff", "#2ee59d"],
    "IMPORTANT FILES": ["folder", "Files", "#ff3d5a", "#7c5cff"],
    "SIMPLE ARCHITECTURE": ["network", "Architecture", "#2ee59d", "#7c5cff"],
  };

  function parseSections(text) {
    const out = [];
    let title = null, buf = [];
    const flush = () => { const body = buf.join("\n").trim(); if (title !== null || body) out.push([title || "Explanation", body]); };
    (text || "").split("\n").forEach((line) => {
      const m = line.match(/^\s*#{1,4}\s+(.+?)\s*#*\s*$/);
      if (m) { flush(); title = m[1].replace(/\*/g, "").trim(); buf = []; } else buf.push(line);
    });
    flush();
    return out;
  }

  const titleCase = (s) => s.toLowerCase().replace(/\b\w/g, (c) => c.toUpperCase());

  function sectionCard([title, body], first) {
    const key = title.toUpperCase().replace(/[^A-Z ]/g, "").trim();
    const [ic, kicker, c1, c2] = SECTION_STYLE[key] || ["spark", "Insight", "#ff3d5a", "#7c5cff"];
    return `
      <div class="cx-card cx-sec cx-tilt cx-reveal${first ? " first" : ""}">
        <div class="cx-sec-head">
          <div class="cx-sec-ico" style="--c1:${c1};--c2:${c2}">${icon(ic)}</div>
          <div><div class="cx-sec-kicker">${esc(kicker)}</div><div class="cx-sec-title">${esc(titleCase(title))}</div></div>
        </div>
        <div class="cx-md">${renderMarkdown(body || "_No details were generated for this section._")}</div>
      </div>`;
  }

  function buildTree(paths) {
    const root = {};
    paths.forEach((p) => { let node = root; p.split("/").forEach((part) => { node = node[part] = node[part] || {}; }); });
    return root;
  }

  function treeHtml(tree, prefix = "", base = "") {
    const entries = Object.entries(tree).sort((a, b) => {
      const ad = Object.keys(a[1]).length > 0, bd = Object.keys(b[1]).length > 0;
      return ad === bd ? a[0].localeCompare(b[0]) : ad ? -1 : 1;
    });
    return entries.map(([name, child], i) => {
      const last = i === entries.length - 1;
      const branch = last ? "└── " : "├── ";
      const path = base ? `${base}/${name}` : name;
      if (Object.keys(child).length) {
        return `<span class="g">${esc(prefix + branch)}</span><span class="d">${esc(name)}/</span>\n` +
          treeHtml(child, prefix + (last ? "    " : "│   "), path);
      }
      return `<span class="g">${esc(prefix + branch)}</span><span class="cx-file" data-path="${esc(path)}"><i style="background:${langOf(extOf(name))[1]}"></i>${esc(name)}</span>\n`;
    }).join("");
  }

  function fmtDate(v) {
    if (!v) return null;
    const d = new Date(v);
    return isNaN(d) ? null : d.toLocaleDateString(undefined, { day: "2-digit", month: "short", year: "numeric" });
  }

  function renderResults(data) {
    how.classList.add("cx-hidden");
    const files = data.files || [];

    // Header
    const tags = [];
    if (data.language && data.language !== "N/A") tags.push(`<span class="cx-tag">${esc(data.language)}</span>`);
    (data.topics || []).slice(0, 5).forEach((t) => tags.push(`<span class="cx-tag n">#${esc(t)}</span>`));
    if (data.license) tags.push(`<span class="cx-tag n">${esc(data.license)}</span>`);
    const updated = fmtDate(data.updated_at);
    if (updated) tags.push(`<span class="cx-tag n">Updated ${esc(updated)}</span>`);
    const avatar = data.avatar_url || `https://github.com/${encodeURIComponent(data.owner)}.png`;

    // Stats
    const stats = [["Stars", data.stars, "star"], ["Forks", data.forks, "fork"], ["Files analyzed", data.files_analyzed, "file"], ["Lines of code", data.lines_of_code, "code"]];

    // Language breakdown
    const totals = {};
    files.forEach((f) => { const [name, color] = langOf(f.extension); totals[name] = totals[name] || [0, color]; totals[name][0] += Math.max(num(f.lines), 1); });
    const grand = Object.values(totals).reduce((a, v) => a + v[0], 0) || 1;
    let ranked = Object.entries(totals).sort((a, b) => b[1][0] - a[1][0]);
    if (ranked.length > 6) { const rest = ranked.slice(6).reduce((a, [, v]) => a + v[0], 0); ranked = ranked.slice(0, 6).concat([["Other", [rest, "#6b7088"]]]); }

    // Sections
    const sections = parseSections(data.explanation);
    let sectionHtml = "";
    if (sections.length) {
      sectionHtml += sectionCard(sections[0], true);
      let row = [];
      const flushRow = () => { if (row.length) { sectionHtml += `<div class="cx-grid2">${row.map((s) => sectionCard(s)).join("")}</div>`; row = []; } };
      sections.slice(1).forEach((s) => {
        const wide = s[0].toUpperCase().includes("HOW IT WORKS") || s[1].length > 900;
        if (wide) { flushRow(); sectionHtml += sectionCard(s); } else { row.push(s); if (row.length === 2) flushRow(); }
      });
      flushRow();
    }

    const folders = new Set(files.filter((f) => f.path.includes("/")).map((f) => f.path.split("/").slice(0, -1).join("/")));
    const facts = [["Default branch", data.default_branch], ["Source files", files.filter((f) => f.is_source).length], ["Folders", folders.size], ["Repository type", data.repo_type], ["Fetched with", data.acquisition_method]];
    const tree = treeHtml(buildTree(files.map((f) => f.path)));

    results.innerHTML = `
      <div id="cx-results"></div>
      <div class="cx-card cx-repo cx-tilt">
        <img class="cx-avatar" src="${esc(avatar)}" alt="" onerror="this.style.visibility='hidden'">
        <div class="meta">
          <div class="owner">${esc(data.owner)} /</div>
          <h2>${esc(data.repository)}</h2>
          <div class="desc">${esc(data.description)}</div>
          <div class="cx-tags">${tags.join("")}</div>
        </div>
        <a class="cx-gh" href="${esc(data.html_url)}" target="_blank" rel="noopener">View on GitHub ↗</a>
      </div>
      <div class="cx-stats">
        ${stats.map(([label, value, ic], i) => `
          <div class="cx-card cx-stat cx-tilt cx-reveal" data-delay="${i * 90}">
            <div class="ico">${icon(ic)}</div>
            <div class="lbl">${esc(label)}</div>
            <div class="val cx-count" data-to="${num(value)}">${num(value).toLocaleString()}</div>
            <div class="bar"></div>
          </div>`).join("")}
      </div>
      <div class="cx-card cx-langs cx-reveal">
        <div class="cx-sec-kicker">Composition of analyzed files</div>
        <div class="cx-langbar">${ranked.map(([n, v], i) => `<span style="width:${(v[0] / grand * 100).toFixed(2)}%;background:${v[1]};animation-delay:${i * 80}ms" title="${esc(n)}"></span>`).join("")}</div>
        <div class="cx-legend">${ranked.map(([n, v]) => `<span><i style="background:${v[1]}"></i>${esc(n)}<b>${(v[0] / grand * 100).toFixed(1)}%</b></span>`).join("")}</div>
      </div>

      <div class="cx-tabs" role="tablist">
        <button class="cx-btn cx-tab" role="tab" aria-selected="true" data-tab="explain">${icon("spark")}Explanation</button>
        <button class="cx-btn cx-tab" role="tab" aria-selected="false" data-tab="files">${icon("code")}Files</button>
        <button class="cx-btn cx-tab" role="tab" aria-selected="false" data-tab="structure">${icon("tree")}Structure</button>
        <button class="cx-btn cx-tab" role="tab" aria-selected="false" data-tab="export">${icon("download")}Export</button>
      </div>

      <div class="cx-panel" data-panel="explain">${sectionHtml || '<div class="cx-card cx-sec">The model returned an empty explanation.</div>'}</div>

      <div class="cx-panel" data-panel="files" hidden>
        ${files.length ? `
        <div class="cx-files">
          <div class="cx-card cx-tree" id="file-tree">${tree}</div>
          <div>
            <label class="cx-label" for="file-select">Open file</label>
            <select class="cx-select" id="file-select">${files.map((f) => `<option value="${esc(f.path)}">${esc(f.path)}</option>`).join("")}</select>
            <div class="cx-code"><pre id="code-view"></pre></div>
          </div>
        </div>` : '<div class="cx-card cx-sec">No readable files were extracted.</div>'}
      </div>

      <div class="cx-panel" data-panel="structure" hidden>
        <div class="cx-files" style="grid-template-columns:minmax(0,1.3fr) minmax(0,1fr)">
          <div class="cx-card cx-tree" style="max-height:640px"><span class="d">${esc(data.repository)}/</span>\n${tree}</div>
          <div class="cx-card cx-facts" style="padding:8px 22px 10px">${facts.map(([k, v]) => `<div><span>${esc(k)}</span><b>${esc(v)}</b></div>`).join("")}</div>
        </div>
      </div>

      <div class="cx-panel" data-panel="export" hidden>
        <div class="cx-export-actions">
          <button class="cx-btn cx-btn-ghost" id="dl-md">${icon("download")}Download Markdown</button>
          <button class="cx-btn cx-btn-ghost" id="dl-json">${icon("download")}Download JSON</button>
          <button class="cx-btn cx-btn-ghost" id="copy-md">Copy to clipboard</button>
        </div>
        <div class="cx-card"><pre class="cx-pre" id="report"></pre></div>
      </div>`;

    results.classList.remove("cx-hidden");

    // Tabs
    results.querySelectorAll(".cx-tab").forEach((tab) => tab.addEventListener("click", () => {
      results.querySelectorAll(".cx-tab").forEach((t) => t.setAttribute("aria-selected", String(t === tab)));
      results.querySelectorAll(".cx-panel").forEach((p) => { p.hidden = p.dataset.panel !== tab.dataset.tab; });
    }));

    // File viewer
    if (files.length) {
      const select = $("#file-select");
      const view = $("#code-view");
      const show = (path) => {
        const f = files.find((x) => x.path === path);
        if (!f) return;
        select.value = path;
        const lang = langOf(f.extension)[2];
        let highlighted = esc(f.content);
        if (window.hljs && window.hljs.getLanguage(lang)) {
          try { highlighted = window.hljs.highlight(f.content, { language: lang, ignoreIllegals: true }).value; } catch (e) { /* keep plain */ }
        }
        view.innerHTML = highlighted.split("\n").map((l) => `<span class="ln">${l || " "}</span>`).join("");
        results.querySelectorAll(".cx-file").forEach((el) => el.classList.toggle("on", el.dataset.path === path));
      };
      select.addEventListener("change", () => show(select.value));
      $("#file-tree").addEventListener("click", (e) => { const el = e.target.closest(".cx-file"); if (el) show(el.dataset.path); });
      const readme = files.find((f) => !f.path.includes("/") && f.path.toLowerCase().startsWith("readme"));
      show((readme || files.find((f) => f.is_source) || files[0]).path);
    }

    // Export
    const report = `# ${data.full_name}\n\n${data.html_url}\n\n${data.description}\n\n${data.explanation}\n`;
    $("#report").textContent = report;
    const download = (name, text, type) => {
      const a = document.createElement("a");
      a.href = URL.createObjectURL(new Blob([text], { type }));
      a.download = name;
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    };
    $("#dl-md").addEventListener("click", () => download(`${data.repository}_explanation.md`, report, "text/markdown"));
    $("#dl-json").addEventListener("click", () => {
      const meta = Object.assign({}, data, { files: files.map((f) => f.path) });
      download(`${data.repository}_analysis.json`, JSON.stringify(meta, null, 2), "application/json");
    });
    $("#copy-md").addEventListener("click", async (e) => {
      try { await navigator.clipboard.writeText(report); e.target.textContent = "Copied ✓"; } catch (err) { e.target.textContent = "Copy failed"; }
    });

    setTimeout(() => $("#cx-results").scrollIntoView({ behavior: "smooth", block: "start" }), 120);
  }

  // ---------------------------------------------------------------- init
  loadStatus();
  const shared = new URLSearchParams(location.search).get("repo");
  if (shared && /^https:\/\/(www\.)?github\.com\//i.test(shared)) {
    input.value = shared;
    window.addEventListener("load", () => analyze(shared));
  }
})();
