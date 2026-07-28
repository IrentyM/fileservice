const state = { page: 1, pageSize: 20, pages: 0, order: "desc", selected: new Set(), allSelected: false, excluded: new Set(), jobId: null };
const byId = (id) => document.getElementById(id);
const escapeHtml = (value) => String(value).replace(/[&<>'"]/g, (character) => ({ "&":"&amp;", "<":"&lt;", ">":"&gt;", "'":"&#39;", '"':"&quot;" })[character]);

async function api(path, options = {}) {
  const response = await fetch(path, { headers: { "Content-Type": "application/json" }, ...options });
  if (!response.ok) {
    let message = `Ошибка HTTP ${response.status}`;
    try { const data = await response.json(); message = data.detail || data.error?.message || message; } catch (_) { /* no JSON */ }
    throw new Error(message);
  }
  return response.status === 204 ? null : response.json();
}

function formatDate(value) {
  if (!value) return "—";
  return new Intl.DateTimeFormat("ru-RU", { timeZone: "Asia/Novosibirsk", dateStyle: "short", timeStyle: "medium" }).format(new Date(value));
}

function statusText(status) {
  return ({ pending:"Ожидает", running:"Загружается", retrying:"Пауза", completed:"Завершено", failed:"Ошибка" })[status] || "Нет задачи";
}

function renderJob(job) {
  const badge = byId("statusBadge");
  badge.textContent = job ? statusText(job.status) : "Нет задачи";
  badge.className = `badge ${job?.status || ""}`;
  byId("startedAt").textContent = formatDate(job?.started_at);
  byId("discovered").textContent = job?.discovered_count || 0;
  byId("downloaded").textContent = job?.downloaded_count || 0;
  byId("downloadButton").disabled = ["pending", "running", "retrying"].includes(job?.status);
  let message = "";
  if (job?.status === "retrying") message = `Ограничение внешнего API. Повтор через ${job.retry_after_seconds || 0} сек.`;
  if (job?.status === "failed") message = job.error_message || "Загрузка завершилась с ошибкой";
  if (job?.status === "completed") message = "Каталог загружен полностью";
  byId("jobMessage").textContent = message;
}

async function loadCurrentJob() {
  const job = await api("/api/v1/download-jobs/current");
  renderJob(job);
  if (job && ["pending", "running", "retrying"].includes(job.status)) {
    state.jobId = job.id;
    window.setTimeout(pollJob, 1500);
  }
}

async function pollJob() {
  if (!state.jobId) return;
  try {
    const job = await api(`/api/v1/download-jobs/${state.jobId}`);
    renderJob(job);
    await loadFiles();
    if (["pending", "running", "retrying"].includes(job.status)) window.setTimeout(pollJob, 1500);
    else state.jobId = null;
  } catch (error) { byId("jobMessage").textContent = error.message; }
}

async function startDownload() {
  byId("jobMessage").textContent = "Запускаем фоновую загрузку…";
  try {
    const job = await api("/api/v1/download-jobs", { method: "POST" });
    state.jobId = job.id; renderJob(job); pollJob();
  } catch (error) { byId("jobMessage").textContent = error.message; await loadCurrentJob(); }
}

function isSelected(id) { return state.allSelected ? !state.excluded.has(id) : state.selected.has(id); }

function renderFiles(data) {
  state.pages = data.pages;
  byId("fileCount").textContent = `${data.total} файлов`;
  byId("pageLabel").textContent = `Страница ${data.page}${data.pages ? ` из ${data.pages}` : ""}`;
  byId("previousPage").disabled = data.page <= 1;
  byId("nextPage").disabled = data.page >= data.pages;
  const rows = byId("fileRows"); rows.replaceChildren();
  if (!data.items.length) rows.innerHTML = '<tr><td colspan="4" class="empty">Файлы ещё не загружены</td></tr>';
  for (const file of data.items) {
    const row = document.createElement("tr");
    const checked = isSelected(file.id) ? "checked" : "";
    row.innerHTML = `<td><input class="file-select" data-id="${file.id}" type="checkbox" ${checked} aria-label="Выбрать ${escapeHtml(file.name)}"></td><td>${escapeHtml(file.name)}</td><td>${formatDate(file.downloaded_at)}</td><td>${file.size} Б</td>`;
    rows.append(row);
  }
  document.querySelectorAll(".file-select").forEach((element) => element.addEventListener("change", onFileSelection));
  const pageChecks = [...document.querySelectorAll(".file-select")];
  byId("selectPage").checked = pageChecks.length > 0 && pageChecks.every((item) => item.checked);
  byId("selectAllFiles").classList.toggle("active", state.allSelected);
  updateCalculateButton();
}

async function loadFiles() {
  const data = await api(`/api/v1/files?page=${state.page}&page_size=${state.pageSize}&order=${state.order}`);
  if (data.pages && state.page > data.pages) { state.page = data.pages; return loadFiles(); }
  renderFiles(data);
}

function onFileSelection(event) {
  const id = event.target.dataset.id;
  if (state.allSelected) event.target.checked ? state.excluded.delete(id) : state.excluded.add(id);
  else event.target.checked ? state.selected.add(id) : state.selected.delete(id);
  updateCalculateButton();
}

function selectPage(event) {
  document.querySelectorAll(".file-select").forEach((element) => {
    element.checked = event.target.checked;
    const id = element.dataset.id;
    if (state.allSelected) event.target.checked ? state.excluded.delete(id) : state.excluded.add(id);
    else event.target.checked ? state.selected.add(id) : state.selected.delete(id);
  });
  updateCalculateButton();
}

function toggleAllFiles() {
  state.allSelected = !state.allSelected; state.selected.clear(); state.excluded.clear(); loadFiles();
}

function updateCalculateButton() {
  byId("calculateButton").disabled = !state.allSelected && state.selected.size === 0;
}

function renderStatistics(result) {
  const total = result.total;
  byId("overallStatistics").innerHTML = `<h3>Общая статистика (${result.selected_count} файлов)</h3><div class="digits">${Object.entries(total).map(([digit,count]) => `<div class="digit"><strong>${digit}</strong><span>${count}</span></div>`).join("")}</div>`;
  byId("fileStatistics").innerHTML = `<table><thead><tr><th>Файл</th>${Object.keys(total).map((digit) => `<th>${digit}</th>`).join("")}</tr></thead><tbody>${result.files.map((file) => `<tr><td>${escapeHtml(file.name)}</td>${Object.keys(total).map((digit) => `<td>${file.counts[digit] || 0}</td>`).join("")}</tr>`).join("")}</tbody></table>`;
}

async function calculate() {
  const payload = state.allSelected
    ? { selection_mode:"all", excluded_ids:[...state.excluded] }
    : { selection_mode:"selected", file_ids:[...state.selected] };
  try {
    const job = await api("/api/v1/statistics-jobs", { method:"POST", body:JSON.stringify(payload) });
    byId("statisticsSection").classList.remove("hidden"); byId("statisticsStatus").textContent = "Выполняется";
    pollStatistics(job.id);
  } catch (error) { byId("jobMessage").textContent = error.message; }
}

async function pollStatistics(id) {
  const job = await api(`/api/v1/statistics-jobs/${id}`);
  byId("statisticsStatus").textContent = statusText(job.status);
  byId("statisticsStatus").className = `badge ${job.status}`;
  if (job.status === "completed") renderStatistics(job.result);
  else if (["pending", "running"].includes(job.status)) window.setTimeout(() => pollStatistics(id), 1000);
  else byId("overallStatistics").textContent = job.error_message || "Расчёт завершился с ошибкой";
}

byId("downloadButton").addEventListener("click", startDownload);
byId("selectPage").addEventListener("change", selectPage);
byId("selectAllFiles").addEventListener("click", toggleAllFiles);
byId("calculateButton").addEventListener("click", calculate);
byId("sortOrder").addEventListener("change", (event) => { state.order = event.target.value; state.page = 1; loadFiles(); });
byId("previousPage").addEventListener("click", () => { if (state.page > 1) { state.page -= 1; loadFiles(); } });
byId("nextPage").addEventListener("click", () => { if (state.page < state.pages) { state.page += 1; loadFiles(); } });

Promise.all([loadCurrentJob(), loadFiles()]).catch((error) => { byId("jobMessage").textContent = error.message; });
