/* Shared frontend utilities untuk SIAKAD Modul Nilai & Transkrip */

const GRADE_SCALE = {
  A: { numeric: 4.0, passing: true, label: "Sangat Baik (Lulus)" },
  B: { numeric: 3.0, passing: true, label: "Baik (Lulus)" },
  C: { numeric: 2.5, passing: true, label: "Cukup Baik (Lulus)" },
  D: { numeric: 2.0, passing: true, label: "Batas Minimal Lulus" },
  E: { numeric: 0.0, passing: false, label: "Tidak Lulus (< 2.00)" },
};

function esc(value) {
  if (value === null || value === undefined) return "";
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function fmtNum(val, decimals = 2) {
  const num = Number(val ?? 0);
  return Number.isFinite(num) ? num.toFixed(decimals) : "0.00";
}

function showToast(message, type = "info", duration = 4200) {
  const container = document.getElementById("toast-container");
  if (!container) return;
  const el = document.createElement("div");
  el.className = `toast toast-${type}`;
  el.innerHTML = `<span>${esc(message)}</span>`;
  container.appendChild(el);
  setTimeout(() => {
    el.style.opacity = "0";
    el.style.transform = "translateX(20px)";
    el.style.transition = "all 0.2s ease";
    setTimeout(() => el.remove(), 220);
  }, duration);
}

async function apiFetch(url, options = {}) {
  const config = {
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
    ...options,
  };

  const response = await fetch(url, config);
  let data = null;
  const contentType = response.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    data = await response.json();
  } else {
    data = await response.text();
  }

  if (!response.ok) {
    let errMsg = "Terjadi kesalahan pada server.";
    if (data && typeof data === "object") {
      if (typeof data.detail === "string") {
        errMsg = data.detail;
      } else if (Array.isArray(data.detail) && data.detail.length > 0) {
        errMsg = data.detail
          .map((d) => {
            const msg = d.msg || JSON.stringify(d);
            return msg.replace(/^Value error,\s*/i, "");
          })
          .join(" • ");
      } else if (data.message) {
        errMsg = data.message;
      }
    }
    const err = new Error(errMsg);
    err.status = response.status;
    err.data = data;
    throw err;
  }

  return data;
}

function openModal(id) {
  const el = document.getElementById(id);
  if (el) el.classList.add("open");
}

function closeModal(id) {
  const el = document.getElementById(id);
  if (el) el.classList.remove("open");
}

function gradeBadgeHtml(letter) {
  const clean = esc(letter || "-");
  return `<span class="grade-pill grade-${clean}">${clean}</span>`;
}

function predicateBadgeHtml(predikat, badge = "slate") {
  return `<span class="badge badge-${esc(badge)}">${esc(predikat || "-")}</span>`;
}

function toggleSidebar() {
  const sidebar = document.getElementById("app-sidebar");
  if (sidebar) sidebar.classList.toggle("open");
}

async function handleLogout() {
  try {
    await apiFetch("/api/auth/logout", { method: "POST" });
    showToast("Berhasil keluar dari sesi.", "info");
    setTimeout(() => {
      window.location.href = "/login";
    }, 500);
  } catch (err) {
    showToast(err.message, "error");
  }
}

// Tutup modal jika klik di luar dialog
document.addEventListener("click", (e) => {
  if (e.target.classList && e.target.classList.contains("modal-backdrop")) {
    e.target.classList.remove("open");
  }
});
