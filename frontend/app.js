// DriftGuard client script (vanilla JS, zero build step)

const tabs = document.querySelectorAll(".tab");
const panels = document.querySelectorAll(".panel");

tabs.forEach((btn) => {
  btn.addEventListener("click", () => {
    tabs.forEach((t) => t.classList.remove("active"));
    panels.forEach((p) => p.classList.remove("active"));
    btn.classList.add("active");
    document.getElementById(`tab-${btn.dataset.tab}`).classList.add("active");
  });
});

function escapeHtml(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function formatBytes(bytes) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

async function loadHealth() {
  const el = document.getElementById("healthStatus");
  try {
    const res = await fetch("/api/health");
    const data = await res.json();
    el.textContent = `${data.documents_indexed} docs · ${data.chunks_indexed} chunks indexed`;
  } catch {
    el.textContent = "Server unreachable";
  }
}

async function loadDocuments() {
  const tbody = document.getElementById("documentsTableBody");
  const res = await fetch("/api/documents");
  const data = await res.json();
  tbody.innerHTML = data.documents
    .map(
      (d) => `
      <tr>
        <td>${escapeHtml(d.filename)}</td>
        <td><code>${escapeHtml(d.file_type.toUpperCase())}</code></td>
        <td>${escapeHtml(d.doc_category)}</td>
        <td>${escapeHtml((d.api_versions || []).join(", "))}</td>
        <td>${escapeHtml(d.pages_loaded)}</td>
        <td>${escapeHtml(formatBytes(d.size_bytes))}</td>
      </tr>`
    )
    .join("");
}

async function loadProviders() {
  const list = document.getElementById("providersList");
  const res = await fetch("/api/providers");
  const data = await res.json();
  list.innerHTML = data.providers
    .map((p) => {
      const state = p.configured ? "Ready" : "Not configured";
      return `<li><strong>${escapeHtml(p.label)}</strong> — ${state} (${escapeHtml(p.mode)})</li>`;
    })
    .join("");
}

async function loadExperiments() {
  const tbody = document.getElementById("experimentsTableBody");
  const res = await fetch("/api/experiments/chunking");
  const data = await res.json();
  if (!data.available || !data.results.length) {
    tbody.innerHTML = `<tr><td colspan="6" class="muted">Run experiments/chunking_experiment.py to generate metrics.</td></tr>`;
    return;
  }
  tbody.innerHTML = data.results
    .map(
      (r) => `
      <tr>
        <td><strong>${escapeHtml(r.label)}</strong></td>
        <td>${escapeHtml(r.chunk_size)}</td>
        <td>${escapeHtml(r.chunk_overlap)}</td>
        <td>${escapeHtml(r.num_chunks)}</td>
        <td>${(r.hit_at_3 * 100).toFixed(1)}%</td>
        <td>${r.mrr.toFixed(3)}</td>
      </tr>`
    )
    .join("");
}

// Example chips
document.querySelectorAll(".chip").forEach((chip) => {
  chip.addEventListener("click", () => {
    document.getElementById("questionInput").value = chip.dataset.q;
    document.getElementById("questionInput").focus();
  });
});

// Query submit
document.getElementById("queryForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const question = document.getElementById("questionInput").value.trim();
  if (!question) return;

  const btn = document.getElementById("askBtn");
  btn.disabled = true;
  btn.textContent = "Searching...";

  try {
    const res = await fetch("/api/query", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        question,
        retrieval_mode: document.getElementById("retrievalSelect").value,
        provider: document.getElementById("providerSelect").value,
        api_version: document.getElementById("versionSelect").value,
        doc_category: document.getElementById("categorySelect").value,
      }),
    });
    const data = await res.json();
    renderAnswer(data);
  } catch (err) {
    alert("Failed to query the RAG backend: " + err.message);
  } finally {
    btn.disabled = false;
    btn.textContent = "Ask";
  }
});

function renderAnswer(data) {
  const section = document.getElementById("answerSection");
  section.classList.remove("hidden");

  const badge = document.getElementById("confidenceBadge");
  badge.textContent = data.confidence;
  badge.className = "badge";
  if (data.confidence === "GROUNDED") badge.classList.add("grounded");
  else if (data.confidence === "PARTIAL") badge.classList.add("partial");
  else badge.classList.add("refused");

  document.getElementById("providerMeta").textContent =
    `Provider: ${data.provider_used} · Mode: ${data.retrieval_mode} · Top vec sim: ${data.top_vector_score}`;
  document.getElementById("latencyMeta").textContent =
    `Retrieval: ${data.latency_ms.retrieval} ms · Total: ${data.latency_ms.total} ms`;

  document.getElementById("answerBody").textContent = data.answer;

  const cites = document.getElementById("citationsRow");
  if (data.citations && data.citations.length) {
    cites.innerHTML = data.citations
      .map(
        (c) =>
          `<span class="cite-pill">${escapeHtml(c.filename)} · p.${escapeHtml(c.page)}</span>`
      )
      .join("");
  } else {
    cites.innerHTML = `<span class="meta-text">No supporting sources passed the grounding threshold.</span>`;
  }

  document.getElementById("chunkCount").textContent = data.retrieved_chunks.length;
  const tbody = document.getElementById("evidenceTableBody");
  tbody.innerHTML = data.retrieved_chunks
    .map((ch) => {
      const vecText = ch.vector_rank != null ? `#${ch.vector_rank} (${ch.vector_score})` : "—";
      const bm25Text = ch.bm25_rank != null ? `#${ch.bm25_rank}` : "—";
      const snippet = ch.content.length > 210 ? ch.content.slice(0, 210) + "..." : ch.content;
      return `
        <tr>
          <td>${escapeHtml(ch.filename)}</td>
          <td>p.${escapeHtml(ch.page)}</td>
          <td>${escapeHtml((ch.matched_by || []).join(" + "))}</td>
          <td>${escapeHtml(vecText)}</td>
          <td>${escapeHtml(bm25Text)}</td>
          <td>${escapeHtml(ch.rrf_score)}</td>
          <td class="excerpt-cell">${escapeHtml(snippet)}</td>
        </tr>`;
    })
    .join("");
}

// File upload
document.getElementById("uploadForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const input = document.getElementById("fileInput");
  const msg = document.getElementById("uploadMessage");
  if (!input.files.length) return;

  const formData = new FormData();
  formData.append("file", input.files[0]);
  msg.textContent = "Uploading and rebuilding index...";

  try {
    const res = await fetch("/api/upload", { method: "POST", body: formData });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Upload failed");
    msg.textContent = `Indexed ${data.filename}. Corpus now has ${data.documents_indexed} docs (${data.chunks_indexed} chunks).`;
    input.value = "";
    await Promise.all([loadHealth(), loadDocuments()]);
  } catch (err) {
    msg.textContent = `Error: ${err.message}`;
  }
});

document.getElementById("reindexBtn").addEventListener("click", async () => {
  const msg = document.getElementById("uploadMessage");
  msg.textContent = "Rebuilding FAISS and BM25 index...";
  try {
    const res = await fetch("/api/reindex", { method: "POST" });
    const data = await res.json();
    msg.textContent = `Index rebuilt: ${data.documents_indexed} docs (${data.chunks_indexed} chunks).`;
    await Promise.all([loadHealth(), loadDocuments()]);
  } catch (err) {
    msg.textContent = `Error: ${err.message}`;
  }
});

// Initial load
loadHealth();
loadDocuments();
loadProviders();
loadExperiments();
