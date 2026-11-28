/* Page Controllers untuk seluruh 10 halaman Sistem Manajemen Pembayaran SPP */

const rootEl = () => document.getElementById("page-root");
const ctx = () => window.APP_CONTEXT;

function renderError(message) {
  rootEl().innerHTML = `<div class="alert alert-danger"><strong>Terjadi Kesalahan:</strong> ${AppCore.escapeHtml(message)}</div>`;
}

/* ============================================================================
 * 1. DASHBOARD KEUANGAN (ADMIN)
 * ============================================================================ */
async function initDashboardPage() {
  try {
    const [overview, prodiRes, monthly, studentsRes, jobsRes] = await Promise.all([
      AppCore.api("/api/dashboard/overview"),
      AppCore.api("/api/dashboard/prodi"),
      AppCore.api("/api/dashboard/monthly-payments"),
      AppCore.api("/api/dashboard/students"),
      AppCore.api("/api/scheduler/jobs"),
    ]);

    const prodiCards = prodiRes.items
      .map(
        (p) => `
      <div style="border:1px solid var(--border);border-radius:10px;padding:16px;background:var(--surface-alt);">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
          <strong style="font-size:15px;">Program Studi ${AppCore.escapeHtml(p.program_studi)}</strong>
          <span class="badge ${p.collection_rate >= 80 ? "badge-paid" : "badge-unpaid"}">${p.collection_rate}% Collection Rate</span>
        </div>
        <div class="progress-track" style="margin-bottom:12px;">
          <div class="progress-fill" style="width:${Math.min(100, p.collection_rate)}%;"></div>
        </div>
        <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:8px;font-size:12.5px;">
          <div>
            <div class="text-muted">Total Tagihan</div>
            <strong>${AppCore.formatRupiah(p.total_billed)}</strong>
          </div>
          <div>
            <div class="text-muted">Diterima</div>
            <strong style="color:var(--emerald);">${AppCore.formatRupiah(p.total_paid)}</strong>
          </div>
          <div>
            <div class="text-muted">Tunggakan</div>
            <strong style="color:var(--rose);">${AppCore.formatRupiah(p.total_arrears)}</strong>
          </div>
        </div>
        <div class="text-muted" style="font-size:11.5px;margin-top:8px;">
          ${p.billing_count} tagihan • ${p.paid_count} lunas • ${p.overdue_count} overdue
        </div>
      </div>`
      )
      .join("");

    const jobsHtml = (jobsRes.jobs || [])
      .map(
        (j) => `
      <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;padding:10px 0;border-bottom:1px solid var(--border);">
        <div style="min-width:0;">
          <div style="font-weight:600;font-size:13px;">${AppCore.escapeHtml(j.name)}</div>
          <div class="text-muted" style="font-size:11.5px;">Jadwal berikut: ${AppCore.formatDateTime(j.next_run_time)}</div>
        </div>
        <button class="btn btn-outline btn-sm" onclick="triggerJobFromDash('${j.id}')">Jalankan</button>
      </div>`
      )
      .join("");

    rootEl().innerHTML = `
      <div class="kpi-grid">
        <div class="kpi-card">
          <div class="kpi-label">Total Seluruh Tagihan</div>
          <div class="kpi-value">${AppCore.formatRupiah(overview.total_billed)}</div>
          <div class="kpi-sub">${overview.total_billings} tagihan • Denda: ${AppCore.formatRupiah(overview.total_penalty)}</div>
        </div>
        <div class="kpi-card emerald">
          <div class="kpi-label">Total Pembayaran Diterima</div>
          <div class="kpi-value" style="color:var(--emerald);">${AppCore.formatRupiah(overview.total_paid)}</div>
          <div class="kpi-sub">Tagihan Lunas: ${overview.status_counts.paid || 0} • Partial: ${overview.status_counts.partial || 0}</div>
        </div>
        <div class="kpi-card rose">
          <div class="kpi-label">Total Sisa Tunggakan</div>
          <div class="kpi-value" style="color:var(--rose);">${AppCore.formatRupiah(overview.total_remaining)}</div>
          <div class="kpi-sub">Overdue: ${overview.status_counts.overdue || 0} • Unpaid: ${overview.status_counts.unpaid || 0}</div>
        </div>
        <div class="kpi-card indigo">
          <div class="kpi-label">Collection Rate Global</div>
          <div class="kpi-value">${overview.collection_rate}%</div>
          <div class="kpi-sub">Total Bayar / Total Tagihan × 100%</div>
        </div>
        <div class="kpi-card amber">
          <div class="kpi-label">KRS Terblokir</div>
          <div class="kpi-value">${overview.krs_blocked_students_count} / ${overview.total_students}</div>
          <div class="kpi-sub">${overview.overdue_more_than_2_months_count} mahasiswa nunggak &gt;2 bulan</div>
        </div>
      </div>

      <div class="grid-asymmetric">
        <div class="card">
          <div class="card-header">
            <div>
              <h2 class="card-title">Grafik Pembayaran SPP per Bulan</h2>
              <p class="card-subtitle">
                Tren pendapatan: <strong>${AppCore.escapeHtml(monthly.trend_direction.toUpperCase())}</strong> •
                Rata-rata bulanan: ${AppCore.formatRupiah(monthly.average_monthly)}
              </p>
            </div>
            <div style="display:flex;gap:8px;">
              <button class="btn btn-primary btn-sm" onclick="openGenerateBillingModal(initDashboardPage)">+ Generate Billing</button>
              <button class="btn btn-outline btn-sm" onclick="runPenaltiesAction(initDashboardPage)">Update Denda</button>
            </div>
          </div>
          <div class="card-body">
            ${AppCore.renderMonthlyChart(monthly.months)}
          </div>
        </div>

        <div class="card">
          <div class="card-header">
            <div>
              <h2 class="card-title">Ringkasan per Program Studi</h2>
              <p class="card-subtitle">Collection rate &amp; realisasi pembayaran per prodi</p>
            </div>
          </div>
          <div class="card-body" style="display:grid;gap:14px;">
            ${prodiCards || '<div class="empty-state">Belum ada tagihan program studi.</div>'}
            <div style="margin-top:6px;">
              <div style="font-size:12px;font-weight:700;color:var(--text-muted);text-transform:uppercase;margin-bottom:4px;">
                APScheduler Cron Jobs Aktif
              </div>
              ${jobsHtml || '<div class="text-muted" style="font-size:12.5px;">Scheduler belum aktif.</div>'}
            </div>
          </div>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <div>
            <h2 class="card-title">Dashboard Keuangan per Mahasiswa</h2>
            <p class="card-subtitle">Rekapitulasi tagihan, pembayaran, sisa tunggakan, dan status kelayakan KRS</p>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;">
            <input id="dash-student-search" class="form-control" style="width:220px;" placeholder="Cari NIM atau nama..." oninput="filterDashboardStudents()" />
            <label style="font-size:13px;display:flex;align-items:center;gap:6px;cursor:pointer;">
              <input id="dash-arrears-only" type="checkbox" onchange="filterDashboardStudents()" />
              Hanya Menunggak
            </label>
          </div>
        </div>
        <div class="table-responsive">
          <table>
            <thead>
              <tr>
                <th>Mahasiswa</th>
                <th>Prodi</th>
                <th class="text-right">Total Tagihan</th>
                <th class="text-right">Sudah Bayar</th>
                <th class="text-right">Sisa Tagihan</th>
                <th>Lunas / Belum</th>
                <th>Status Tunggakan</th>
                <th>KRS</th>
                <th>Aksi</th>
              </tr>
            </thead>
            <tbody id="dash-students-tbody"></tbody>
          </table>
        </div>
      </div>
    `;

    window._dashStudentsCache = studentsRes.items;
    filterDashboardStudents();
  } catch (err) {
    renderError(err.message);
  }
}

function filterDashboardStudents() {
  const q = (document.getElementById("dash-student-search")?.value || "").trim().toLowerCase();
  const arrearsOnly = Boolean(document.getElementById("dash-arrears-only")?.checked);
  const rows = (window._dashStudentsCache || []).filter((s) => {
    if (arrearsOnly && s.total_remaining <= 0) return false;
    if (q && !s.nim.toLowerCase().includes(q) && !s.student_name.toLowerCase().includes(q)) return false;
    return true;
  });

  const tbody = document.getElementById("dash-students-tbody");
  if (!tbody) return;
  if (!rows.length) {
    tbody.innerHTML = `<tr><td colspan="9" class="empty-state">Tidak ada data mahasiswa yang sesuai filter.</td></tr>`;
    return;
  }
  tbody.innerHTML = rows
    .map(
      (s) => `
    <tr>
      <td>
        <div class="font-bold">${AppCore.escapeHtml(s.student_name)}</div>
        <div class="font-mono text-muted">${AppCore.escapeHtml(s.nim)} ${s.is_active ? "" : "• <span style='color:var(--amber)'>Cuti</span>"}</div>
      </td>
      <td>${AppCore.escapeHtml(s.program_studi)}</td>
      <td class="text-right">${AppCore.formatRupiah(s.total_billed)}</td>
      <td class="text-right" style="color:var(--emerald);font-weight:600;">${AppCore.formatRupiah(s.total_paid)}</td>
      <td class="text-right" style="color:${s.total_remaining > 0 ? "var(--rose)" : "var(--text-muted)"};font-weight:700;">${AppCore.formatRupiah(s.total_remaining)}</td>
      <td><span class="badge badge-paid">${s.paid_count}</span> / <span class="badge ${s.unpaid_count > 0 ? "badge-unpaid" : "badge-neutral"}">${s.unpaid_count}</span></td>
      <td>${AppCore.statusBadge(s.arrears_status)}</td>
      <td>${s.krs_eligible ? '<span class="badge badge-eligible">Bisa KRS</span>' : '<span class="badge badge-blocked">Blokir KRS</span>'}</td>
      <td><a class="btn btn-outline btn-sm" href="/student-portal?nim=${encodeURIComponent(s.nim)}">Detail</a></td>
    </tr>`
    )
    .join("");
}

async function triggerJobFromDash(jobId) {
  try {
    const res = await AppCore.api(`/api/scheduler/jobs/${jobId}/run`, { method: "POST" });
    AppCore.toast(`Job ${jobId} berhasil dijalankan.`, "success");
    if (ctx().activePage === "dashboard") initDashboardPage();
    if (ctx().activePage === "reminders") initRemindersPage();
    return res;
  } catch (err) {
    AppCore.toast(err.message, "error");
  }
}

async function runPenaltiesAction(refreshFn) {
  try {
    const res = await AppCore.api("/api/billings/apply-penalties", { method: "POST" });
    AppCore.toast(
      `Evaluasi selesai: ${res.checked_count} tagihan diperiksa, ${res.updated_count} diperbarui (${res.marked_overdue_count} baru overdue).`,
      "success"
    );
    if (refreshFn) refreshFn();
  } catch (err) {
    AppCore.toast(err.message, "error");
  }
}

function openGenerateBillingModal(onSuccess) {
  const todayStr = new Date().toISOString().slice(0, 10);
  const bodyHtml = `
    <div class="alert alert-info">
      Tagihan akan dibuat otomatis bagi seluruh <strong>mahasiswa aktif</strong> (Teknik: Rp5.000.000, Ekonomi: Rp4.000.000).
      Mahasiswa yang sudah memiliki tagihan pada semester tersebut akan dilewati otomatis (anti-duplikat).
    </div>
    <form id="gen-billing-form">
      <div class="form-grid">
        <div class="form-group">
          <label class="form-label">Kode Semester</label>
          <input class="form-control" id="gen-semester" required value="2026-2" placeholder="Contoh: 2026-2" />
        </div>
        <div class="form-group">
          <label class="form-label">Nama Semester</label>
          <input class="form-control" id="gen-sem-name" value="Genap 2026/2027" placeholder="Contoh: Genap 2026/2027" />
        </div>
      </div>
      <div class="form-grid">
        <div class="form-group">
          <label class="form-label">Tanggal Mulai Semester</label>
          <input class="form-control" id="gen-start-date" type="date" required value="${todayStr}" />
        </div>
        <div class="form-group">
          <label class="form-label">Jatuh Tempo (Hari setelah mulai)</label>
          <input class="form-control" id="gen-due-days" type="number" min="1" max="90" value="14" />
        </div>
      </div>
    </form>
  `;
  const footerHtml = `
    <button type="button" class="btn btn-outline" onclick="closeModal()">Batal</button>
    <button type="button" class="btn btn-primary" id="gen-submit-btn">Generate Tagihan</button>
  `;
  openModal("Generate Tagihan Semester", bodyHtml, footerHtml);

  document.getElementById("gen-submit-btn").onclick = async () => {
    const btn = document.getElementById("gen-submit-btn");
    btn.disabled = true;
    btn.textContent = "Memproses...";
    try {
      const res = await AppCore.api("/api/billings/generate", {
        method: "POST",
        body: {
          semester: document.getElementById("gen-semester").value.trim(),
          semester_name: document.getElementById("gen-sem-name").value.trim() || null,
          start_date: document.getElementById("gen-start-date").value,
          due_days: Number(document.getElementById("gen-due-days").value || 14),
        },
      });
      closeModal();
      AppCore.toast(
        `Semester ${res.semester}: ${res.created_count} tagihan dibuat, ${res.skipped_count} dilewati. Jatuh tempo: ${res.due_date}.`,
        "success"
      );
      if (onSuccess) onSuccess();
    } catch (err) {
      AppCore.toast(err.message, "error");
      btn.disabled = false;
      btn.textContent = "Generate Tagihan";
    }
  };
}

/* ============================================================================
 * 2. DAFTAR TAGIHAN
 * ============================================================================ */
async function initBillingsPage() {
  const isAdmin = ctx().user.role === "admin";
  try {
    const semRes = await AppCore.api("/api/semesters");
    const semOptions = (semRes.items || [])
      .map((s) => `<option value="${AppCore.escapeHtml(s.code)}">${AppCore.escapeHtml(s.code)} - ${AppCore.escapeHtml(s.name)}</option>`)
      .join("");

    rootEl().innerHTML = `
      <div class="card">
        <div class="card-header">
          <div>
            <h2 class="card-title">Manajemen Tagihan SPP</h2>
            <p class="card-subtitle">Pencarian dan filter tagihan berdasarkan status, program studi, dan semester</p>
          </div>
          ${
            isAdmin
              ? `<div style="display:flex;gap:8px;flex-wrap:wrap;">
                  <button class="btn btn-outline btn-sm" onclick="runPenaltiesAction(loadBillingsTable)">Hitung Denda Overdue</button>
                  <button class="btn btn-primary btn-sm" onclick="openGenerateBillingModal(loadBillingsTable)">+ Generate Billing Semester</button>
                </div>`
              : ""
          }
        </div>
        <div class="card-body">
          <div class="filter-bar">
            <input id="f-search" class="form-control search-input" placeholder="Cari NIM, nama mahasiswa, atau nomor tagihan..." oninput="loadBillingsTable()" />
            <select id="f-status" class="form-select" onchange="loadBillingsTable()">
              <option value="">Semua Status</option>
              <option value="unpaid">Unpaid</option>
              <option value="partial">Partial</option>
              <option value="paid">Paid</option>
              <option value="overdue">Overdue</option>
            </select>
            ${
              isAdmin
                ? `<select id="f-prodi" class="form-select" onchange="loadBillingsTable()">
                    <option value="">Semua Prodi</option>
                    <option value="Teknik">Teknik</option>
                    <option value="Ekonomi">Ekonomi</option>
                  </select>`
                : ""
            }
            <select id="f-semester" class="form-select" onchange="loadBillingsTable()">
              <option value="">Semua Semester</option>
              ${semOptions}
            </select>
          </div>

          <div class="table-responsive">
            <table>
              <thead>
                <tr>
                  <th>No. Tagihan</th>
                  <th>Mahasiswa</th>
                  <th>Semester</th>
                  <th>Prodi</th>
                  <th class="text-right">Total (+Denda)</th>
                  <th class="text-right">Dibayar</th>
                  <th class="text-right">Sisa</th>
                  <th>Jatuh Tempo</th>
                  <th>Status</th>
                  <th>Aksi</th>
                </tr>
              </thead>
              <tbody id="billings-tbody">
                <tr><td colspan="10" class="loading-state"><div class="spinner"></div></td></tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>
    `;
    await loadBillingsTable();
  } catch (err) {
    renderError(err.message);
  }
}

async function loadBillingsTable() {
  const params = new URLSearchParams();
  const search = document.getElementById("f-search")?.value.trim();
  const status = document.getElementById("f-status")?.value;
  const prodi = document.getElementById("f-prodi")?.value;
  const semester = document.getElementById("f-semester")?.value;
  if (search) params.set("search", search);
  if (status) params.set("status", status);
  if (prodi) params.set("program_studi", prodi);
  if (semester) params.set("semester", semester);

  try {
    const res = await AppCore.api(`/api/billings?${params.toString()}`);
    const tbody = document.getElementById("billings-tbody");
    if (!res.items.length) {
      tbody.innerHTML = `<tr><td colspan="10" class="empty-state">Tidak ada tagihan ditemukan.</td></tr>`;
      return;
    }
    tbody.innerHTML = res.items
      .map(
        (b) => `
      <tr>
        <td class="font-mono font-bold"><a href="/billings/${b.id}">${AppCore.escapeHtml(b.invoice_number)}</a></td>
        <td>
          <div class="font-bold">${AppCore.escapeHtml(b.student_name || b.nim)}</div>
          <div class="font-mono text-muted">${AppCore.escapeHtml(b.nim)}</div>
        </td>
        <td>${AppCore.escapeHtml(b.semester)}</td>
        <td>${AppCore.escapeHtml(b.program_studi)}</td>
        <td class="text-right">
          <div class="font-bold">${AppCore.formatRupiah(b.total)}</div>
          ${b.penalty_amount > 0 ? `<div style="font-size:11px;color:var(--rose);">Denda: +${AppCore.formatRupiah(b.penalty_amount)}</div>` : ""}
        </td>
        <td class="text-right" style="color:var(--emerald);">${AppCore.formatRupiah(b.amount_paid)}</td>
        <td class="text-right" style="color:${b.remaining_amount > 0 ? "var(--rose)" : "var(--text-muted)"};font-weight:700;">${AppCore.formatRupiah(b.remaining_amount)}</td>
        <td>
          <div>${AppCore.formatDate(b.due_date)}</div>
          ${b.days_overdue > 0 ? `<div style="font-size:11px;color:var(--rose);">Telat ${b.days_overdue} hari</div>` : ""}
        </td>
        <td>${AppCore.statusBadge(b.status)}</td>
        <td>
          <div style="display:flex;gap:6px;">
            <a class="btn btn-outline btn-sm" href="/billings/${b.id}">Detail</a>
            ${b.remaining_amount > 0 ? `<a class="btn btn-primary btn-sm" href="/simulator?billing_id=${b.id}">Bayar</a>` : ""}
          </div>
        </td>
      </tr>`
      )
      .join("");
  } catch (err) {
    AppCore.toast(err.message, "error");
  }
}

/* ============================================================================
 * 3. DETAIL TAGIHAN & PEMBAYARAN MANUAL
 * ============================================================================ */
async function initBillingDetailPage() {
  const billingId = ctx().billingId;
  const isAdmin = ctx().user.role === "admin";
  try {
    const [b, methodsRes] = await Promise.all([
      AppCore.api(`/api/billings/${billingId}`),
      AppCore.api("/api/payment-methods"),
    ]);

    const pct = b.total > 0 ? Math.min(100, Math.round((b.amount_paid / b.total) * 100)) : 0;
    const methodOptions = methodsRes.items
      .map((m) => `<option value="${AppCore.escapeHtml(m.code)}">${AppCore.escapeHtml(m.name)}</option>`)
      .join("");

    const paymentsRows = (b.payments || []).length
      ? b.payments
          .map(
            (p) => `
          <tr>
            <td class="font-mono">${AppCore.escapeHtml(p.transaction_id)}</td>
            <td>${AppCore.formatDateTime(p.payment_date)}</td>
            <td>${AppCore.escapeHtml(p.payment_method)} <span class="badge badge-neutral">${AppCore.escapeHtml(p.source)}</span></td>
            <td class="text-right font-bold" style="color:var(--emerald);">${AppCore.formatRupiah(p.amount)}</td>
            <td>${AppCore.statusBadge(p.status)}</td>
            <td><button class="btn btn-outline btn-sm" onclick="AppCore.openReceiptModal(${p.id})">Lihat Receipt</button></td>
          </tr>`
          )
          .join("")
      : `<tr><td colspan="6" class="empty-state">Belum ada pembayaran untuk tagihan ini.</td></tr>`;

    const remindersHtml = (b.reminders || []).length
      ? b.reminders
          .map(
            (r) => `
          <div class="reminder-card ${r.reminder_type === "before_due" ? "before_due" : "overdue"}">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
              <strong>${AppCore.escapeHtml(r.subject)}</strong>
              ${AppCore.statusBadge(r.reminder_type)}
            </div>
            <div class="text-muted" style="font-size:12px;margin-bottom:8px;">Dikirim ${AppCore.formatDateTime(r.sent_at)} ke ${AppCore.escapeHtml(r.recipient_email)}</div>
            <pre style="margin:0;white-space:pre-wrap;font-family:inherit;font-size:12.5px;color:#334155;">${AppCore.escapeHtml(r.message)}</pre>
          </div>`
          )
          .join("")
      : `<div class="empty-state">Belum ada reminder yang dikirim untuk tagihan ini.</div>`;

    rootEl().innerHTML = `
      <div style="margin-bottom:14px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;">
        <a href="/billings" class="btn btn-outline btn-sm">← Kembali ke Daftar Tagihan</a>
        ${b.remaining_amount > 0 ? `<a href="/simulator?billing_id=${b.id}" class="btn btn-primary btn-sm">Bayar via Payment Gateway Simulasi</a>` : ""}
      </div>

      <div class="grid-asymmetric">
        <div class="card">
          <div class="card-header">
            <div>
              <h2 class="card-title">${AppCore.escapeHtml(b.invoice_number)}</h2>
              <p class="card-subtitle">${AppCore.escapeHtml(b.student_name)} (${AppCore.escapeHtml(b.nim)}) • Prodi ${AppCore.escapeHtml(b.program_studi)}</p>
            </div>
            ${AppCore.statusBadge(b.status)}
          </div>
          <div class="card-body">
            <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:14px;margin-bottom:18px;">
              <div>
                <div class="text-muted" style="font-size:12px;">Tagihan Pokok</div>
                <div style="font-size:16px;font-weight:700;">${AppCore.formatRupiah(b.base_amount)}</div>
              </div>
              <div>
                <div class="text-muted" style="font-size:12px;">Denda Keterlambatan</div>
                <div style="font-size:16px;font-weight:700;color:${b.penalty_amount > 0 ? "var(--rose)" : "var(--text)"};">${AppCore.formatRupiah(b.penalty_amount)}</div>
              </div>
              <div>
                <div class="text-muted" style="font-size:12px;">Total Tagihan</div>
                <div style="font-size:16px;font-weight:800;">${AppCore.formatRupiah(b.total)}</div>
              </div>
              <div>
                <div class="text-muted" style="font-size:12px;">Sudah Dibayar</div>
                <div style="font-size:16px;font-weight:700;color:var(--emerald);">${AppCore.formatRupiah(b.amount_paid)}</div>
              </div>
              <div>
                <div class="text-muted" style="font-size:12px;">Sisa Tagihan</div>
                <div style="font-size:18px;font-weight:800;color:${b.remaining_amount > 0 ? "var(--rose)" : "var(--emerald)"};">${AppCore.formatRupiah(b.remaining_amount)}</div>
              </div>
              <div>
                <div class="text-muted" style="font-size:12px;">Jatuh Tempo</div>
                <div style="font-size:15px;font-weight:700;">${AppCore.formatDate(b.due_date)}</div>
                ${b.days_overdue > 0 ? `<div style="font-size:11.5px;color:var(--rose);">Terlambat ${b.days_overdue} hari</div>` : ""}
              </div>
            </div>

            <div style="margin-bottom:6px;display:flex;justify-content:space-between;font-size:12.5px;">
              <span>Progres Pelunasan</span>
              <strong>${pct}%</strong>
            </div>
            <div class="progress-track">
              <div class="progress-fill" style="width:${pct}%;"></div>
            </div>
          </div>
        </div>

        <div class="card">
          <div class="card-header">
            <div>
              <h2 class="card-title">Catat Pembayaran Manual</h2>
              <p class="card-subtitle">Transaksi atomic (create payment + update billing + receipt)</p>
            </div>
          </div>
          <div class="card-body">
            ${
              b.remaining_amount <= 0
                ? `<div class="alert alert-success">Tagihan ini sudah <strong>LUNAS</strong>. Tidak ada sisa pembayaran.</div>`
                : !isAdmin
                ? `<div class="alert alert-info">Mahasiswa dapat melakukan pelunasan melalui <a href="/simulator?billing_id=${b.id}"><strong>Halaman Pembayaran Simulasi</strong></a>.</div>`
                : `
                <form id="manual-pay-form">
                  <div class="form-group">
                    <label class="form-label">Nominal Pembayaran (Rp)</label>
                    <input id="mp-amount" type="number" min="1" class="form-control" required value="${b.remaining_amount}" />
                    <div style="display:flex;gap:6px;margin-top:6px;">
                      <button type="button" class="btn btn-outline btn-sm" onclick="document.getElementById('mp-amount').value=${Math.ceil(b.remaining_amount / 2)}">Bayar 50% (Partial)</button>
                      <button type="button" class="btn btn-outline btn-sm" onclick="document.getElementById('mp-amount').value=${b.remaining_amount}">Bayar Lunas</button>
                    </div>
                  </div>
                  <div class="form-group">
                    <label class="form-label">Metode Pembayaran</label>
                    <select id="mp-method" class="form-select">${methodOptions}</select>
                  </div>
                  <div class="form-group">
                    <label class="form-label">Catatan (Opsional)</label>
                    <input id="mp-notes" class="form-control" placeholder="Pembayaran loket / transfer manual" />
                  </div>
                  <button id="mp-submit" type="submit" class="btn btn-emerald" style="width:100%;">Proses Pembayaran Manual</button>
                </form>`
            }
          </div>
        </div>
      </div>

      <div class="card">
        <div class="card-header"><h2 class="card-title">Riwayat Pembayaran Tagihan Ini</h2></div>
        <div class="table-responsive">
          <table>
            <thead>
              <tr>
                <th>ID Transaksi</th>
                <th>Tanggal Bayar</th>
                <th>Metode</th>
                <th class="text-right">Nominal</th>
                <th>Status</th>
                <th>Receipt</th>
              </tr>
            </thead>
            <tbody>${paymentsRows}</tbody>
          </table>
        </div>
      </div>

      <div class="card">
        <div class="card-header"><h2 class="card-title">Riwayat Reminder Pembayaran</h2></div>
        <div class="card-body">${remindersHtml}</div>
      </div>
    `;

    const form = document.getElementById("manual-pay-form");
    if (form) {
      form.addEventListener("submit", async (e) => {
        e.preventDefault();
        const btn = document.getElementById("mp-submit");
        btn.disabled = true;
        btn.textContent = "Memproses...";
        try {
          const res = await AppCore.api("/api/payments", {
            method: "POST",
            body: {
              billing_id: billingId,
              amount: Number(document.getElementById("mp-amount").value),
              method: document.getElementById("mp-method").value,
              notes: document.getElementById("mp-notes").value.trim() || null,
            },
          });
          AppCore.toast(
            `Pembayaran ${AppCore.formatRupiah(res.payment.amount)} berhasil! Status: ${res.billing.status.toUpperCase()}.`,
            "success"
          );
          await initBillingDetailPage();
          AppCore.openReceiptModal(res.payment.id);
        } catch (err) {
          AppCore.toast(err.message, "error");
          btn.disabled = false;
          btn.textContent = "Proses Pembayaran Manual";
        }
      });
    }
  } catch (err) {
    renderError(err.message);
  }
}

/* ============================================================================
 * 4. RIWAYAT PEMBAYARAN
 * ============================================================================ */
async function initPaymentsPage() {
  try {
    const methodsRes = await AppCore.api("/api/payment-methods");
    const methodOpts = methodsRes.items
      .map((m) => `<option value="${AppCore.escapeHtml(m.name)}">${AppCore.escapeHtml(m.name)}</option>`)
      .join("");

    rootEl().innerHTML = `
      <div class="card">
        <div class="card-header">
          <div>
            <h2 class="card-title">Riwayat Seluruh Transaksi Pembayaran</h2>
            <p class="card-subtitle">Transaksi manual dan otomatis via payment gateway webhook beserta bukti pembayaran</p>
          </div>
        </div>
        <div class="card-body">
          <div class="filter-bar">
            <input id="p-search" class="form-control search-input" placeholder="Cari ID transaksi, NIM, atau nomor tagihan..." oninput="loadPaymentsTable()" />
            <select id="p-method" class="form-select" onchange="loadPaymentsTable()">
              <option value="">Semua Metode</option>
              ${methodOpts}
            </select>
            <select id="p-source" class="form-select" onchange="loadPaymentsTable()">
              <option value="">Semua Sumber</option>
              <option value="webhook">Webhook Gateway</option>
              <option value="manual">Manual Admin</option>
            </select>
          </div>
          <div class="table-responsive">
            <table>
              <thead>
                <tr>
                  <th>ID Transaksi</th>
                  <th>Tanggal</th>
                  <th>Mahasiswa</th>
                  <th>Tagihan</th>
                  <th>Metode &amp; Sumber</th>
                  <th class="text-right">Nominal</th>
                  <th>Status</th>
                  <th>Bukti (Receipt)</th>
                </tr>
              </thead>
              <tbody id="payments-tbody"></tbody>
            </table>
          </div>
        </div>
      </div>
    `;
    await loadPaymentsTable();
  } catch (err) {
    renderError(err.message);
  }
}

async function loadPaymentsTable() {
  const params = new URLSearchParams();
  const q = document.getElementById("p-search")?.value.trim();
  const method = document.getElementById("p-method")?.value;
  const source = document.getElementById("p-source")?.value;
  if (q) params.set("search", q);
  if (method) params.set("method", method);
  if (source) params.set("source", source);

  try {
    const res = await AppCore.api(`/api/payments?${params.toString()}`);
    const tbody = document.getElementById("payments-tbody");
    if (!res.items.length) {
      tbody.innerHTML = `<tr><td colspan="8" class="empty-state">Belum ada transaksi pembayaran.</td></tr>`;
      return;
    }
    tbody.innerHTML = res.items
      .map(
        (p) => `
      <tr>
        <td class="font-mono font-bold">${AppCore.escapeHtml(p.transaction_id)}</td>
        <td>${AppCore.formatDateTime(p.payment_date)}</td>
        <td>
          <div class="font-bold">${AppCore.escapeHtml(p.student_name || p.nim || "-")}</div>
          <div class="font-mono text-muted">${AppCore.escapeHtml(p.nim || "")}</div>
        </td>
        <td><a href="/billings/${p.billing_id}" class="font-mono">${AppCore.escapeHtml(p.invoice_number || "#" + p.billing_id)}</a></td>
        <td>
          <div>${AppCore.escapeHtml(p.payment_method)}</div>
          <span class="badge badge-neutral" style="font-size:10px;">${AppCore.escapeHtml(p.source)}</span>
        </td>
        <td class="text-right font-bold" style="color:var(--emerald);">${AppCore.formatRupiah(p.amount)}</td>
        <td>${AppCore.statusBadge(p.status)}</td>
        <td><button class="btn btn-outline btn-sm" onclick="AppCore.openReceiptModal(${p.id})">${AppCore.escapeHtml(p.receipt_number || "Receipt")}</button></td>
      </tr>`
      )
      .join("");
  } catch (err) {
    AppCore.toast(err.message, "error");
  }
}

/* ============================================================================
 * 5. SIMULASI PAYMENT GATEWAY & WEBHOOK
 * ============================================================================ */
async function initSimulatorPage() {
  const isAdmin = ctx().user.role === "admin";
  const urlParams = new URLSearchParams(window.location.search);
  const preselectedBilling = urlParams.get("billing_id");

  try {
    const [billRes, methodsRes, logsRes] = await Promise.all([
      AppCore.api("/api/billings"),
      AppCore.api("/api/payment-methods"),
      isAdmin ? AppCore.api("/api/webhook/logs?limit=25") : Promise.resolve({ items: [] }),
    ]);

    const openBillings = billRes.items.filter((b) => b.remaining_amount > 0);
    window._simBillingsMap = Object.fromEntries(billRes.items.map((b) => [String(b.id), b]));

    const billingOptions = openBillings.length
      ? openBillings
          .map(
            (b) =>
              `<option value="${b.id}" ${String(b.id) === preselectedBilling ? "selected" : ""}>
                #${b.id} • ${AppCore.escapeHtml(b.invoice_number)} — ${AppCore.escapeHtml(b.student_name)} (Sisa: ${AppCore.formatRupiah(b.remaining_amount)} | ${b.status.toUpperCase()})
              </option>`
          )
          .join("")
      : `<option value="">Seluruh tagihan sudah lunas</option>`;

    const methodOptions = methodsRes.items
      .map((m) => `<option value="${AppCore.escapeHtml(m.name)}">${AppCore.escapeHtml(m.name)}</option>`)
      .join("");

    const logsRows = (logsRes.items || []).length
      ? logsRes.items
          .map(
            (l) => `
          <tr>
            <td>${AppCore.formatDateTime(l.received_at)}</td>
            <td class="font-mono">${AppCore.escapeHtml(l.transaction_id || "-")}</td>
            <td>#${l.billing_id || "-"}</td>
            <td>${l.signature_valid ? '<span class="badge badge-paid">Valid</span>' : '<span class="badge badge-overdue">Invalid</span>'}</td>
            <td>${AppCore.statusBadge(l.result_status)}</td>
            <td>HTTP ${l.http_status}</td>
            <td style="font-size:12.5px;">${AppCore.escapeHtml(l.response_message)}</td>
          </tr>`
          )
          .join("")
      : `<tr><td colspan="7" class="empty-state">Belum ada log webhook yang masuk.</td></tr>`;

    rootEl().innerHTML = `
      <div class="grid-2">
        <div class="card">
          <div class="card-header">
            <div>
              <h2 class="card-title">Simulator Payment Gateway</h2>
              <p class="card-subtitle">Kirim notifikasi pembayaran bertanda tangan HMAC-SHA256 ke <code>POST /payment/webhook</code></p>
            </div>
          </div>
          <div class="card-body">
            <form id="sim-form">
              <div class="form-group">
                <label class="form-label">Pilih Tagihan Belum Lunas</label>
                <select id="sim-billing" class="form-select" onchange="syncSimAmount()" ${openBillings.length ? "" : "disabled"}>
                  ${billingOptions}
                </select>
              </div>
              <div class="form-grid">
                <div class="form-group">
                  <label class="form-label">Metode Pembayaran</label>
                  <select id="sim-method" class="form-select">${methodOptions}</select>
                </div>
                <div class="form-group">
                  <label class="form-label">Status Gateway</label>
                  <select id="sim-status" class="form-select">
                    <option value="success">success (Berhasil)</option>
                    <option value="pending">pending (Menunggu)</option>
                    <option value="failed">failed (Gagal)</option>
                  </select>
                </div>
              </div>
              <div class="form-grid">
                <div class="form-group">
                  <label class="form-label">Nominal Pembayaran (Rp)</label>
                  <input id="sim-amount" type="number" min="1" class="form-control" required />
                </div>
                <div class="form-group">
                  <label class="form-label">Transaction ID (Opsional, auto jika kosong)</label>
                  <input id="sim-txid" class="form-control" placeholder="TRX-GW-..." />
                </div>
              </div>
              <div style="display:flex;gap:10px;flex-wrap:wrap;margin-top:6px;">
                <button id="sim-submit" type="submit" class="btn btn-primary" ${openBillings.length ? "" : "disabled"}>
                  ⚡ Proses Pembayaran Simulasi
                </button>
                <button type="button" class="btn btn-outline" onclick="generateCurlSample()" ${openBillings.length ? "" : "disabled"}>
                  Generate Perintah curl
                </button>
                <button id="sim-replay-btn" type="button" class="btn btn-outline" style="display:none;" onclick="replayLastWebhook()">
                  🔁 Uji Idempotency (Kirim Ulang)
                </button>
              </div>
            </form>
            <div id="sim-result-box" style="margin-top:16px;"></div>
          </div>
        </div>

        <div class="card">
          <div class="card-header">
            <div>
              <h2 class="card-title">Pengujian Webhook via curl</h2>
              <p class="card-subtitle">Payload valid lengkap dengan HMAC-SHA256 signature untuk uji terminal</p>
            </div>
          </div>
          <div class="card-body">
            <div id="curl-box">
              <div class="alert alert-info">
                Pilih tagihan di sebelah kiri lalu klik <strong>Generate Perintah curl</strong> untuk mendapatkan perintah <code>curl</code> siap pakai dengan signature valid.
              </div>
            </div>
          </div>
        </div>
      </div>

      ${
        isAdmin
          ? `<div class="card">
              <div class="card-header">
                <div>
                  <h2 class="card-title">Audit Log Webhook Masuk</h2>
                  <p class="card-subtitle">Rekaman verifikasi signature, idempotency, dan hasil pemrosesan</p>
                </div>
              </div>
              <div class="table-responsive">
                <table>
                  <thead>
                    <tr>
                      <th>Waktu</th>
                      <th>Transaction ID</th>
                      <th>Billing</th>
                      <th>Signature</th>
                      <th>Hasil</th>
                      <th>HTTP</th>
                      <th>Pesan</th>
                    </tr>
                  </thead>
                  <tbody>${logsRows}</tbody>
                </table>
              </div>
            </div>`
          : ""
      }
    `;

    syncSimAmount();
    if (openBillings.length) {
      generateCurlSample();
    }

    document.getElementById("sim-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const btn = document.getElementById("sim-submit");
      btn.disabled = true;
      btn.textContent = "Mengirim Webhook...";
      try {
        const res = await AppCore.api("/api/webhook/simulate", {
          method: "POST",
          body: {
            billing_id: Number(document.getElementById("sim-billing").value),
            amount: Number(document.getElementById("sim-amount").value),
            payment_method: document.getElementById("sim-method").value,
            status: document.getElementById("sim-status").value,
            transaction_id: document.getElementById("sim-txid").value.trim() || null,
          },
        });
        window._lastWebhookPayload = res.payload_sent;
        AppCore.toast(res.message, "success");

        const receiptBtn = res.payment
          ? `<button type="button" class="btn btn-emerald btn-sm" onclick="AppCore.openReceiptModal(${res.payment.id})">Lihat Bukti Pembayaran (Receipt)</button>`
          : "";
        document.getElementById("sim-result-box").innerHTML = `
          <div class="alert alert-success">
            <div style="font-weight:700;margin-bottom:6px;">${AppCore.escapeHtml(res.message)}</div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:8px;">
              ${receiptBtn}
              <button type="button" class="btn btn-outline btn-sm" onclick="replayLastWebhook()">🔁 Uji Idempotency (Kirim Ulang Payload Sama)</button>
              <button type="button" class="btn btn-outline btn-sm" onclick="initSimulatorPage()">Segarkan Daftar Tagihan</button>
            </div>
          </div>
          <pre class="code-block">${AppCore.escapeHtml(JSON.stringify(res, null, 2))}</pre>
        `;
        document.getElementById("sim-replay-btn").style.display = "inline-flex";
      } catch (err) {
        AppCore.toast(err.message, "error");
        document.getElementById("sim-result-box").innerHTML = `<div class="alert alert-danger">${AppCore.escapeHtml(err.message)}</div>`;
      } finally {
        btn.disabled = false;
        btn.textContent = "⚡ Proses Pembayaran Simulasi";
      }
    });
  } catch (err) {
    renderError(err.message);
  }
}

function syncSimAmount() {
  const bId = document.getElementById("sim-billing")?.value;
  const b = (window._simBillingsMap || {})[bId];
  const amtEl = document.getElementById("sim-amount");
  if (b && amtEl) {
    amtEl.value = b.remaining_amount;
  }
}

async function generateCurlSample() {
  const bId = Number(document.getElementById("sim-billing")?.value || 0);
  const amt = Number(document.getElementById("sim-amount")?.value || 0);
  if (!bId || !amt) return;
  try {
    const res = await AppCore.api("/api/webhook/sample-curl", {
      method: "POST",
      body: {
        billing_id: bId,
        amount: amt,
        payment_method: document.getElementById("sim-method").value,
        status: document.getElementById("sim-status").value,
        transaction_id: document.getElementById("sim-txid").value.trim() || null,
      },
    });
    document.getElementById("curl-box").innerHTML = `
      <div style="margin-bottom:10px;font-size:12.5px;">
        <strong>Canonical HMAC Input:</strong> <code>${AppCore.escapeHtml(res.canonical_string)}</code>
      </div>
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
        <strong style="font-size:12.5px;">Perintah curl (Windows PowerShell)</strong>
        <button class="btn btn-outline btn-sm" onclick="AppCore.copyText(${JSON.stringify(res.curl_powershell)})">Copy PowerShell</button>
      </div>
      <pre class="code-block" style="margin-bottom:14px;">${AppCore.escapeHtml(res.curl_powershell)}</pre>

      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
        <strong style="font-size:12.5px;">Perintah curl (Bash / Linux / macOS)</strong>
        <button class="btn btn-outline btn-sm" onclick="AppCore.copyText(${JSON.stringify(res.curl_bash)})">Copy Bash</button>
      </div>
      <pre class="code-block">${AppCore.escapeHtml(res.curl_bash)}</pre>
    `;
  } catch (err) {
    AppCore.toast(err.message, "error");
  }
}

async function replayLastWebhook() {
  if (!window._lastWebhookPayload) return;
  try {
    const res = await AppCore.api("/payment/webhook", {
      method: "POST",
      body: window._lastWebhookPayload,
    });
    AppCore.toast(res.message, res.idempotent ? "warning" : "success");
    document.getElementById("sim-result-box").innerHTML = `
      <div class="alert alert-warning">
        <strong>Hasil Uji Idempotency (HTTP 200 OK):</strong> ${AppCore.escapeHtml(res.message)}
      </div>
      <pre class="code-block">${AppCore.escapeHtml(JSON.stringify(res, null, 2))}</pre>
    `;
  } catch (err) {
    AppCore.toast(err.message, "error");
  }
}

/* ============================================================================
 * 6. DASHBOARD MAHASISWA
 * ============================================================================ */
async function initStudentPortalPage() {
  const isAdmin = ctx().user.role === "admin";
  const urlParams = new URLSearchParams(window.location.search);
  let targetNim = isAdmin ? urlParams.get("nim") : ctx().user.student_nim;

  try {
    let selectorHtml = "";
    if (isAdmin) {
      const studentsRes = await AppCore.api("/api/students");
      if (!targetNim && studentsRes.items.length) {
        targetNim = studentsRes.items[0].nim;
      }
      const opts = studentsRes.items
        .map(
          (s) =>
            `<option value="${AppCore.escapeHtml(s.nim)}" ${s.nim === targetNim ? "selected" : ""}>
              ${AppCore.escapeHtml(s.nim)} — ${AppCore.escapeHtml(s.nama)} (${AppCore.escapeHtml(s.program_studi)})
            </option>`
        )
        .join("");
      selectorHtml = `
        <div class="card">
          <div class="card-body" style="display:flex;align-items:center;gap:12px;flex-wrap:wrap;padding:14px 20px;">
            <strong style="font-size:13.5px;">Pratinjau Portal Mahasiswa:</strong>
            <select id="portal-nim-select" class="form-select" style="max-width:420px;" onchange="window.location.href='/student-portal?nim=' + encodeURIComponent(this.value)">
              ${opts}
            </select>
          </div>
        </div>
      `;
    }

    const data = await AppCore.api(`/api/dashboard/student/${encodeURIComponent(targetNim)}`);
    const st = data.student;
    const sum = data.summary;
    const krs = data.krs_eligibility;

    const billRows = data.billings.length
      ? data.billings
          .map(
            (b) => `
          <tr>
            <td class="font-mono font-bold"><a href="/billings/${b.id}">${AppCore.escapeHtml(b.invoice_number)}</a></td>
            <td>${AppCore.escapeHtml(b.semester)}</td>
            <td class="text-right">${AppCore.formatRupiah(b.total)}</td>
            <td class="text-right" style="color:var(--emerald);">${AppCore.formatRupiah(b.amount_paid)}</td>
            <td class="text-right font-bold" style="color:${b.remaining_amount > 0 ? "var(--rose)" : "var(--text-muted)"};">${AppCore.formatRupiah(b.remaining_amount)}</td>
            <td>${AppCore.formatDate(b.due_date)}</td>
            <td>${AppCore.statusBadge(b.status)}</td>
            <td>
              ${b.remaining_amount > 0 ? `<a href="/simulator?billing_id=${b.id}" class="btn btn-primary btn-sm">Bayar</a>` : `<span class="text-muted">Selesai</span>`}
            </td>
          </tr>`
          )
          .join("")
      : `<tr><td colspan="8" class="empty-state">Belum ada tagihan SPP.</td></tr>`;

    const payRows = data.payments.length
      ? data.payments
          .map(
            (p) => `
          <tr>
            <td class="font-mono">${AppCore.escapeHtml(p.transaction_id)}</td>
            <td>${AppCore.formatDateTime(p.payment_date)}</td>
            <td>${AppCore.escapeHtml(p.payment_method)}</td>
            <td class="text-right font-bold" style="color:var(--emerald);">${AppCore.formatRupiah(p.amount)}</td>
            <td><button class="btn btn-outline btn-sm" onclick="AppCore.openReceiptModal(${p.id})">Lihat Receipt</button></td>
          </tr>`
          )
          .join("")
      : `<tr><td colspan="5" class="empty-state">Belum ada riwayat pembayaran.</td></tr>`;

    const reminderCards = data.reminders.length
      ? data.reminders
          .map(
            (r) => `
          <div class="reminder-card ${r.reminder_type === "before_due" ? "before_due" : "overdue"}">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:6px;">
              <strong>${AppCore.escapeHtml(r.subject)}</strong>
              ${AppCore.statusBadge(r.reminder_type)}
            </div>
            <div class="text-muted" style="font-size:12px;margin-bottom:8px;">${AppCore.formatDateTime(r.sent_at)} • ${AppCore.escapeHtml(r.channel)}</div>
            <pre style="margin:0;white-space:pre-wrap;font-family:inherit;font-size:12.5px;color:#334155;">${AppCore.escapeHtml(r.message)}</pre>
          </div>`
          )
          .join("")
      : `<div class="empty-state">Tidak ada reminder pembayaran aktif. Terima kasih!</div>`;

    rootEl().innerHTML = `
      ${selectorHtml}

      <div class="alert ${krs.eligible ? "alert-success" : "alert-danger"}" style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px;">
        <div>
          <strong>Status Pengisian KRS — ${AppCore.escapeHtml(st.nama)} (${AppCore.escapeHtml(st.nim)} • ${AppCore.escapeHtml(st.program_studi)}):</strong>
          <div>${AppCore.escapeHtml(krs.message)}</div>
        </div>
        <a href="/krs?nim=${encodeURIComponent(st.nim)}" class="btn ${krs.eligible ? "btn-emerald" : "btn-rose"} btn-sm">
          ${krs.eligible ? "Isi KRS Sekarang" : "Lihat Detail Blokir KRS"}
        </a>
      </div>

      <div class="kpi-grid">
        <div class="kpi-card">
          <div class="kpi-label">Total Tagihan SPP</div>
          <div class="kpi-value">${AppCore.formatRupiah(sum.total_billed)}</div>
          <div class="kpi-sub">${sum.paid_count} lunas • ${sum.unpaid_count} belum lunas</div>
        </div>
        <div class="kpi-card emerald">
          <div class="kpi-label">Total Sudah Dibayar</div>
          <div class="kpi-value" style="color:var(--emerald);">${AppCore.formatRupiah(sum.total_paid)}</div>
          <div class="kpi-sub">${data.payments.length} transaksi tercatat</div>
        </div>
        <div class="kpi-card rose">
          <div class="kpi-label">Sisa Tagihan / Tunggakan</div>
          <div class="kpi-value" style="color:${sum.total_remaining > 0 ? "var(--rose)" : "var(--emerald)"};">${AppCore.formatRupiah(sum.total_remaining)}</div>
          <div class="kpi-sub">${sum.overdue_count} tagihan melewati jatuh tempo</div>
        </div>
        <div class="kpi-card amber">
          <div class="kpi-label">Notifikasi Reminder</div>
          <div class="kpi-value">${data.reminders.length}</div>
          <div class="kpi-sub">Pengingat otomatis dari sistem</div>
        </div>
      </div>

      <div class="card">
        <div class="card-header"><h2 class="card-title">Daftar Tagihan SPP</h2></div>
        <div class="table-responsive">
          <table>
            <thead>
              <tr>
                <th>No. Tagihan</th>
                <th>Semester</th>
                <th class="text-right">Total</th>
                <th class="text-right">Dibayar</th>
                <th class="text-right">Sisa</th>
                <th>Jatuh Tempo</th>
                <th>Status</th>
                <th>Aksi</th>
              </tr>
            </thead>
            <tbody>${billRows}</tbody>
          </table>
        </div>
      </div>

      <div class="grid-2">
        <div class="card">
          <div class="card-header"><h2 class="card-title">Riwayat Pembayaran &amp; Bukti</h2></div>
          <div class="table-responsive">
            <table>
              <thead>
                <tr>
                  <th>Transaksi</th>
                  <th>Tanggal</th>
                  <th>Metode</th>
                  <th class="text-right">Jumlah</th>
                  <th>Receipt</th>
                </tr>
              </thead>
              <tbody>${payRows}</tbody>
            </table>
          </div>
        </div>

        <div class="card">
          <div class="card-header"><h2 class="card-title">Inbox Reminder Pembayaran</h2></div>
          <div class="card-body">${reminderCards}</div>
        </div>
      </div>
    `;
  } catch (err) {
    renderError(err.message);
  }
}

/* ============================================================================
 * 7. REMINDER PEMBAYARAN, KONFIGURASI DENDA & APSCHEDULER
 * ============================================================================ */
async function initRemindersPage() {
  try {
    const [remRes, jobsRes, penCfg] = await Promise.all([
      AppCore.api("/api/reminders"),
      AppCore.api("/api/scheduler/jobs"),
      AppCore.api("/api/settings/penalty"),
    ]);

    const jobsRows = (jobsRes.jobs || [])
      .map(
        (j) => `
      <tr>
        <td class="font-mono font-bold">${AppCore.escapeHtml(j.id)}</td>
        <td>${AppCore.escapeHtml(j.name)}</td>
        <td class="font-mono" style="font-size:11.5px;">${AppCore.escapeHtml(j.trigger)}</td>
        <td>${AppCore.formatDateTime(j.next_run_time)}</td>
        <td style="font-size:12px;">${j.last_run ? AppCore.escapeHtml(j.last_run.summary) : "<span class='text-muted'>Belum dijalankan manual</span>"}</td>
        <td><button class="btn btn-primary btn-sm" onclick="triggerJobFromDash('${j.id}')">Jalankan Sekarang</button></td>
      </tr>`
      )
      .join("");

    window._remindersCache = remRes.items;

    rootEl().innerHTML = `
      <div class="card">
        <div class="card-header">
          <div>
            <h2 class="card-title">Scheduled Jobs (APScheduler)</h2>
            <p class="card-subtitle">Job otomatis awal semester, evaluasi denda harian, dan reminder pembayaran otomatis</p>
          </div>
          <button class="btn btn-primary btn-sm" onclick="runRemindersNow()">🔔 Jalankan Reminder Sekarang</button>
        </div>
        <div class="table-responsive">
          <table>
            <thead>
              <tr>
                <th>Job ID</th>
                <th>Deskripsi</th>
                <th>Trigger Cron</th>
                <th>Jadwal Berikutnya</th>
                <th>Eksekusi Terakhir</th>
                <th>Aksi</th>
              </tr>
            </thead>
            <tbody>${jobsRows || '<tr><td colspan="6" class="empty-state">Scheduler nonaktif.</td></tr>'}</tbody>
          </table>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <div>
            <h2 class="card-title">Konfigurasi Denda Keterlambatan (Late Payment Penalty)</h2>
            <p class="card-subtitle">${AppCore.escapeHtml(penCfg.assumption_note)}</p>
          </div>
        </div>
        <div class="card-body">
          <form id="penalty-cfg-form" class="form-grid" style="align-items:end;">
            <div class="form-group" style="margin-bottom:0;">
              <label class="form-label">Mode Perhitungan Denda</label>
              <select id="pen-mode" class="form-select">
                <option value="percentage_per_month" ${penCfg.penalty_mode === "percentage_per_month" ? "selected" : ""}>Persentase per 30 Hari (%)</option>
                <option value="fixed_per_month" ${penCfg.penalty_mode === "fixed_per_month" ? "selected" : ""}>Nominal Tetap per 30 Hari (Rp)</option>
              </select>
            </div>
            <div class="form-group" style="margin-bottom:0;">
              <label class="form-label">Persentase Denda (% / 30 hari)</label>
              <input id="pen-rate" type="number" step="0.5" min="0" max="50" class="form-control" value="${penCfg.penalty_rate_percent}" />
            </div>
            <div class="form-group" style="margin-bottom:0;">
              <label class="form-label">Nominal Tetap (Rp / 30 hari)</label>
              <input id="pen-fixed" type="number" min="0" step="10000" class="form-control" value="${penCfg.penalty_fixed_amount}" />
            </div>
            <div class="form-group" style="margin-bottom:0;">
              <label class="form-label">Plafon Maksimal (% tagihan pokok)</label>
              <input id="pen-max" type="number" step="1" min="0" max="100" class="form-control" value="${penCfg.penalty_max_percent}" />
            </div>
            <div style="display:flex;gap:8px;">
              <button type="submit" class="btn btn-primary">Simpan Kebijakan</button>
              <button type="button" class="btn btn-outline" onclick="runPenaltiesAction(initRemindersPage)">Terapkan Denda</button>
            </div>
          </form>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <div>
            <h2 class="card-title">Log Riwayat Reminder Otomatis</h2>
            <p class="card-subtitle">Disimpan permanen untuk mencegah pengiriman reminder duplikat berulang</p>
          </div>
          <select id="rem-type-filter" class="form-select" style="width:220px;" onchange="renderRemindersTable()">
            <option value="">Semua Kategori Reminder</option>
            <option value="before_due">Sebelum Jatuh Tempo (H-3)</option>
            <option value="overdue">Overdue (1–60 Hari)</option>
            <option value="overdue_2_months">Tunggakan &gt; 2 Bulan (&gt;60 Hari)</option>
          </select>
        </div>
        <div class="table-responsive">
          <table>
            <thead>
              <tr>
                <th>Waktu Kirim</th>
                <th>Mahasiswa</th>
                <th>Tagihan</th>
                <th>Kategori</th>
                <th>Channel / Status</th>
                <th>Subjek</th>
                <th>Pesan</th>
              </tr>
            </thead>
            <tbody id="reminders-tbody"></tbody>
          </table>
        </div>
      </div>
    `;

    renderRemindersTable();

    document.getElementById("penalty-cfg-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        await AppCore.api("/api/settings/penalty", {
          method: "PUT",
          body: {
            penalty_mode: document.getElementById("pen-mode").value,
            penalty_rate_percent: Number(document.getElementById("pen-rate").value),
            penalty_fixed_amount: Number(document.getElementById("pen-fixed").value),
            penalty_max_percent: Number(document.getElementById("pen-max").value),
          },
        });
        AppCore.toast("Kebijakan denda keterlambatan berhasil diperbarui.", "success");
        initRemindersPage();
      } catch (err) {
        AppCore.toast(err.message, "error");
      }
    });
  } catch (err) {
    renderError(err.message);
  }
}

function renderRemindersTable() {
  const fType = document.getElementById("rem-type-filter")?.value || "";
  const items = (window._remindersCache || []).filter((r) => !fType || r.reminder_type === fType);
  const tbody = document.getElementById("reminders-tbody");
  if (!tbody) return;
  if (!items.length) {
    tbody.innerHTML = `<tr><td colspan="7" class="empty-state">Belum ada log reminder pada kategori ini.</td></tr>`;
    return;
  }
  tbody.innerHTML = items
    .map(
      (r, idx) => `
    <tr>
      <td>${AppCore.formatDateTime(r.sent_at)}</td>
      <td>
        <div class="font-bold">${AppCore.escapeHtml(r.student_name || r.nim)}</div>
        <div class="font-mono text-muted">${AppCore.escapeHtml(r.nim)}</div>
      </td>
      <td class="font-mono"><a href="/billings/${r.billing_id}">${AppCore.escapeHtml(r.invoice_number || "#" + r.billing_id)}</a></td>
      <td>${AppCore.statusBadge(r.reminder_type)}</td>
      <td><span class="badge badge-neutral">${AppCore.escapeHtml(r.channel)}</span></td>
      <td style="font-size:13px;">${AppCore.escapeHtml(r.subject)}</td>
      <td><button class="btn btn-outline btn-sm" onclick="viewReminderDetail(${idx})">Lihat Email</button></td>
    </tr>`
    )
    .join("");
  window._filteredReminders = items;
}

function viewReminderDetail(idx) {
  const r = (window._filteredReminders || [])[idx];
  if (!r) return;
  openModal(
    `Preview Email Reminder (${r.reminder_type})`,
    `
      <div style="margin-bottom:12px;font-size:13px;">
        <div><strong>Kepada:</strong> ${AppCore.escapeHtml(r.recipient_email)}</div>
        <div><strong>Subjek:</strong> ${AppCore.escapeHtml(r.subject)}</div>
        <div><strong>Waktu:</strong> ${AppCore.formatDateTime(r.sent_at)}</div>
      </div>
      <div class="receipt-box">${AppCore.escapeHtml(r.message)}</div>
    `,
    `<button class="btn btn-outline" onclick="closeModal()">Tutup</button>`
  );
}

async function runRemindersNow() {
  try {
    const res = await AppCore.api("/api/reminders/run", { method: "POST" });
    AppCore.toast(
      `Reminder diproses: ${res.sent_count} terkirim baru, ${res.skipped_duplicate_count} duplikat dilewati.`,
      "success"
    );
    if (ctx().activePage === "reminders") initRemindersPage();
  } catch (err) {
    AppCore.toast(err.message, "error");
  }
}

/* ============================================================================
 * 8. AI FINANCIAL REPORT
 * ============================================================================ */
async function initAiReportPage() {
  const currentMonth = new Date().toISOString().slice(0, 7);
  rootEl().innerHTML = `
    <div class="card">
      <div class="card-header">
        <div>
          <h2 class="card-title">AI Financial Report &amp; Analisis Pembayaran</h2>
          <p class="card-subtitle">Analisis data aktual database atau unggah CSV (kolom: <code>nim, jumlah, tanggal, status</code>) menjadi laporan JSON terstruktur</p>
        </div>
        <a href="/api/ai-report/export-csv" class="btn btn-outline btn-sm">⬇ Download CSV Aktual</a>
      </div>
      <div class="card-body">
        <div class="tabs">
          <button class="tab-btn active" id="tab-db-btn" onclick="switchReportTab('db')">1. Dari Database Aktual</button>
          <button class="tab-btn" id="tab-csv-btn" onclick="switchReportTab('csv')">2. Upload / Paste CSV</button>
        </div>

        <div id="tab-db-panel">
          <div style="display:flex;gap:12px;align-items:flex-end;flex-wrap:wrap;">
            <div class="form-group" style="margin-bottom:0;">
              <label class="form-label">Bulan Referensi (YYYY-MM)</label>
              <input id="ai-ref-month" type="month" class="form-control" value="${currentMonth}" />
            </div>
            <button class="btn btn-primary" onclick="loadAiReportFromDb()">🤖 Generate Laporan Keuangan</button>
          </div>
        </div>

        <div id="tab-csv-panel" style="display:none;">
          <div class="form-grid" style="margin-bottom:12px;">
            <div class="form-group" style="margin-bottom:0;">
              <label class="form-label">Upload File CSV (nim,jumlah,tanggal,status)</label>
              <input id="ai-csv-file" type="file" accept=".csv,text/csv" class="form-control" />
            </div>
            <div class="form-group" style="margin-bottom:0;">
              <label class="form-label">Bulan Referensi (YYYY-MM)</label>
              <input id="ai-csv-month" type="month" class="form-control" value="${currentMonth}" />
            </div>
          </div>
          <div class="form-group">
            <div style="display:flex;justify-content:space-between;align-items:center;">
              <label class="form-label">Atau Tempel Data CSV Langsung</label>
              <button type="button" class="btn btn-outline btn-sm" onclick="fillSampleCsv()">Muat Contoh CSV</button>
            </div>
            <textarea id="ai-csv-text" class="form-textarea" placeholder="nim,jumlah,tanggal,status&#10;2301001,5000000,2026-11-10,paid&#10;2301002,5000000,2026-08-01,overdue"></textarea>
          </div>
          <div style="display:flex;gap:10px;flex-wrap:wrap;">
            <button class="btn btn-primary" onclick="runAiReportFromCsv()">🤖 Analisis Data CSV</button>
          </div>
        </div>
      </div>
    </div>

    <div id="ai-report-output">
      <div class="loading-state"><div class="spinner"></div><div>Menyusun AI Financial Report dari database aktual...</div></div>
    </div>
  `;

  await loadAiReportFromDb();
}

function switchReportTab(tab) {
  document.getElementById("tab-db-btn").classList.toggle("active", tab === "db");
  document.getElementById("tab-csv-btn").classList.toggle("active", tab === "csv");
  document.getElementById("tab-db-panel").style.display = tab === "db" ? "block" : "none";
  document.getElementById("tab-csv-panel").style.display = tab === "csv" ? "block" : "none";
}

function fillSampleCsv() {
  const currMonth = new Date().toISOString().slice(0, 7);
  document.getElementById("ai-csv-text").value = [
    "nim,jumlah,tanggal,status",
    `2301001,5000000,${currMonth}-05,paid`,
    `2302001,4000000,${currMonth}-08,paid`,
    `2301005,5000000,${currMonth}-12,paid`,
    `2301003,2500000,${currMonth}-15,partial`,
    "2301002,5000000,2026-07-15,overdue",
    "2301004,4000000,2026-07-20,overdue",
    "2302003,4000000,2026-08-01,overdue",
    `2301006,5000000,${currMonth}-28,unpaid`,
  ].join("\n");
}

async function loadAiReportFromDb() {
  const month = document.getElementById("ai-ref-month")?.value || "";
  const out = document.getElementById("ai-report-output");
  out.innerHTML = `<div class="loading-state"><div class="spinner"></div><div>Menganalisis data transaksi...</div></div>`;
  try {
    const q = month ? `?reference_month=${encodeURIComponent(month)}` : "";
    const report = await AppCore.api(`/api/ai-report${q}`);
    renderAiReportView(report);
  } catch (err) {
    out.innerHTML = `<div class="alert alert-danger">${AppCore.escapeHtml(err.message)}</div>`;
  }
}

async function runAiReportFromCsv() {
  const fileInput = document.getElementById("ai-csv-file");
  const csvText = document.getElementById("ai-csv-text").value.trim();
  const refMonth = document.getElementById("ai-csv-month").value || "";
  const out = document.getElementById("ai-report-output");
  out.innerHTML = `<div class="loading-state"><div class="spinner"></div><div>Menganalisis data CSV...</div></div>`;

  try {
    let report;
    if (fileInput.files && fileInput.files.length > 0) {
      const fd = new FormData();
      fd.append("file", fileInput.files[0]);
      if (refMonth) fd.append("reference_month", refMonth);
      report = await AppCore.api("/api/ai-report/upload", { method: "POST", body: fd });
    } else {
      report = await AppCore.api("/api/ai-report/csv", {
        method: "POST",
        body: { csv_content: csvText, reference_month: refMonth || null },
      });
    }
    renderAiReportView(report);
    AppCore.toast("Analisis AI Financial Report dari CSV selesai.", "success");
  } catch (err) {
    out.innerHTML = `<div class="alert alert-danger">${AppCore.escapeHtml(err.message)}</div>`;
    AppCore.toast(err.message, "error");
  }
}

function renderAiReportView(r) {
  const out = document.getElementById("ai-report-output");
  if (r.is_empty) {
    out.innerHTML = `<div class="alert alert-warning">${AppCore.escapeHtml(r.message)}</div>`;
    return;
  }

  const debtorsRows = (r.top_debtors || []).length
    ? r.top_debtors
        .map(
          (d, i) => `
        <tr>
          <td>#${i + 1}</td>
          <td class="font-mono font-bold">${AppCore.escapeHtml(d.nim)}</td>
          <td>${AppCore.escapeHtml(d.student_name)}</td>
          <td>${AppCore.escapeHtml(d.program_studi)}</td>
          <td class="text-right font-bold" style="color:var(--rose);">${AppCore.formatRupiah(d.total_arrears)}</td>
          <td>${d.max_days_overdue > 0 ? `<span class="badge badge-overdue">${d.max_days_overdue} hari</span>` : `<span class="badge badge-unpaid">Belum jatuh tempo</span>`}</td>
        </tr>`
        )
        .join("")
    : `<tr><td colspan="6" class="empty-state">Tidak ada mahasiswa menunggak!</td></tr>`;

  const insightsList = (r.insights || []).map((i) => `<li style="margin-bottom:8px;">${AppCore.escapeHtml(i)}</li>`).join("");
  const recsList = (r.recommendations || []).map((i) => `<li style="margin-bottom:8px;font-weight:600;color:#1e3a8a;">${AppCore.escapeHtml(i)}</li>`).join("");
  const jsonString = JSON.stringify(r, null, 2);

  out.innerHTML = `
    <div class="kpi-grid">
      <div class="kpi-card emerald">
        <div class="kpi-label">Total Revenue Bulan Ini (${AppCore.escapeHtml(r.period)})</div>
        <div class="kpi-value" style="color:var(--emerald);">${AppCore.formatRupiah(r.total_revenue)}</div>
        <div class="kpi-sub">Total Kumulatif: ${AppCore.formatRupiah(r.total_revenue_all_time)}</div>
      </div>
      <div class="kpi-card indigo">
        <div class="kpi-label">Collection Rate</div>
        <div class="kpi-value">${r.collection_rate}%</div>
        <div class="kpi-sub">${r.paid_student_rate}% mahasiswa sudah membayar</div>
      </div>
      <div class="kpi-card rose">
        <div class="kpi-label">Total Tunggakan</div>
        <div class="kpi-value" style="color:var(--rose);">${AppCore.formatRupiah(r.total_outstanding)}</div>
        <div class="kpi-sub">Dari total tagihan ${AppCore.formatRupiah(r.total_billed)}</div>
      </div>
      <div class="kpi-card amber">
        <div class="kpi-label">Tunggakan &gt; 2 Bulan</div>
        <div class="kpi-value">${r.overdue_more_than_2_months_count} Mahasiswa</div>
        <div class="kpi-sub">Engine: ${AppCore.escapeHtml(r.engine)}</div>
      </div>
    </div>

    <div class="grid-2">
      <div class="card">
        <div class="card-header"><h2 class="card-title">Insight Finansial Faktual</h2></div>
        <div class="card-body">
          <div class="alert alert-info" style="font-weight:600;">${AppCore.escapeHtml(r.summary_text)}</div>
          <ul style="padding-left:20px;margin:0;font-size:13.5px;">${insightsList}</ul>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <h2 class="card-title">Rekomendasi Tindak Lanjut</h2>
          <button class="btn btn-primary btn-sm" onclick="runRemindersNow()">🔔 Kirim Reminder Sekarang</button>
        </div>
        <div class="card-body">
          <ul style="padding-left:20px;margin:0;font-size:13.5px;">${recsList}</ul>
        </div>
      </div>
    </div>

    <div class="card">
      <div class="card-header">
        <h2 class="card-title">Top 10 Mahasiswa dengan Tunggakan Terbesar</h2>
      </div>
      <div class="table-responsive">
        <table>
          <thead>
            <tr>
              <th>#</th>
              <th>NIM</th>
              <th>Nama Mahasiswa</th>
              <th>Prodi</th>
              <th class="text-right">Total Tunggakan</th>
              <th>Keterlambatan Maks.</th>
            </tr>
          </thead>
          <tbody>${debtorsRows}</tbody>
        </table>
      </div>
    </div>

    <div class="card">
      <div class="card-header">
        <div>
          <h2 class="card-title">JSON Output (Format Dashboard Frontend)</h2>
          <p class="card-subtitle">Sumber data: ${AppCore.escapeHtml(r.source)} • Dihasilkan ${AppCore.formatDateTime(r.generated_at)}</p>
        </div>
        <button class="btn btn-outline btn-sm" onclick="AppCore.copyText(${JSON.stringify(jsonString)})">Salin JSON</button>
      </div>
      <div class="card-body">
        <pre class="code-block">${AppCore.escapeHtml(jsonString)}</pre>
      </div>
    </div>
  `;
}

/* ============================================================================
 * 9. KRS ELIGIBILITY & BLOCKING
 * ============================================================================ */
async function initKrsPage() {
  const isAdmin = ctx().user.role === "admin";
  const urlParams = new URLSearchParams(window.location.search);
  const initialNim = isAdmin ? urlParams.get("nim") || "2301002" : ctx().user.student_nim;

  const sampleCourses = [
    { code: "IF301", name: "Pemrograman Berorientasi Objek", sks: 3 },
    { code: "IF302", name: "Basis Data Lanjut", sks: 3 },
    { code: "IF303", name: "Rekayasa Perangkat Lunak", sks: 3 },
    { code: "IF304", name: "Sistem Informasi Keuangan", sks: 3 },
    { code: "IF305", name: "Kecerdasan Buatan Terapan", sks: 3 },
  ];

  try {
    const [eligRes, subRes] = await Promise.all([
      AppCore.api("/api/krs/eligibility"),
      AppCore.api("/api/krs/submissions"),
    ]);

    const eligRows = eligRes.items
      .map(
        (item) => `
      <tr>
        <td class="font-mono font-bold">${AppCore.escapeHtml(item.nim)}</td>
        <td>${AppCore.escapeHtml(item.student_name)}</td>
        <td>${AppCore.escapeHtml(item.program_studi)}</td>
        <td class="text-right" style="color:${item.total_arrears > 0 ? "var(--rose)" : "var(--emerald)"};font-weight:700;">${AppCore.formatRupiah(item.total_arrears)}</td>
        <td>${item.eligible ? '<span class="badge badge-eligible">Eligible (Bisa KRS)</span>' : '<span class="badge badge-blocked">Terblokir</span>'}</td>
        <td style="font-size:12.5px;">${AppCore.escapeHtml(item.message)}</td>
        <td><button class="btn btn-outline btn-sm" onclick="selectKrsNim('${AppCore.escapeHtml(item.nim)}')">Uji KRS</button></td>
      </tr>`
      )
      .join("");

    const coursesHtml = sampleCourses
      .map(
        (c, idx) => `
      <label class="course-item">
        <div style="display:flex;align-items:center;gap:10px;">
          <input type="checkbox" class="krs-course-cb" value="${idx}" ${idx < 3 ? "checked" : ""} />
          <div>
            <strong>${AppCore.escapeHtml(c.code)} — ${AppCore.escapeHtml(c.name)}</strong>
          </div>
        </div>
        <span class="badge badge-neutral">${c.sks} SKS</span>
      </label>`
      )
      .join("");

    const subRows = subRes.items.length
      ? subRes.items
          .map(
            (s) => `
          <tr>
            <td class="font-mono font-bold">${AppCore.escapeHtml(s.nim)}</td>
            <td>${AppCore.escapeHtml(s.semester)}</td>
            <td>${s.courses.map((c) => c.code).join(", ")}</td>
            <td><strong>${s.total_sks} SKS</strong></td>
            <td><span class="badge badge-paid">${AppCore.escapeHtml(s.status)}</span></td>
            <td>${AppCore.formatDateTime(s.submitted_at)}</td>
          </tr>`
          )
          .join("")
      : `<tr><td colspan="6" class="empty-state">Belum ada KRS yang diajukan.</td></tr>`;

    window._krsSampleCourses = sampleCourses;

    rootEl().innerHTML = `
      <div class="grid-2">
        <div class="card">
          <div class="card-header">
            <div>
              <h2 class="card-title">Cek Kelayakan KRS (API Akademik)</h2>
              <p class="card-subtitle">Endpoint <code>GET /api/krs/eligibility/{nim}</code></p>
            </div>
          </div>
          <div class="card-body">
            <div style="display:flex;gap:10px;margin-bottom:16px;">
              <input id="krs-check-nim" class="form-control" value="${AppCore.escapeHtml(initialNim || "")}" placeholder="Masukkan NIM (misal 2301001 atau 2301002)" ${isAdmin ? "" : "readonly"} />
              <button class="btn btn-primary" onclick="runKrsEligibilityCheck()">Cek Status</button>
            </div>
            <div id="krs-check-result"></div>
          </div>
        </div>

        <div class="card">
          <div class="card-header">
            <div>
              <h2 class="card-title">Simulasi Pengisian KRS Semester 2026-1</h2>
              <p class="card-subtitle">Mahasiswa menunggak SPP akan diblokir otomatis oleh sistem</p>
            </div>
          </div>
          <div class="card-body">
            <div class="form-group">
              <label class="form-label">NIM Mahasiswa</label>
              <input id="krs-submit-nim" class="form-control" value="${AppCore.escapeHtml(initialNim || "")}" ${isAdmin ? "" : "readonly"} />
            </div>
            <div style="margin-bottom:14px;">
              <div class="form-label" style="margin-bottom:8px;">Pilih Mata Kuliah:</div>
              ${coursesHtml}
            </div>
            <button class="btn btn-emerald" style="width:100%;" onclick="submitKrsSimulation()">Ajukan Pengisian KRS</button>
            <div id="krs-submit-feedback" style="margin-top:14px;"></div>
          </div>
        </div>
      </div>

      <div class="card">
        <div class="card-header"><h2 class="card-title">Status Kelayakan KRS Seluruh Mahasiswa</h2></div>
        <div class="table-responsive">
          <table>
            <thead>
              <tr>
                <th>NIM</th>
                <th>Nama</th>
                <th>Prodi</th>
                <th class="text-right">Total Tunggakan</th>
                <th>Status KRS</th>
                <th>Keterangan</th>
                <th>Aksi</th>
              </tr>
            </thead>
            <tbody>${eligRows}</tbody>
          </table>
        </div>
      </div>

      <div class="card">
        <div class="card-header"><h2 class="card-title">Riwayat Pengisian KRS Berhasil</h2></div>
        <div class="table-responsive">
          <table>
            <thead>
              <tr>
                <th>NIM</th>
                <th>Semester</th>
                <th>Mata Kuliah</th>
                <th>Total SKS</th>
                <th>Status</th>
                <th>Waktu Submit</th>
              </tr>
            </thead>
            <tbody>${subRows}</tbody>
          </table>
        </div>
      </div>
    `;

    if (initialNim) {
      await runKrsEligibilityCheck();
    }
  } catch (err) {
    renderError(err.message);
  }
}

function selectKrsNim(nim) {
  document.getElementById("krs-check-nim").value = nim;
  document.getElementById("krs-submit-nim").value = nim;
  document.getElementById("krs-submit-feedback").innerHTML = "";
  runKrsEligibilityCheck();
  window.scrollTo({ top: 0, behavior: "smooth" });
}

async function runKrsEligibilityCheck() {
  const nim = document.getElementById("krs-check-nim")?.value.trim();
  const box = document.getElementById("krs-check-result");
  if (!nim || !box) return;
  document.getElementById("krs-submit-nim").value = nim;
  try {
    const res = await AppCore.api(`/api/krs/eligibility/${encodeURIComponent(nim)}`);
    box.innerHTML = `
      <div class="alert ${res.eligible ? "alert-success" : "alert-danger"}">
        <strong>${res.eligible ? "✅ ELIGIBLE" : "⛔ KRS DIBLOKIR"} — ${AppCore.escapeHtml(res.student_name)} (${AppCore.escapeHtml(res.nim)})</strong>
        <div style="margin-top:4px;">${AppCore.escapeHtml(res.message)}</div>
        ${res.total_arrears > 0 ? `<div style="margin-top:4px;">Total Tunggakan: <strong>${AppCore.formatRupiah(res.total_arrears)}</strong> (${res.unpaid_count} tagihan belum lunas)</div>` : ""}
      </div>
      <pre class="code-block">${AppCore.escapeHtml(JSON.stringify({ eligible: res.eligible, message: res.message, total_arrears: res.total_arrears, overdue_count: res.overdue_count }, null, 2))}</pre>
    `;
  } catch (err) {
    box.innerHTML = `<div class="alert alert-danger">${AppCore.escapeHtml(err.message)}</div>`;
  }
}

async function submitKrsSimulation() {
  const nim = document.getElementById("krs-submit-nim").value.trim();
  const checked = Array.from(document.querySelectorAll(".krs-course-cb:checked")).map(
    (cb) => window._krsSampleCourses[Number(cb.value)]
  );
  const fb = document.getElementById("krs-submit-feedback");
  try {
    const res = await AppCore.api("/api/krs/submit", {
      method: "POST",
      body: { nim, semester: "2026-1", courses: checked },
    });
    AppCore.toast(res.message, "success");
    fb.innerHTML = `<div class="alert alert-success"><strong>Berhasil!</strong> ${AppCore.escapeHtml(res.message)} (${res.submission.total_sks} SKS)</div>`;
    setTimeout(initKrsPage, 900);
  } catch (err) {
    AppCore.toast(err.message, "error");
    fb.innerHTML = `<div class="alert alert-danger"><strong>Pengisian KRS Ditolak (HTTP ${err.status || 403}):</strong> ${AppCore.escapeHtml(err.message)}</div>`;
  }
}

/* ============================================================================
 * ROUTER INIT
 * ============================================================================ */
document.addEventListener("DOMContentLoaded", () => {
  const page = ctx().activePage;
  const routes = {
    dashboard: initDashboardPage,
    billings: initBillingsPage,
    "billing-detail": initBillingDetailPage,
    payments: initPaymentsPage,
    simulator: initSimulatorPage,
    "student-portal": initStudentPortalPage,
    reminders: initRemindersPage,
    "ai-report": initAiReportPage,
    krs: initKrsPage,
  };
  const handler = routes[page];
  if (handler) handler();
});
