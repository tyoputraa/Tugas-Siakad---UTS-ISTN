/* ============================================================================
 * Sistem Presensi Mahasiswa Berbasis QR Code — Frontend Controller
 * Seluruh data diambil real-time dari backend FastAPI.
 * ============================================================================ */

const state = {
  currentPage: "dashboard",
  schedules: [],
  courses: [],
  students: [],
  activeSession: null,
  countdownTimer: null,
  allStudentReportRows: [],
  html5QrScanner: null,
};

const PAGE_META = {
  dashboard: [
    "Dashboard Dosen",
    "Ringkasan presensi real-time, sesi aktif, dan pemantauan risiko kehadiran",
  ],
  schedules: [
    "Daftar Jadwal Kuliah",
    "Kelola jadwal perkuliahan, status berlangsung hari ini, dan geofence ruangan",
  ],
  "qr-generator": [
    "Generate QR Code",
    "Buat QR Code JWT HS256 (valid 15 menit) dengan token unik anti-replay",
  ],
  "student-scan": [
    "Scan QR Mahasiswa",
    "Lakukan presensi via kamera QR atau input token manual + geolokasi opsional",
  ],
  "student-history": [
    "Riwayat Presensi Mahasiswa",
    "Lihat persentase kehadiran per mata kuliah dan riwayat scan mahasiswa",
  ],
  reports: [
    "Laporan Presensi",
    "Laporan per mata kuliah (<75% warning) dan per mahasiswa",
  ],
  "export-excel": [
    "Export Excel",
    "Unduh laporan presensi terformat rapi (.xlsx) sesuai mata kuliah pilihan",
  ],
  "ai-insights": [
    "AI Attendance Insights",
    "Analisis pola ketidakhadiran (hari & jam), early warning, dan rekomendasi tindakan",
  ],
};

// ---------------- Utility Helpers ----------------

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function formatDateTime(isoString) {
  if (!isoString) return "-";
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return isoString;
  return date.toLocaleString("id-ID", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
}

function statusBadge(status) {
  const s = String(status || "").toLowerCase();
  if (s === "hadir") return '<span class="badge badge-success">HADIR</span>';
  if (s === "terlambat") return '<span class="badge badge-warning">TERLAMBAT</span>';
  if (s === "tidak_hadir") return '<span class="badge badge-danger">TIDAK HADIR</span>';
  if (s === "ditolak") return '<span class="badge badge-danger">DITOLAK</span>';
  return `<span class="badge badge-neutral">${escapeHtml(status)}</span>`;
}

function showToast(message, type = "info") {
  const container = document.getElementById("toastContainer");
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = message;
  container.appendChild(el);
  setTimeout(() => {
    el.remove();
  }, 4000);
}

async function apiFetch(url, options = {}) {
  const response = await fetch(url, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  const contentType = response.headers.get("content-type") || "";
  const body = contentType.includes("application/json") ? await response.json() : null;
  if (!response.ok) {
    const err = new Error(body?.message || `HTTP Error ${response.status}`);
    err.status = response.status;
    err.payload = body;
    throw err;
  }
  return body;
}

// ---------------- Navigation ----------------

function navigateTo(pageId) {
  if (!PAGE_META[pageId]) return;
  state.currentPage = pageId;

  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.page === pageId);
  });
  document.querySelectorAll(".page-section").forEach((sec) => {
    sec.classList.toggle("active", sec.id === `page-${pageId}`);
  });

  const [title, subtitle] = PAGE_META[pageId];
  document.getElementById("pageTitle").textContent = title;
  document.getElementById("pageSubtitle").textContent = subtitle;

  closeMobileSidebar();

  // Muat data segar sesuai halaman yang dibuka
  if (pageId === "dashboard") loadDashboard();
  else if (pageId === "schedules") loadSchedulesTable();
  else if (pageId === "qr-generator") refreshQrGeneratorView();
  else if (pageId === "student-history") loadStudentHistory();
  else if (pageId === "reports") loadReportsPage();
  else if (pageId === "export-excel") loadExportPreview();
  else if (pageId === "ai-insights") loadAiInsights();
}

function openMobileSidebar() {
  document.getElementById("sidebar").classList.add("open");
  document.getElementById("sidebarBackdrop").classList.add("open");
}

function closeMobileSidebar() {
  document.getElementById("sidebar").classList.remove("open");
  document.getElementById("sidebarBackdrop").classList.remove("open");
}

// ---------------- Master Data Bootstrap ----------------

async function loadMasterData() {
  const [schRes, crsRes, stuRes] = await Promise.all([
    apiFetch("/api/schedules"),
    apiFetch("/api/courses"),
    apiFetch("/api/students"),
  ]);
  state.schedules = schRes.schedules || [];
  state.courses = crsRes.courses || [];
  state.students = stuRes.students || [];

  populateScheduleDropdowns();
  populateCourseDropdowns();
  populateStudentDropdowns();
}

function populateScheduleDropdowns() {
  const qrSelect = document.getElementById("qrScheduleSelect");
  const ctxSelect = document.getElementById("scanScheduleContext");

  const prevQr = qrSelect.value;
  qrSelect.innerHTML = state.schedules
    .map((s) => {
      const todayTag = s.is_today ? " [HARI INI]" : ` [${s.day_name}]`;
      return `<option value="${s.id}">${escapeHtml(s.course_code)} - ${escapeHtml(s.course_name)} (${escapeHtml(s.class_name)}, ${escapeHtml(s.time_range)})${todayTag}</option>`;
    })
    .join("");

  if (prevQr && state.schedules.some((s) => String(s.id) === prevQr)) {
    qrSelect.value = prevQr;
  } else {
    const firstToday = state.schedules.find((s) => s.is_today);
    if (firstToday) qrSelect.value = String(firstToday.id);
  }
  updateNonTodayNotice();

  ctxSelect.innerHTML =
    '<option value="">Otomatis mengikuti token QR</option>' +
    state.schedules
      .map(
        (s) =>
          `<option value="${s.id}">${escapeHtml(s.course_code)} - ${escapeHtml(s.course_name)} (${escapeHtml(s.day_name)})</option>`
      )
      .join("");
}

function populateCourseDropdowns() {
  const courseOptionsAll =
    '<option value="">Semua Mata Kuliah</option>' +
    state.courses
      .map((c) => `<option value="${c.id}">${escapeHtml(c.code)} - ${escapeHtml(c.name)}</option>`)
      .join("");

  const courseOptionsOnly = state.courses
    .map((c) => `<option value="${c.id}">${escapeHtml(c.code)} - ${escapeHtml(c.name)}</option>`)
    .join("");

  const reportCourse = document.getElementById("reportCourseFilter");
  const prevReport = reportCourse.value;
  reportCourse.innerHTML = courseOptionsOnly;
  if (prevReport) reportCourse.value = prevReport;

  const exportSelect = document.getElementById("exportCourseSelect");
  const prevExport = exportSelect.value;
  exportSelect.innerHTML = courseOptionsAll;
  if (prevExport) exportSelect.value = prevExport;

  const aiCourse = document.getElementById("aiCourseFilter");
  const prevAi = aiCourse.value;
  aiCourse.innerHTML = courseOptionsAll;
  if (prevAi) aiCourse.value = prevAi;
}

function populateStudentDropdowns() {
  const quickPick = document.getElementById("scanStudentQuickPick");
  quickPick.innerHTML =
    '<option value="">-- Pilih mahasiswa atau ketik NIM manual --</option>' +
    state.students
      .map((s) => {
        const codes = s.enrolled_courses.map((c) => c.course_code).join(", ");
        return `<option value="${escapeHtml(s.nim)}">${escapeHtml(s.nim)} - ${escapeHtml(s.name)} (MK: ${escapeHtml(codes)})</option>`;
      })
      .join("");

  const historySelect = document.getElementById("historyStudentSelect");
  const prevHist = historySelect.value;
  historySelect.innerHTML = state.students
    .map((s) => `<option value="${escapeHtml(s.nim)}">${escapeHtml(s.nim)} - ${escapeHtml(s.name)}</option>`)
    .join("");
  if (prevHist) historySelect.value = prevHist;
}

// ---------------- 1. Dashboard Dosen ----------------

async function loadDashboard() {
  try {
    const data = await apiFetch("/api/dashboard");
    document.getElementById("serverClockBadge").textContent = `${data.today_day_name}, ${data.server_time_wib}`;

    const k = data.kpis;
    document.getElementById("dashboardKpis").innerHTML = `
      <div class="kpi-card primary">
        <div class="kpi-label">Total Mahasiswa Aktif</div>
        <div class="kpi-value">${k.total_students}</div>
        <div class="kpi-sub">${k.total_courses} Mata Kuliah • ${k.total_lecturers} Dosen</div>
      </div>
      <div class="kpi-card success">
        <div class="kpi-label">Rata-rata Kehadiran</div>
        <div class="kpi-value">${k.overall_attendance_percentage.toFixed(1)}%</div>
        <div class="kpi-sub">Total ${k.total_sessions} sesi pertemuan tercatat</div>
      </div>
      <div class="kpi-card warning">
        <div class="kpi-label">Jadwal Hari Ini (${escapeHtml(data.today_day_name)})</div>
        <div class="kpi-value">${k.today_schedule_count}</div>
        <div class="kpi-sub">${k.active_qr_sessions} sesi QR sedang aktif</div>
      </div>
      <div class="kpi-card danger">
        <div class="kpi-label">Mahasiswa Berisiko (&lt;75%)</div>
        <div class="kpi-value">${k.at_risk_students_count}</div>
        <div class="kpi-sub">Memerlukan early warning & tindak lanjut</div>
      </div>
    `;

    const todayWrap = document.getElementById("dashboardTodaySchedules");
    if (!data.today_schedules.length) {
      todayWrap.innerHTML = '<p class="muted">Tidak ada jadwal kuliah pada hari ini.</p>';
    } else {
      todayWrap.innerHTML = data.today_schedules
        .map(
          (s) => `
          <div class="list-item">
            <div>
              <strong>${escapeHtml(s.course_code)} — ${escapeHtml(s.course_name)}</strong>
              <div class="muted small">${escapeHtml(s.lecturer_name)} • ${escapeHtml(s.time_range)} • ${escapeHtml(s.room)}</div>
            </div>
            <button class="btn btn-sm btn-primary" onclick="openQrForSchedule(${s.id})">Generate QR</button>
          </div>
        `
        )
        .join("");
    }

    const barsWrap = document.getElementById("dashboardCourseBars");
    barsWrap.innerHTML = data.course_overview
      .map((c) => {
        const pct = c.average_attendance_percentage;
        const fillClass = pct < 75 ? "danger" : pct < 85 ? "warn" : "";
        return `
          <div>
            <div class="bar-row-head">
              <span><strong>${escapeHtml(c.course_code)}</strong> ${escapeHtml(c.course_name)}</span>
              <span><strong>${pct.toFixed(1)}%</strong> (${c.below_threshold_count} mhs &lt;75%)</span>
            </div>
            <div class="progress-track">
              <div class="progress-fill ${fillClass}" style="width: ${Math.min(100, pct)}%"></div>
            </div>
          </div>
        `;
      })
      .join("");

    const liveWrap = document.getElementById("dashboardLiveSessions");
    if (!data.live_sessions.length) {
      liveWrap.innerHTML = '<p class="muted">Belum ada sesi QR yang aktif saat ini. Klik "+ Generate QR Baru" untuk memulai sesi.</p>';
    } else {
      liveWrap.innerHTML = data.live_sessions
        .map(
          (ls) => `
          <div class="list-item">
            <div>
              <strong>${escapeHtml(ls.course_code)} — Pertemuan ${ls.meeting_number}</strong>
              <div class="muted small mono">${escapeHtml(ls.session_identifier)} • Exp: ${formatDateTime(ls.expires_at)}</div>
            </div>
            <button class="btn btn-sm btn-outline" onclick="openQrForSchedule(${ls.schedule_id})">Buka QR</button>
          </div>
        `
        )
        .join("");
    }

    const logsBody = document.getElementById("dashboardAuditLogs");
    if (!data.recent_audit_logs.length) {
      logsBody.innerHTML = '<tr><td colspan="4" class="muted">Belum ada catatan scan.</td></tr>';
    } else {
      logsBody.innerHTML = data.recent_audit_logs
        .map(
          (log) => `
          <tr>
            <td class="small">${formatDateTime(log.created_at)}</td>
            <td class="mono">${escapeHtml(log.nim)}</td>
            <td>${statusBadge(log.outcome_status)}</td>
            <td class="small">${escapeHtml(log.message)}</td>
          </tr>
        `
        )
        .join("");
    }
  } catch (err) {
    showToast(`Gagal memuat dashboard: ${err.message}`, "error");
  }
}

// ---------------- 2. Daftar Jadwal Kuliah ----------------

async function loadSchedulesTable() {
  const dayVal = document.getElementById("scheduleDayFilter").value;
  const onlyToday = document.getElementById("scheduleOnlyToday").checked;

  const params = new URLSearchParams();
  if (dayVal !== "") params.set("day_of_week", dayVal);
  if (onlyToday) params.set("only_today", "true");

  try {
    const data = await apiFetch(`/api/schedules?${params.toString()}`);
    const tbody = document.getElementById("schedulesTableBody");
    if (!data.schedules.length) {
      tbody.innerHTML = '<tr><td colspan="7" class="muted">Tidak ada jadwal yang sesuai filter.</td></tr>';
      return;
    }

    tbody.innerHTML = data.schedules
      .map(
        (s) => `
        <tr>
          <td>
            <strong>${escapeHtml(s.course_code)} — ${escapeHtml(s.course_name)}</strong>
            <div class="muted small">${escapeHtml(s.class_name)} • ${s.sks} SKS</div>
          </td>
          <td>${escapeHtml(s.lecturer_name)}</td>
          <td>
            <strong>${escapeHtml(s.day_name)}</strong>
            <div class="muted small">${escapeHtml(s.time_range)} WIB</div>
          </td>
          <td>
            ${escapeHtml(s.room)}
            <div class="muted small">Radius GPS: ${s.geofence_radius_meters}m</div>
          </td>
          <td>${s.enrolled_count} mahasiswa</td>
          <td>
            ${
              s.is_today
                ? '<span class="badge badge-success">Berlangsung Hari Ini</span>'
                : `<span class="badge badge-neutral">Hari ${escapeHtml(s.day_name)}</span>`
            }
          </td>
          <td>
            <button class="btn btn-sm btn-primary" onclick="openQrForSchedule(${s.id})">Generate QR</button>
          </td>
        </tr>
      `
      )
      .join("");
  } catch (err) {
    showToast(`Gagal memuat jadwal: ${err.message}`, "error");
  }
}

window.openQrForSchedule = function openQrForSchedule(scheduleId) {
  navigateTo("qr-generator");
  const select = document.getElementById("qrScheduleSelect");
  select.value = String(scheduleId);
  updateNonTodayNotice();
};

// ---------------- 3. Generate QR Code ----------------

function updateNonTodayNotice() {
  const selectedId = Number(document.getElementById("qrScheduleSelect").value);
  const sch = state.schedules.find((s) => s.id === selectedId);
  const notice = document.getElementById("qrNonTodayNotice");
  notice.classList.toggle("hidden", !sch || sch.is_today);
}

async function refreshQrGeneratorView() {
  updateNonTodayNotice();
  if (state.activeSession) {
    renderActiveSession(state.activeSession);
    loadSessionAttendees(state.activeSession.session_identifier);
  }
}

async function generateOrRotateQr(rotateExisting = false) {
  const scheduleId = Number(document.getElementById("qrScheduleSelect").value);
  const validMinutes = Number(document.getElementById("qrValidMinutes").value) || 15;
  const meetingRaw = document.getElementById("qrMeetingNumber").value;
  const topic = document.getElementById("qrTopic").value.trim() || "Pertemuan Reguler";

  const btn = rotateExisting ? document.getElementById("btnRotateQR") : document.getElementById("btnGenerateQR");
  btn.disabled = true;
  const oldLabel = btn.textContent;
  btn.textContent = "Memproses...";

  try {
    const res = await apiFetch("/api/attendance/qr/generate", {
      method: "POST",
      body: JSON.stringify({
        schedule_id: scheduleId,
        valid_minutes: validMinutes,
        meeting_number: meetingRaw ? Number(meetingRaw) : null,
        topic,
        rotate_existing: rotateExisting,
      }),
    });

    state.activeSession = res.session;
    renderActiveSession(res.session);
    await loadSessionAttendees(res.session.session_identifier);
    showToast(res.message, "success");
  } catch (err) {
    showToast(`Gagal membuat QR Code: ${err.message}`, "error");
  } finally {
    btn.disabled = false;
    btn.textContent = oldLabel;
  }
}

function renderActiveSession(sess) {
  document.getElementById("qrPlaceholder").classList.add("hidden");
  document.getElementById("qrActiveContainer").classList.remove("hidden");
  document.getElementById("qrAttendeesCard").classList.remove("hidden");
  document.getElementById("btnRotateQR").disabled = false;

  document.getElementById("qrMetaSubtitle").textContent =
    `${sess.course_code} - ${sess.course_name} (Pertemuan ${sess.meeting_number})`;

  // Gambar QR dimuat langsung dari endpoint wajib GET /attendance/qr/{schedule_id}
  const img = document.getElementById("qrImageElement");
  img.src = `${sess.qr_image_url}&_ts=${Date.now()}`;

  document.getElementById("qrTokenInput").value = sess.token;

  document.getElementById("qrMetaDetails").innerHTML = `
    <div class="meta-item"><span>Session Identifier</span><strong class="mono">${escapeHtml(sess.session_identifier)}</strong></div>
    <div class="meta-item"><span>Jadwal & Ruangan</span><strong>${escapeHtml(sess.day_name)}, ${escapeHtml(sess.time_range)} • ${escapeHtml(sess.room)}</strong></div>
    <div class="meta-item"><span>Sesi Dimulai (Acuan Hadir/Terlambat)</span><strong>${formatDateTime(sess.session_started_at)}</strong></div>
    <div class="meta-item"><span>QR Berlaku Hingga</span><strong>${formatDateTime(sess.expires_at)}</strong></div>
  `;

  startCountdownTimer(sess);
}

function startCountdownTimer(sess) {
  if (state.countdownTimer) clearInterval(state.countdownTimer);

  const expiresMs = new Date(sess.expires_at).getTime();
  const totalSec = Math.max(1, sess.valid_minutes * 60);

  const tick = () => {
    const diffSec = Math.max(0, Math.floor((expiresMs - Date.now()) / 1000));
    const mins = String(Math.floor(diffSec / 60)).padStart(2, "0");
    const secs = String(diffSec % 60).padStart(2, "0");

    const textEl = document.getElementById("qrCountdownText");
    const barEl = document.getElementById("qrCountdownBar");
    const badgeEl = document.getElementById("qrStatusBadge");

    textEl.textContent = `${mins}:${secs}`;
    const pct = Math.max(0, Math.min(100, (diffSec / totalSec) * 100));
    barEl.style.width = `${pct}%`;

    if (diffSec <= 0) {
      textEl.classList.add("expired");
      barEl.className = "progress-fill danger";
      badgeEl.className = "badge badge-danger";
      badgeEl.textContent = "QR Kedaluwarsa";
      clearInterval(state.countdownTimer);
    } else if (diffSec <= 180) {
      textEl.classList.remove("expired");
      barEl.className = "progress-fill warn";
      badgeEl.className = "badge badge-warning";
      badgeEl.textContent = "Segera Kedaluwarsa";
    } else {
      textEl.classList.remove("expired");
      barEl.className = "progress-fill";
      badgeEl.className = "badge badge-success";
      badgeEl.textContent = "QR Aktif";
    }
  };

  tick();
  state.countdownTimer = setInterval(tick, 1000);
}

async function loadSessionAttendees(sessionIdentifier) {
  try {
    const data = await apiFetch(`/api/sessions/${encodeURIComponent(sessionIdentifier)}/attendees`);
    document.getElementById("qrAttendeesSummary").textContent =
      `Hadir: ${data.hadir_count} • Terlambat: ${data.terlambat_count} • Belum Scan: ${data.not_yet_scanned} (Total Terdaftar: ${data.enrolled_total})`;

    const tbody = document.getElementById("qrAttendeesBody");
    if (!data.attendees.length) {
      tbody.innerHTML = '<tr><td colspan="5" class="muted">Belum ada mahasiswa yang melakukan presensi pada sesi ini.</td></tr>';
      return;
    }

    tbody.innerHTML = data.attendees
      .map(
        (a) => `
        <tr>
          <td class="mono">${escapeHtml(a.nim)}</td>
          <td><strong>${escapeHtml(a.student_name)}</strong></td>
          <td class="small">${formatDateTime(a.scanned_at)}</td>
          <td>${statusBadge(a.status)}</td>
          <td class="small">${
            a.distance_meters != null
              ? `${a.distance_meters}m (${escapeHtml(a.geolocation_status)})`
              : escapeHtml(a.geolocation_status)
          }</td>
        </tr>
      `
      )
      .join("");
  } catch (err) {
    showToast(`Gagal memuat peserta sesi: ${err.message}`, "error");
  }
}

// ---------------- 4. Scan QR Mahasiswa ----------------

async function startCameraScanner() {
  const readerEl = document.getElementById("qrCameraReader");
  const hintEl = document.getElementById("cameraHint");

  if (typeof window.Html5Qrcode === "undefined") {
    hintEl.textContent = "Library kamera QR sedang offline/tidak tersedia. Gunakan input token manual di bawah.";
    showToast("Kamera QR tidak tersedia offline; gunakan input token manual.", "warning");
    return;
  }

  readerEl.classList.remove("hidden");
  document.getElementById("btnStartCamera").classList.add("hidden");
  document.getElementById("btnStopCamera").classList.remove("hidden");

  try {
    state.html5QrScanner = new window.Html5Qrcode("qrCameraReader");
    await state.html5QrScanner.start(
      { facingMode: "environment" },
      { fps: 10, qrbox: { width: 230, height: 230 } },
      (decodedText) => {
        document.getElementById("scanTokenInput").value = decodedText;
        showToast("QR Code berhasil dipindai! Token otomatis terisi.", "success");
        stopCameraScanner();
      },
      () => {}
    );
  } catch (err) {
    hintEl.textContent = `Kamera tidak dapat diakses (${err.message || err}). Gunakan input token manual di bawah.`;
    showToast("Kamera tidak tersedia; gunakan alternatif input token.", "warning");
    stopCameraScanner();
  }
}

async function stopCameraScanner() {
  if (state.html5QrScanner) {
    try {
      await state.html5QrScanner.stop();
      state.html5QrScanner.clear();
    } catch (_) {}
    state.html5QrScanner = null;
  }
  document.getElementById("qrCameraReader").classList.add("hidden");
  document.getElementById("btnStartCamera").classList.remove("hidden");
  document.getElementById("btnStopCamera").classList.add("hidden");
}

function detectBrowserGeolocation() {
  const statusEl = document.getElementById("geoStatusText");
  if (!navigator.geolocation) {
    statusEl.textContent = "Browser tidak mendukung Geolocation API. Presensi tetap bisa dilanjutkan tanpa GPS.";
    return;
  }
  statusEl.textContent = "Meminta izin lokasi dari browser...";
  navigator.geolocation.getCurrentPosition(
    (pos) => {
      document.getElementById("scanUseGeo").checked = true;
      document.getElementById("geoFields").classList.remove("hidden");
      document.getElementById("scanLatInput").value = pos.coords.latitude.toFixed(6);
      document.getElementById("scanLngInput").value = pos.coords.longitude.toFixed(6);
      statusEl.textContent = `Lokasi terdeteksi (${pos.coords.latitude.toFixed(5)}, ${pos.coords.longitude.toFixed(5)}).`;
      showToast("Lokasi browser berhasil diperoleh.", "success");
    },
    (err) => {
      statusEl.textContent = `Izin lokasi tidak diberikan (${err.message}). Presensi tetap dapat dilakukan tanpa GPS.`;
      showToast("Izin lokasi ditolak; presensi tetap berjalan tanpa GPS.", "warning");
    },
    { timeout: 8000 }
  );
}

async function submitAttendanceScan(event) {
  event.preventDefault();
  const btn = document.getElementById("btnSubmitScan");
  btn.disabled = true;
  btn.textContent = "Memvalidasi Presensi...";

  const nim = document.getElementById("scanNimInput").value.trim();
  const token = document.getElementById("scanTokenInput").value.trim();
  const ctxSchedule = document.getElementById("scanScheduleContext").value;
  const useGeo = document.getElementById("scanUseGeo").checked;

  const payload = { token, nim };
  if (ctxSchedule) payload.schedule_id = Number(ctxSchedule);
  if (useGeo) {
    const lat = parseFloat(document.getElementById("scanLatInput").value);
    const lng = parseFloat(document.getElementById("scanLngInput").value);
    if (!Number.isNaN(lat) && !Number.isNaN(lng)) {
      payload.latitude = lat;
      payload.longitude = lng;
    }
  }

  const resultBox = document.getElementById("scanResultBox");

  try {
    const res = await apiFetch("/attendance/scan", {
      method: "POST",
      body: JSON.stringify(payload),
    });

    const d = res.data;
    const statusCls = res.status === "terlambat" ? "terlambat" : "hadir";
    resultBox.className = `scan-result-card ${statusCls}`;
    resultBox.innerHTML = `
      <div class="label-between">
        <h3>${res.status === "terlambat" ? "Presensi Tercatat (Terlambat)" : "Presensi Berhasil Dicatat"}</h3>
        ${statusBadge(res.status)}
      </div>
      <p>${escapeHtml(res.message)}</p>
      <div class="meta-grid" style="margin-top:12px;">
        <div class="meta-item"><span>Mahasiswa</span><strong>${escapeHtml(d.nim)} — ${escapeHtml(d.student_name)}</strong></div>
        <div class="meta-item"><span>Mata Kuliah</span><strong>${escapeHtml(d.course_code)} — ${escapeHtml(d.course_name)}</strong></div>
        <div class="meta-item"><span>Pertemuan / Sesi</span><strong class="mono">P${d.meeting_number} (${escapeHtml(d.session_identifier)})</strong></div>
        <div class="meta-item"><span>Waktu Scan</span><strong>${formatDateTime(d.scanned_at)} (+${d.elapsed_minutes} mnt)</strong></div>
        <div class="meta-item"><span>Geolokasi</span><strong>${escapeHtml(d.geolocation_status)}${d.distance_meters != null ? ` (${d.distance_meters} m)` : ""}</strong></div>
        <div class="meta-item"><span>ID Presensi</span><strong>#${d.attendance_id}</strong></div>
      </div>
    `;
    showToast(res.message, "success");

    if (state.activeSession && state.activeSession.session_identifier === d.session_identifier) {
      loadSessionAttendees(d.session_identifier);
    }
  } catch (err) {
    const body = err.payload || {};
    resultBox.className = "scan-result-card ditolak";
    resultBox.innerHTML = `
      <div class="label-between">
        <h3>Presensi Ditolak</h3>
        ${statusBadge("ditolak")}
      </div>
      <p><strong>${escapeHtml(body.message || err.message)}</strong></p>
      <div class="muted small mono" style="margin-top:8px;">
        Kode Error: ${escapeHtml(body.error_code || `HTTP_${err.status || 400}`)}
      </div>
    `;
    showToast(body.message || err.message, "error");
  } finally {
    btn.disabled = false;
    btn.textContent = "Kirim Presensi Sekarang";
  }
}

// ---------------- 5. Riwayat Presensi Mahasiswa ----------------

async function loadStudentHistory() {
  const nim = document.getElementById("historyStudentSelect").value;
  if (!nim) return;

  try {
    const data = await apiFetch(`/api/students/${encodeURIComponent(nim)}/history`);
    const s = data.student;

    const banner = document.getElementById("historyStudentBanner");
    banner.classList.remove("hidden");
    banner.innerHTML = `
      <div>
        <div style="font-size:1.1rem;font-weight:700;">${escapeHtml(s.name)}</div>
        <div style="opacity:0.9;font-size:0.86rem;">NIM: ${escapeHtml(s.nim)} • ${escapeHtml(s.program_studi)} • Angkatan ${s.angkatan}</div>
      </div>
      <div style="text-align:right;">
        <div style="font-size:0.78rem;opacity:0.85;">Total Catatan Presensi</div>
        <div style="font-size:1.4rem;font-weight:800;">${data.total_records}</div>
      </div>
    `;

    const cardsWrap = document.getElementById("historyCourseCards");
    cardsWrap.innerHTML = (data.course_summary || [])
      .map(
        (c) => `
        <div class="mini-course-card ${c.is_warning ? "warn" : ""}">
          <div class="label-between">
            <strong>${escapeHtml(c.course_code)}</strong>
            ${
              c.is_warning
                ? '<span class="badge badge-danger">&lt;75% WARNING</span>'
                : '<span class="badge badge-success">AMAN</span>'
            }
          </div>
          <div class="small" style="margin:4px 0 8px;">${escapeHtml(c.course_name)}</div>
          <div style="font-size:1.35rem;font-weight:800;">${c.attendance_percentage.toFixed(1)}%</div>
          <div class="muted small">Hadir: ${c.hadir_count} • Terlambat: ${c.terlambat_count} • Absen: ${c.tidak_hadir_count} (${c.total_meetings} pertemuan)</div>
        </div>
      `
      )
      .join("");

    const tbody = document.getElementById("historyTableBody");
    if (!data.history.length) {
      tbody.innerHTML = '<tr><td colspan="6" class="muted">Belum ada catatan presensi.</td></tr>';
      return;
    }

    tbody.innerHTML = data.history
      .map(
        (h) => `
        <tr>
          <td class="small">${escapeHtml(h.session_date)} (${escapeHtml(h.day_name)})</td>
          <td><strong>${escapeHtml(h.course_code)}</strong> — ${escapeHtml(h.course_name)}</td>
          <td>P${h.meeting_number} <div class="muted small">${escapeHtml(h.topic)}</div></td>
          <td class="small">${formatDateTime(h.scanned_at)}</td>
          <td>${statusBadge(h.status)}</td>
          <td class="small"><span class="mono">${escapeHtml(h.session_identifier)}</span><div>${escapeHtml(h.notes || "-")}</div></td>
        </tr>
      `
      )
      .join("");
  } catch (err) {
    showToast(`Gagal memuat riwayat mahasiswa: ${err.message}`, "error");
  }
}

// ---------------- 6. Laporan Presensi ----------------

async function loadReportsPage() {
  await Promise.all([loadCourseReport(), loadStudentReportsTable()]);
}

async function loadCourseReport() {
  const courseId = document.getElementById("reportCourseFilter").value;
  if (!courseId) return;

  try {
    const rep = await apiFetch(`/api/reports/courses/${courseId}`);
    document.getElementById("courseReportSummary").innerHTML = `
      <div class="kpi-mini"><div class="label">Mata Kuliah</div><div class="val" style="font-size:1rem;">${escapeHtml(rep.course_code)} — ${escapeHtml(rep.course_name)}</div></div>
      <div class="kpi-mini"><div class="label">Total Pertemuan</div><div class="val">${rep.total_meetings}</div></div>
      <div class="kpi-mini"><div class="label">Rata-rata Kehadiran</div><div class="val">${rep.average_attendance_percentage.toFixed(1)}%</div></div>
      <div class="kpi-mini"><div class="label">Mahasiswa &lt; 75%</div><div class="val" style="color:${rep.below_threshold_count > 0 ? "#dc2626" : "#059669"}">${rep.below_threshold_count} / ${rep.total_students}</div></div>
    `;

    const warnPanel = document.getElementById("courseWarningPanel");
    const warnList = document.getElementById("courseWarningList");
    if (rep.below_threshold_students.length) {
      warnPanel.classList.remove("hidden");
      warnList.innerHTML = rep.below_threshold_students
        .map(
          (s) =>
            `<li><strong>${escapeHtml(s.student_name)} (${escapeHtml(s.nim)})</strong> — Kehadiran <strong>${s.attendance_percentage.toFixed(1)}%</strong> (${s.attended_count}/${s.total_meetings} pertemuan, tidak hadir ${s.tidak_hadir_count}x)</li>`
        )
        .join("");
    } else {
      warnPanel.classList.add("hidden");
      warnList.innerHTML = "";
    }

    document.getElementById("courseReportTableBody").innerHTML = rep.students
      .map(
        (s) => `
        <tr class="${s.is_warning ? "row-warning" : ""}">
          <td class="mono">${escapeHtml(s.nim)}</td>
          <td><strong>${escapeHtml(s.student_name)}</strong></td>
          <td>${s.total_meetings}</td>
          <td>${s.hadir_count}</td>
          <td>${s.terlambat_count}</td>
          <td>${s.tidak_hadir_count}</td>
          <td><strong>${s.attended_count}</strong></td>
          <td><strong>${s.attendance_percentage.toFixed(1)}%</strong></td>
          <td>${
            s.is_warning
              ? '<span class="badge badge-danger">WARNING &lt;75%</span>'
              : '<span class="badge badge-success">MEMENUHI</span>'
          }</td>
        </tr>
      `
      )
      .join("");
  } catch (err) {
    showToast(`Gagal memuat laporan mata kuliah: ${err.message}`, "error");
  }
}

async function loadStudentReportsTable() {
  try {
    const res = await apiFetch("/api/reports/students");
    state.allStudentReportRows = res.records || [];
    renderStudentReportsTable();
  } catch (err) {
    showToast(`Gagal memuat laporan per mahasiswa: ${err.message}`, "error");
  }
}

function renderStudentReportsTable() {
  const query = (document.getElementById("reportNimSearch").value || "").trim().toLowerCase();
  const filtered = state.allStudentReportRows.filter(
    (r) =>
      !query ||
      r.nim.toLowerCase().includes(query) ||
      r.student_name.toLowerCase().includes(query) ||
      r.course_code.toLowerCase().includes(query) ||
      r.course_name.toLowerCase().includes(query)
  );

  const tbody = document.getElementById("studentReportTableBody");
  if (!filtered.length) {
    tbody.innerHTML = '<tr><td colspan="9" class="muted">Tidak ada data yang cocok.</td></tr>';
    return;
  }

  tbody.innerHTML = filtered
    .map(
      (r) => `
      <tr class="${r.is_warning ? "row-warning" : ""}">
        <td class="mono">${escapeHtml(r.nim)}</td>
        <td><strong>${escapeHtml(r.student_name)}</strong></td>
        <td>${escapeHtml(r.course_code)} — ${escapeHtml(r.course_name)}</td>
        <td>${r.total_meetings}</td>
        <td>${r.hadir_count}</td>
        <td>${r.terlambat_count}</td>
        <td>${r.tidak_hadir_count}</td>
        <td><strong>${r.attendance_percentage.toFixed(1)}%</strong></td>
        <td>${
          r.is_warning
            ? '<span class="badge badge-danger">WARNING &lt;75%</span>'
            : '<span class="badge badge-success">MEMENUHI</span>'
        }</td>
      </tr>
    `
    )
    .join("");
}

// ---------------- 7. Export Excel ----------------

async function loadExportPreview() {
  const courseId = document.getElementById("exportCourseSelect").value;
  const query = courseId ? `?course_id=${courseId}` : "";
  try {
    const res = await apiFetch(`/api/reports/students${query}`);
    document.getElementById("exportPreviewSubtitle").textContent =
      `Menampilkan ${res.total_rows} baris laporan (${res.warning_count} status warning <75%) yang siap diekspor ke Excel.`;

    document.getElementById("exportPreviewBody").innerHTML = res.records
      .slice(0, 20)
      .map(
        (r) => `
        <tr class="${r.is_warning ? "row-warning" : ""}">
          <td class="mono">${escapeHtml(r.nim)}</td>
          <td>${escapeHtml(r.student_name)}</td>
          <td>${escapeHtml(r.course_code)}</td>
          <td>${r.hadir_count} / ${r.terlambat_count} / ${r.tidak_hadir_count}</td>
          <td><strong>${r.attendance_percentage.toFixed(1)}%</strong></td>
        </tr>
      `
      )
      .join("");
  } catch (err) {
    showToast(`Gagal memuat pratinjau Excel: ${err.message}`, "error");
  }
}

function triggerExcelDownload(courseId) {
  const url = courseId ? `/api/reports/export/excel?course_id=${courseId}` : "/api/reports/export/excel";
  window.location.href = url;
  showToast("Mengunduh file Laporan Presensi (.xlsx)...", "success");
}

// ---------------- 8. AI Attendance Insights ----------------

async function loadAiInsights() {
  const courseId = document.getElementById("aiCourseFilter").value;
  const query = courseId ? `?course_id=${courseId}` : "";
  try {
    const data = await apiFetch(`/api/insights${query}`);
    renderAiInsights(data);
  } catch (err) {
    showToast(`Gagal menjalankan AI Attendance Insights: ${err.message}`, "error");
  }
}

function renderAiInsights(data) {
  const modeLabel =
    data.analysis_mode === "ai_enhanced"
      ? '<span class="badge badge-info">Mode: AI Enhanced + Statistik Aktual</span>'
      : data.analysis_mode === "insufficient_data"
      ? '<span class="badge badge-warning">Data Belum Cukup untuk Analisis</span>'
      : '<span class="badge badge-success">Mode: Statistical & Rule-Based Engine (Data Aktual)</span>';

  document.getElementById("aiModeBar").innerHTML = `
    ${modeLabel}
    <span class="muted small">Sumber: ${escapeHtml(data.source || "actual")}</span>
  `;

  const s = data.summary || {};
  document.getElementById("aiSummaryKpis").innerHTML = `
    <div class="kpi-mini"><div class="label">Catatan Dianalisis</div><div class="val">${s.total_records ?? 0}</div></div>
    <div class="kpi-mini"><div class="label">Mahasiswa Dianalisis</div><div class="val">${s.total_students ?? 0}</div></div>
    <div class="kpi-mini"><div class="label">Kehadiran Keseluruhan</div><div class="val">${Number(s.overall_attendance_percentage || 0).toFixed(1)}%</div></div>
    <div class="kpi-mini"><div class="label">Mahasiswa Berisiko (&lt;75%)</div><div class="val" style="color:${(s.risk_student_count || 0) > 0 ? "#dc2626" : "#059669"}">${s.risk_student_count ?? 0}</div></div>
  `;

  const renderBullet = (id, items, emptyText) => {
    const el = document.getElementById(id);
    if (!items || !items.length) {
      el.innerHTML = `<li class="muted">${escapeHtml(emptyText)}</li>`;
      return;
    }
    el.innerHTML = items.map((item) => `<li>${escapeHtml(item)}</li>`).join("");
  };

  renderBullet("aiWarningsList", data.warnings, "Tidak ada peringatan risiko pada cakupan data ini.");
  renderBullet("aiActionsList", data.actions, "Belum ada rekomendasi tindakan tambahan.");
  renderBullet("aiInsightsList", data.insights, data.message || "Belum ada insight.");

  const patternsWrap = document.getElementById("aiPatternsList");
  if (!data.attendance_patterns || !data.attendance_patterns.length) {
    patternsWrap.innerHTML = '<p class="muted">Tidak ditemukan pola ketidakhadiran signifikan pada data ini.</p>';
  } else {
    patternsWrap.innerHTML = data.attendance_patterns
      .map(
        (p) => `
        <div class="list-item">
          <div>
            <span class="badge badge-warning">${escapeHtml(p.type)}</span>
            <div style="margin-top:4px;font-size:0.86rem;">${escapeHtml(p.description)}</div>
          </div>
          <strong>${Number(p.absence_rate || 0).toFixed(1)}%</strong>
        </div>
      `
      )
      .join("");
  }

  const riskBody = document.getElementById("aiRiskStudentsBody");
  if (!data.risk_students || !data.risk_students.length) {
    riskBody.innerHTML = '<tr><td colspan="7" class="muted">Tidak ada mahasiswa berisiko (&lt;75%).</td></tr>';
  } else {
    riskBody.innerHTML = data.risk_students
      .map((rs) => {
        const mkList = (rs.risky_courses || [])
          .map((c) => `${c.course_code} (${c.attendance_percentage.toFixed(0)}%)`)
          .join(", ");
        const lvlBadge =
          rs.risk_level === "kritis"
            ? '<span class="badge badge-danger">KRITIS</span>'
            : '<span class="badge badge-warning">PERINGATAN</span>';
        return `
          <tr class="row-warning">
            <td class="mono">${escapeHtml(rs.nim)}</td>
            <td><strong>${escapeHtml(rs.student_name)}</strong></td>
            <td>${rs.overall_attendance_percentage.toFixed(1)}%</td>
            <td><strong>${rs.lowest_course_percentage.toFixed(1)}%</strong></td>
            <td>${rs.absent_count}x</td>
            <td>${lvlBadge}</td>
            <td class="small">${escapeHtml(mkList || "-")}</td>
          </tr>
        `;
      })
      .join("");
  }

  document.getElementById("aiRawJsonOutput").textContent = JSON.stringify(
    {
      sufficient_data: data.sufficient_data,
      analysis_mode: data.analysis_mode,
      insights: data.insights,
      warnings: data.warnings,
      risk_students: data.risk_students,
      attendance_patterns: data.attendance_patterns,
      actions: data.actions,
    },
    null,
    2
  );
}

// ---------------- Event Bindings & Init ----------------

function bindEvents() {
  // Navigasi sidebar & quick buttons
  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.addEventListener("click", () => navigateTo(btn.dataset.page));
  });
  document.querySelectorAll("[data-goto]").forEach((btn) => {
    btn.addEventListener("click", () => navigateTo(btn.dataset.goto));
  });

  document.getElementById("btnOpenSidebar").addEventListener("click", openMobileSidebar);
  document.getElementById("btnCloseSidebar").addEventListener("click", closeMobileSidebar);
  document.getElementById("sidebarBackdrop").addEventListener("click", closeMobileSidebar);

  document.getElementById("btnGlobalRefresh").addEventListener("click", async () => {
    await loadMasterData();
    navigateTo(state.currentPage);
    showToast("Data berhasil diperbarui.", "success");
  });

  // Jadwal filters
  document.getElementById("scheduleDayFilter").addEventListener("change", loadSchedulesTable);
  document.getElementById("scheduleOnlyToday").addEventListener("change", loadSchedulesTable);

  // QR Generator
  document.getElementById("qrScheduleSelect").addEventListener("change", updateNonTodayNotice);
  document.getElementById("qrGenerateForm").addEventListener("submit", (e) => {
    e.preventDefault();
    generateOrRotateQr(false);
  });
  document.getElementById("btnRotateQR").addEventListener("click", () => generateOrRotateQr(true));

  document.getElementById("btnCopyToken").addEventListener("click", async () => {
    const token = document.getElementById("qrTokenInput").value;
    if (!token) return;
    try {
      await navigator.clipboard.writeText(token);
      showToast("Token JWT disalin ke clipboard.", "success");
    } catch (_) {
      document.getElementById("qrTokenInput").select();
      document.execCommand("copy");
      showToast("Token JWT disalin.", "success");
    }
  });

  document.getElementById("btnTestScanToken").addEventListener("click", () => {
    if (!state.activeSession) return;
    document.getElementById("scanTokenInput").value = state.activeSession.token;
    navigateTo("student-scan");
    showToast("Token QR aktif telah diisi otomatis di halaman Scan Mahasiswa.", "info");
  });

  document.getElementById("btnRefreshAttendees").addEventListener("click", () => {
    if (state.activeSession) loadSessionAttendees(state.activeSession.session_identifier);
  });

  document.getElementById("btnCloseSession").addEventListener("click", async () => {
    if (!state.activeSession) return;
    try {
      const res = await apiFetch(
        `/api/sessions/${encodeURIComponent(state.activeSession.session_identifier)}/close`,
        { method: "POST" }
      );
      showToast(res.message, "warning");
      if (state.countdownTimer) clearInterval(state.countdownTimer);
      document.getElementById("qrStatusBadge").className = "badge badge-danger";
      document.getElementById("qrStatusBadge").textContent = "Sesi Ditutup";
    } catch (err) {
      showToast(`Gagal menutup sesi: ${err.message}`, "error");
    }
  });

  // Student Scan
  document.getElementById("btnStartCamera").addEventListener("click", startCameraScanner);
  document.getElementById("btnStopCamera").addEventListener("click", stopCameraScanner);
  document.getElementById("scanAttendanceForm").addEventListener("submit", submitAttendanceScan);

  document.getElementById("scanStudentQuickPick").addEventListener("change", (e) => {
    if (e.target.value) document.getElementById("scanNimInput").value = e.target.value;
  });

  document.getElementById("btnLoadActiveSessionToken").addEventListener("click", async () => {
    try {
      const res = await apiFetch("/api/sessions?only_active=true");
      if (!res.sessions.length) {
        showToast("Belum ada sesi QR aktif. Generate QR di menu dosen terlebih dahulu.", "warning");
        return;
      }
      document.getElementById("scanTokenInput").value = res.sessions[0].token;
      showToast(`Token sesi ${res.sessions[0].session_identifier} berhasil dimuat.`, "success");
    } catch (err) {
      showToast(`Gagal memuat sesi aktif: ${err.message}`, "error");
    }
  });

  document.getElementById("scanUseGeo").addEventListener("change", (e) => {
    document.getElementById("geoFields").classList.toggle("hidden", !e.target.checked);
  });
  document.getElementById("btnDetectGeo").addEventListener("click", detectBrowserGeolocation);
  document.getElementById("btnGeoCampusPreset").addEventListener("click", () => {
    document.getElementById("scanUseGeo").checked = true;
    document.getElementById("geoFields").classList.remove("hidden");
    document.getElementById("scanLatInput").value = "-6.200020";
    document.getElementById("scanLngInput").value = "106.816680";
    document.getElementById("geoStatusText").textContent = "Koordinat preset dalam area kampus (~3 meter dari ruang kuliah).";
  });
  document.getElementById("btnGeoFarPreset").addEventListener("click", () => {
    document.getElementById("scanUseGeo").checked = true;
    document.getElementById("geoFields").classList.remove("hidden");
    document.getElementById("scanLatInput").value = "-6.250000";
    document.getElementById("scanLngInput").value = "106.850000";
    document.getElementById("geoStatusText").textContent = "Koordinat preset di luar radius kampus (>6 km — untuk uji penolakan geofence).";
  });

  // Student History
  document.getElementById("btnLoadHistory").addEventListener("click", loadStudentHistory);
  document.getElementById("historyStudentSelect").addEventListener("change", loadStudentHistory);

  // Reports Tabs & Filters
  document.querySelectorAll("[data-report-tab]").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("[data-report-tab]").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      const tab = btn.dataset.reportTab;
      document.getElementById("reportTabCourse").classList.toggle("hidden", tab !== "by-course");
      document.getElementById("reportTabStudent").classList.toggle("hidden", tab !== "by-student");
    });
  });
  document.getElementById("reportCourseFilter").addEventListener("change", loadCourseReport);
  document.getElementById("reportNimSearch").addEventListener("input", renderStudentReportsTable);
  document.getElementById("btnQuickExportExcel").addEventListener("click", () => {
    triggerExcelDownload(document.getElementById("reportCourseFilter").value);
  });

  // Export Excel page
  document.getElementById("exportCourseSelect").addEventListener("change", loadExportPreview);
  document.getElementById("btnDownloadExcel").addEventListener("click", () => {
    triggerExcelDownload(document.getElementById("exportCourseSelect").value);
  });

  // AI Attendance Insights
  document.getElementById("btnRunAiInsights").addEventListener("click", loadAiInsights);
  document.getElementById("aiCourseFilter").addEventListener("change", loadAiInsights);

  document.getElementById("btnLoadJsonRecords").addEventListener("click", async () => {
    const courseId = document.getElementById("aiCourseFilter").value;
    const q = courseId ? `?course_id=${courseId}` : "";
    try {
      const res = await apiFetch(`/api/insights/records${q}`);
      document.getElementById("customJsonInput").value = JSON.stringify(res.attendance_records, null, 2);
      showToast(`${res.total_records} record aktual dimuat ke editor JSON.`, "success");
    } catch (err) {
      showToast(`Gagal memuat JSON record: ${err.message}`, "error");
    }
  });

  document.getElementById("btnLoadInsufficientSample").addEventListener("click", () => {
    document.getElementById("customJsonInput").value = JSON.stringify(
      [{ nim: "2024001", student_name: "Ahmad Fauzan", course_code: "IF301", day_of_week: "Senin", start_time: "07:00", status: "hadir" }],
      null,
      2
    );
    showToast("Contoh 1 record (data belum cukup) dimuat. Klik Analisis JSON Ini.", "info");
  });

  document.getElementById("btnAnalyzeCustomJson").addEventListener("click", async () => {
    const raw = document.getElementById("customJsonInput").value.trim();
    if (!raw) {
      showToast("Masukkan JSON array attendance_records terlebih dahulu.", "warning");
      return;
    }
    try {
      const parsed = JSON.parse(raw);
      if (!Array.isArray(parsed)) {
        showToast("Input harus berupa JSON array [...].", "error");
        return;
      }
      const res = await apiFetch("/api/insights/analyze", {
        method: "POST",
        body: JSON.stringify({ attendance_records: parsed }),
      });
      renderAiInsights(res);
      showToast("Analisis JSON array berhasil dijalankan.", "success");
    } catch (err) {
      showToast(`JSON tidak valid atau analisis gagal: ${err.message}`, "error");
    }
  });
}

document.addEventListener("DOMContentLoaded", async () => {
  bindEvents();
  try {
    await loadMasterData();
    await loadDashboard();
  } catch (err) {
    showToast(`Gagal inisialisasi aplikasi: ${err.message}`, "error");
  }
});
