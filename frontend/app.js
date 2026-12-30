// DriftGuard single-page client (vanilla JS, zero build step)

const healthDot = document.getElementById("healthDot");
const healthText = document.getElementById("healthText");
const queryForm = document.getElementById("queryForm");
const questionInput = document.getElementById("questionInput");
const askBtn = document.getElementById("askBtn");
const errorBanner = document.getElementById("errorBanner");
const answerSection = document.getElementById("answerSection");
const chunksDrawer = document.getElementById("chunksDrawer");

const versionSelect = document.getElementById("versionSelect");
const categorySelect = document.getElementById("categorySelect");
const retrievalSelect = document.getElementById("retrievalSelect");
const providerSelect = document.getElementById("providerSelect");
const activeFiltersHint = document.getElementById("activeFiltersHint");

const uploadForm = document.getElementById("uploadForm");
const fileInput = document.getElementById("fileInput");
const uploadBtn = document.getElementById("uploadBtn");
const uploadMessage = document.getElementById("uploadMessage");
const documentsList = document.getElementById("documentsList");

function escapeHtml(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function formatAnswer(text) {
  const escaped = escapeHtml(text || "").trim();
  if (!escaped) return "";

  const formatInline = (line) =>
    line
      .replace(/`([^`]+)`/g, "<code>$1</code>")
      .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");

  return escaped
    .split(/\n{2,}/)
    .map((block) => `<p>${block.split("\n").map(formatInline).join("<br />")}</p>`)
    .join("");
}

function showError(message) {
  errorBanner.textContent = message;
  errorBanner.classList.remove("hidden");
}

function clearError() {
  errorBanner.textContent = "";
  errorBanner.classList.add("hidden");
}

function updateFiltersHint() {
  const active = [];
  if (versionSelect.value !== "all") active.push(versionSelect.value);
  if (categorySelect.value !== "all") active.push(categorySelect.value.replace("_", " "));
  if (retrievalSelect.value !== "hybrid") active.push(retrievalSelect.value);
  if (providerSelect.value !== "auto") active.push(providerSelect.value);
  activeFiltersHint.textContent = active.join(" · ");
}

[versionSelect, categorySelect, retrievalSelect, providerSelect].forEach((el) => {
  el.addEventListener("change", updateFiltersHint);
});

async function loadHealth() {
  try {
    const res = await fetch("/api/health");
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    healthDot.className = "status-dot online";
    healthText.textContent = `${data.documents_indexed} docs · ${data.chunks_indexed} chunks`;
  } catch {
    healthDot.className = "status-dot offline";
    healthText.textContent = "Server unreachable";
  }
}

async function loadDocuments() {
  try {
    const res = await fetch("/api/documents");
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    const docs = data.documents || [];
    if (!docs.length) {
      documentsList.innerHTML = `<li><span>No documents indexed</span></li>`;
      return;
    }
    documentsList.innerHTML = docs
      .map((d) => {
        const type = d.file_type ? d.file_type.toUpperCase() : "";
        return `<li><span>${escapeHtml(d.filename)}</span><span class="doc-meta">${escapeHtml(type)}</span></li>`;
      })
      .join("");
  } catch {
    documentsList.innerHTML = `<li><span>Unable to load document list</span></li>`;
  }
}

// Example chips
document.querySelectorAll(".chip").forEach((chip) => {
  chip.addEventListener("click", () => {
    questionInput.value = chip.dataset.q || "";
    questionInput.focus();
  });
});

// Ctrl+Enter / Cmd+Enter submits query
questionInput.addEventListener("keydown", (e) => {
  if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
    e.preventDefault();
    queryForm.requestSubmit();
  }
});

// Query submission
queryForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const question = questionInput.value.trim();
  if (!question) {
    questionInput.focus();
    return;
  }

  clearError();
  askBtn.disabled = true;
  askBtn.textContent = "Asking...";

  try {
    const res = await fetch("/api/query", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        question,
        retrieval_mode: retrievalSelect.value,
        provider: providerSelect.value,
        api_version: versionSelect.value,
        doc_category: categorySelect.value,
      }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || `Request failed (${res.status})`);
    renderAnswer(data);
  } catch (err) {
    showError(`Could not run query: ${err.message}`);
  } finally {
    askBtn.disabled = false;
    askBtn.textContent = "Ask";
  }
});

function renderAnswer(data) {
  answerSection.classList.remove("hidden");
  chunksDrawer.removeAttribute("open");

  const badge = document.getElementById("confidenceBadge");
  badge.textContent = data.confidence || "UNKNOWN";
  badge.className = "badge";
  if (data.confidence === "GROUNDED") badge.classList.add("grounded");
  else if (data.confidence === "PARTIAL") badge.classList.add("partial");
  else badge.classList.add("refused");

  const metaParts = [];
  if (data.provider_used) metaParts.push(data.provider_used);
  if (data.latency_ms && data.latency_ms.total != null) metaParts.push(`${data.latency_ms.total} ms`);
  document.getElementById("answerMeta").textContent = metaParts.join(" · ");

  document.getElementById("answerBody").innerHTML = formatAnswer(data.answer);

  const citationsRow = document.getElementById("citationsRow");
  if (data.citations && data.citations.length) {
    citationsRow.innerHTML = data.citations
      .map(
        (c) => `<span class="cite-pill">${escapeHtml(c.filename)} · p.${escapeHtml(c.page)}</span>`
      )
      .join("");
  } else {
    citationsRow.innerHTML = `<span class="no-citations">No citations above grounding threshold.</span>`;
  }

  const chunks = data.retrieved_chunks || [];
  document.getElementById("chunkCount").textContent = String(chunks.length);
  const tbody = document.getElementById("evidenceTableBody");
  tbody.innerHTML = chunks
    .map((ch) => {
      const vecText = ch.vector_rank != null ? `#${ch.vector_rank} (${ch.vector_score})` : "—";
      const bm25Text = ch.bm25_rank != null ? `#${ch.bm25_rank}` : "—";
      const matchedBy = (ch.matched_by || []).join(" + ") || "—";
      const content = String(ch.content || "");
      const snippet = content.length > 220 ? `${content.slice(0, 220)}...` : content;
      return `
        <tr>
          <td class="source-cell">${escapeHtml(ch.filename)}</td>
          <td class="mono">p.${escapeHtml(ch.page)}</td>
          <td class="mono">${escapeHtml(matchedBy)}</td>
          <td class="mono">${escapeHtml(vecText)}</td>
          <td class="mono">${escapeHtml(bm25Text)}</td>
          <td class="mono">${escapeHtml(ch.rrf_score)}</td>
          <td class="excerpt-cell">${escapeHtml(snippet)}</td>
        </tr>`;
    })
    .join("");
}

// Upload document
uploadForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  if (!fileInput.files.length) return;

  const formData = new FormData();
  formData.append("file", fileInput.files[0]);

  uploadBtn.disabled = true;
  uploadBtn.textContent = "Uploading...";
  uploadMessage.className = "upload-message";
  uploadMessage.textContent = "Indexing document...";

  try {
    const res = await fetch("/api/upload", { method: "POST", body: formData });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Upload failed");
    uploadMessage.className = "upload-message ok";
    uploadMessage.textContent = `Indexed ${data.filename} (${data.documents_indexed} docs · ${data.chunks_indexed} chunks).`;
    fileInput.value = "";
    await Promise.all([loadHealth(), loadDocuments()]);
  } catch (err) {
    uploadMessage.className = "upload-message error";
    uploadMessage.textContent = err.message;
  } finally {
    uploadBtn.disabled = false;
    uploadBtn.textContent = "Upload";
  }
});

// Initial load
updateFiltersHint();
loadHealth();
loadDocuments();
