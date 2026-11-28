/* Core Utilities, API Client, Modals, Toasts, & SVG Monthly Payment Chart */

const AppCore = {
  formatRupiah(value) {
    const num = Number(value || 0);
    return "Rp" + Math.round(num).toLocaleString("id-ID");
  },

  formatDate(isoStr) {
    if (!isoStr) return "-";
    const d = new Date(isoStr);
    if (Number.isNaN(d.getTime())) return isoStr;
    return d.toLocaleDateString("id-ID", { day: "2-digit", month: "short", year: "numeric" });
  },

  formatDateTime(isoStr) {
    if (!isoStr) return "-";
    const d = new Date(isoStr);
    if (Number.isNaN(d.getTime())) return isoStr;
    return d.toLocaleString("id-ID", {
      day: "2-digit",
      month: "short",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  },

  escapeHtml(text) {
    return String(text ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  },

  statusBadge(status) {
    const s = String(status || "").toLowerCase();
    const labels = {
      paid: "Lunas (Paid)",
      partial: "Cicilan (Partial)",
      unpaid: "Belum Bayar (Unpaid)",
      overdue: "Tertunggak (Overdue)",
      success: "Sukses",
      failed: "Gagal",
      pending: "Pending",
      processed: "Processed",
      duplicate_idempotent: "Idempotent (Skip)",
      invalid_signature: "Invalid Signature",
      ignored_status: "Ignored Status",
      before_due: "Sebelum Jatuh Tempo",
      overdue_2_months: "Tunggakan > 2 Bulan",
      lunas: "Lunas",
      menunggak_overdue: "Menunggak (Overdue)",
      belum_lunas: "Belum Lunas",
    };
    const cssMap = {
      paid: "badge-paid",
      success: "badge-paid",
      processed: "badge-paid",
      lunas: "badge-paid",
      partial: "badge-partial",
      duplicate_idempotent: "badge-partial",
      before_due: "badge-partial",
      unpaid: "badge-unpaid",
      pending: "badge-unpaid",
      ignored_status: "badge-unpaid",
      belum_lunas: "badge-unpaid",
      overdue: "badge-overdue",
      overdue_2_months: "badge-overdue",
      failed: "badge-overdue",
      invalid_signature: "badge-overdue",
      menunggak_overdue: "badge-overdue",
    };
    const cls = cssMap[s] || "badge-neutral";
    const lbl = labels[s] || status;
    return `<span class="badge ${cls}">${this.escapeHtml(lbl)}</span>`;
  },

  async api(url, options = {}) {
    const config = {
      method: options.method || "GET",
      headers: { ...(options.headers || {}) },
    };
    if (options.body !== undefined) {
      if (options.body instanceof FormData) {
        config.body = options.body;
      } else {
        config.headers["Content-Type"] = "application/json";
        config.body = JSON.stringify(options.body);
      }
    }
    const resp = await fetch(url, config);
    const contentType = resp.headers.get("content-type") || "";
    const data = contentType.includes("application/json")
      ? await resp.json()
      : await resp.text();

    if (!resp.ok) {
      const msg =
        (data && (data.message || data.detail)) ||
        `Permintaan gagal (HTTP ${resp.status})`;
      const error = new Error(msg);
      error.status = resp.status;
      error.data = data;
      throw error;
    }
    return data;
  },

  toast(message, type = "info") {
    const container = document.getElementById("toast-container");
    const el = document.createElement("div");
    el.className = `toast ${type}`;
    el.innerHTML = `<div style="flex:1;">${this.escapeHtml(message)}</div>`;
    container.appendChild(el);
    setTimeout(() => {
      el.style.opacity = "0";
      el.style.transition = "opacity 0.25s ease";
      setTimeout(() => el.remove(), 260);
    }, 4200);
  },

  copyText(text) {
    navigator.clipboard
      .writeText(text)
      .then(() => this.toast("Berhasil disalin ke clipboard.", "success"))
      .catch(() => this.toast("Gagal menyalin teks.", "error"));
  },

  renderMonthlyChart(months) {
    if (!months || months.length === 0) {
      return `<div class="empty-state">Belum ada data transaksi pembayaran untuk grafik bulanan.</div>`;
    }
    const width = Math.max(560, months.length * 104);
    const height = 270;
    const padL = 68;
    const padR = 24;
    const padT = 28;
    const padB = 54;
    const plotW = width - padL - padR;
    const plotH = height - padT - padB;
    const maxVal = Math.max(...months.map((m) => m.total_amount), 1);
    const niceMax = Math.ceil(maxVal / 5_000_000) * 5_000_000 || maxVal;
    const stepX = plotW / months.length;
    const barW = Math.min(46, stepX * 0.52);

    const gridLines = [0, 0.25, 0.5, 0.75, 1]
      .map((ratio) => {
        const y = padT + plotH * (1 - ratio);
        const val = Math.round(niceMax * ratio);
        const shortVal =
          val >= 1_000_000
            ? `Rp${(val / 1_000_000).toFixed(val % 1_000_000 === 0 ? 0 : 1)}jt`
            : `Rp${Math.round(val / 1000)}rb`;
        return `
          <line x1="${padL}" y1="${y}" x2="${width - padR}" y2="${y}" stroke="#e2e8f0" stroke-dasharray="4 4" />
          <text x="${padL - 8}" y="${y + 4}" text-anchor="end" font-size="11" fill="#64748b">${shortVal}</text>
        `;
      })
      .join("");

    const points = [];
    const bars = months
      .map((m, i) => {
        const cx = padL + i * stepX + stepX / 2;
        const barH = (m.total_amount / niceMax) * plotH;
        const x = cx - barW / 2;
        const y = padT + plotH - barH;
        points.push(`${cx.toFixed(1)},${y.toFixed(1)}`);
        const shortTop = `${(m.total_amount / 1_000_000).toFixed(1)}jt`;
        const momTxt =
          m.mom_change_percent === null || m.mom_change_percent === undefined
            ? ""
            : `${m.mom_change_percent >= 0 ? "+" : ""}${m.mom_change_percent}%`;
        const momColor =
          m.mom_change_percent === null
            ? "#64748b"
            : m.mom_change_percent >= 0
            ? "#059669"
            : "#dc2626";
        return `
          <g>
            <rect x="${x}" y="${y}" width="${barW}" height="${Math.max(barH, 2)}" rx="6" fill="url(#sppBarGrad)">
              <title>${this.escapeHtml(m.label)}: ${this.formatRupiah(m.total_amount)} (${m.transaction_count} transaksi)</title>
            </rect>
            <text x="${cx}" y="${Math.max(14, y - 8)}" text-anchor="middle" font-size="11" font-weight="700" fill="#1e293b">${shortTop}</text>
            <text x="${cx}" y="${height - 26}" text-anchor="middle" font-size="11.5" font-weight="600" fill="#334155">${this.escapeHtml(m.label)}</text>
            <text x="${cx}" y="${height - 10}" text-anchor="middle" font-size="10.5" fill="${momColor}">${momTxt || m.transaction_count + " trx"}</text>
          </g>
        `;
      })
      .join("");

    const trendLine =
      points.length > 1
        ? `<polyline fill="none" stroke="#059669" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" points="${points.join(" ")}" />`
        : "";
    const dots = points
      .map((pt) => {
        const [px, py] = pt.split(",");
        return `<circle cx="${px}" cy="${py}" r="4" fill="#ffffff" stroke="#059669" stroke-width="2.5" />`;
      })
      .join("");

    return `
      <div class="chart-container">
        <svg viewBox="0 0 ${width} ${height}" width="100%" style="min-width:520px;max-height:290px;">
          <defs>
            <linearGradient id="sppBarGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stop-color="#3b82f6" />
              <stop offset="100%" stop-color="#4f46e5" stop-opacity="0.82" />
            </linearGradient>
          </defs>
          ${gridLines}
          ${bars}
          ${trendLine}
          ${dots}
        </svg>
      </div>
    `;
  },

  async openReceiptModal(paymentId) {
    openModal("Bukti Pembayaran (Receipt)", `<div class="loading-state"><div class="spinner"></div><div>Memuat bukti pembayaran...</div></div>`, "");
    try {
      const r = await this.api(`/api/payments/${paymentId}/receipt`);
      const bodyHtml = `
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;flex-wrap:wrap;gap:8px;">
          <div>
            <strong>${this.escapeHtml(r.receipt_number)}</strong>
            <div class="text-muted" style="font-size:12px;">Dikirim ke ${this.escapeHtml(r.recipient_email)}</div>
          </div>
          <span class="badge badge-paid">${this.escapeHtml(r.delivery_channel)} (${this.escapeHtml(r.delivery_status)})</span>
        </div>
        <div class="receipt-box">${this.escapeHtml(r.body)}</div>
      `;
      const footerHtml = `
        <button type="button" class="btn btn-outline" onclick="AppCore.copyText(${JSON.stringify(r.body)})">Salin Teks</button>
        <button type="button" class="btn btn-primary" onclick="window.print()">Cetak Bukti</button>
        <button type="button" class="btn btn-outline" onclick="closeModal()">Tutup</button>
      `;
      openModal(`Bukti Pembayaran • ${r.receipt_number}`, bodyHtml, footerHtml);
    } catch (err) {
      openModal("Gagal Memuat Receipt", `<div class="alert alert-danger">${this.escapeHtml(err.message)}</div>`, `<button class="btn btn-outline" onclick="closeModal()">Tutup</button>`);
    }
  },
};

function openModal(title, bodyHtml, footerHtml = "") {
  document.getElementById("modal-title").textContent = title;
  document.getElementById("modal-body").innerHTML = bodyHtml;
  document.getElementById("modal-footer").innerHTML = footerHtml;
  document.getElementById("global-modal").classList.add("open");
}

function closeModal() {
  document.getElementById("global-modal").classList.remove("open");
}

function toggleSidebar(open) {
  document.getElementById("sidebar").classList.toggle("open", open);
  document.getElementById("sidebar-overlay").classList.toggle("open", open);
}

async function logoutUser() {
  try {
    await AppCore.api("/api/auth/logout", { method: "POST" });
  } finally {
    window.location.href = "/login";
  }
}
