// static/js/sqlite_app.js
// Compatible con:
// - Auth por cookie (fetch con credentials: "include")
// - Auth por JWT (Authorization: Bearer ... si existe token)
// No rompe rutas de imágenes: usa image_path tal cual si ya es URL/absoluta.

const API_PREFIX = "/api/v2";

let currentTask = null;
let ratings = {
  relevance_visual: null,
  factual_accuracy: null,
  neutrality: null,
};

function setStatus(msg, isError = false) {
  const el = document.getElementById("statusMessage");
  if (!el) return;
  el.textContent = msg || "";
  el.style.color = isError ? "#dc3545" : (msg ? "#198754" : "#6c757d");
}

function updateSaveButtonState() {
  const btn = document.getElementById("saveEvaluationBtn");
  if (!btn) return;
  const ok = ratings.relevance_visual && ratings.factual_accuracy && ratings.neutrality;
  btn.disabled = !ok;
}

function clearRatingUI() {
  ratings = { relevance_visual: null, factual_accuracy: null, neutrality: null };
  document.querySelectorAll(".rating-group .btn").forEach((b) => b.classList.remove("active"));
  updateSaveButtonState();
}

function applySavedEvaluation(evalObj) {
  if (!evalObj) return;

  ["relevance_visual", "factual_accuracy", "neutrality"].forEach((k) => {
    if (evalObj[k] != null) ratings[k] = parseInt(evalObj[k], 10);
  });

  document.querySelectorAll(".rating-group").forEach((group) => {
    const criterion = group.getAttribute("data-criterion");
    const val = ratings[criterion];
    if (!val) return;

    group.querySelectorAll(".btn").forEach((btn) => {
      btn.classList.toggle("active", btn.getAttribute("data-value") === String(val));
    });
  });

  updateSaveButtonState();
}

// --- Token helpers (si existe; si no, cookie igual funciona) ---
function getTokenFromAnyPlace() {
  // 1) localStorage (si tu login lo guarda)
  const ls = localStorage.getItem("access_token");
  if (ls) return ls;

  // 2) variable global inyectada por template (si la usas)
  if (window.ACCESS_TOKEN) return window.ACCESS_TOKEN;

  // 3) cookie NO HttpOnly (si existe; si es HttpOnly no se puede leer, pero igual sirve credentials: include)
  const m = document.cookie.match(/(?:^|;\s*)access_token=([^;]+)/);
  if (m) return decodeURIComponent(m[1]);

  return null;
}

async function apiFetch(path, options = {}) {
  const headers = { ...(options.headers || {}) };

  // Si hay token disponible, lo mandamos por Authorization
  const token = getTokenFromAnyPlace();
  if (token) headers["Authorization"] = `Bearer ${token}`;

  // JSON body
  if (options.body && !(options.body instanceof FormData)) {
    headers["Content-Type"] = headers["Content-Type"] || "application/json";
  }

  const res = await fetch(`${API_PREFIX}${path}`, {
    ...options,
    headers,
    credentials: "include", // <-- CLAVE para cookie-session / JWT en cookie
  });

  if (res.status === 204) return { ok: res.ok, status: res.status, data: null };

  const ctype = res.headers.get("content-type") || "";
  let data = null;
  try {
    data = ctype.includes("application/json") ? await res.json() : await res.text();
  } catch {
    data = null;
  }
  return { ok: res.ok, status: res.status, data };
}

// --- Imagen: no inventa ruta fija ---
function resolveImageSrc(imagePath) {
  if (!imagePath) return "";

  // Si ya es URL o ruta absoluta, úsala
  if (imagePath.startsWith("http://") || imagePath.startsWith("https://") || imagePath.startsWith("/")) {
    return imagePath;
  }

  // Si es relativa, intenta prefijos comunes SIN romper:
  // (elige el primero que calce en tu backend; si tu backend sirve directo /static/... entonces funcionará)
  const candidates = [
    `/static/${imagePath}`,
    `/static/images/${imagePath}`,
    `/images/${imagePath}`,
    `/${imagePath}`,
  ];
  return candidates[0];
}

function renderTask(task) {
  currentTask = task;

  const img = document.getElementById("taskImage");
  const caption = document.getElementById("captionText");
  const meta = document.getElementById("taskMeta");
  const badge = document.getElementById("taskStatusBadge");

  if (!task) {
    if (img) img.src = "";
    if (caption) caption.textContent = "No hay tareas pendientes por ahora.";
    if (meta) meta.textContent = "—";
    if (badge) badge.textContent = "—";
    clearRatingUI();
    return;
  }

  if (img) img.src = resolveImageSrc(task.image_path);
  if (caption) caption.textContent = task.initial_ocr_text || "—";
  if (meta) meta.textContent = `annotation_id=${task.annotation_id} · image_id=${task.image_id}`;
  if (badge) badge.textContent = task.status || "—";

  clearRatingUI();

  if (task.evaluation) {
    applySavedEvaluation(task.evaluation);
    setStatus("Se cargó tu última evaluación guardada.", false);
  } else {
    setStatus("");
  }
}

function wireRatingButtons() {
  document.querySelectorAll(".rating-group").forEach((group) => {
    const criterion = group.getAttribute("data-criterion");
    group.querySelectorAll(".btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const val = parseInt(btn.getAttribute("data-value"), 10);
        ratings[criterion] = val;

        group.querySelectorAll(".btn").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");

        updateSaveButtonState();
      });
    });
  });
}

async function loadNextTask() {
  setStatus("Cargando tarea…");
  const resp = await apiFetch("/task/next", { method: "GET" });

  if (resp.status === 204) {
    renderTask(null);
    setStatus("No hay tareas pendientes.", false);
    return;
  }

  if (!resp.ok) {
    const msg = resp.data?.error || resp.data || `Error HTTP ${resp.status}`;
    // Si es 401, es auth realmente
    if (resp.status === 401) {
      setStatus("Authentication failed", true);
      return;
    }
    setStatus(msg, true);
    return;
  }

  renderTask(resp.data);
}

async function saveEvaluation() {
  if (!currentTask) return;

  const payload = {
    relevance_visual: ratings.relevance_visual,
    factual_accuracy: ratings.factual_accuracy,
    neutrality: ratings.neutrality,
  };

  setStatus("Guardando…");

  const resp = await apiFetch(`/evaluations/${currentTask.annotation_id}`, {
    method: "POST",
    body: JSON.stringify(payload),
  });

  if (!resp.ok) {
    const msg = resp.data?.error || resp.data || `Error HTTP ${resp.status}`;
    if (resp.status === 401) {
      setStatus("Authentication failed", true);
      return;
    }
    setStatus(msg, true);
    return;
  }

  setStatus("✅ Evaluación guardada. Cargando siguiente…", false);
  await loadNextTask();
}

function wireSaveButton() {
  const btn = document.getElementById("saveEvaluationBtn");
  if (!btn) return;
  btn.addEventListener("click", saveEvaluation);
}

function wireLogout() {
  const btn = document.getElementById("logoutBtn");
  if (!btn) return;

  btn.addEventListener("click", async () => {
    try { await apiFetch("/logout", { method: "POST" }); } catch {}
    localStorage.removeItem("access_token");
    localStorage.removeItem("refresh_token");
    window.location.href = "/login";
  });
}

async function init() {
  wireRatingButtons();
  wireSaveButton();
  wireLogout();
  await loadNextTask();
}

document.addEventListener("DOMContentLoaded", init);