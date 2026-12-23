/**
 * Medicare Plus Hospital — Admin Portal Integration Layer
 * Connects all 18 Stitch Admin screens to Django REST APIs.
 */
(function () {
  "use strict";

  const {
    apiFetch, setAuth, requireAuth, toast, openModal,
    esc, formatINR, formatDate, formatDateTime, statusBadge, qs, resultsOf, download,
  } = window.HMS;

  const hydrate = (auth) => {
    if (window.HMS_UI) window.HMS_UI.hydrateSidebarUser(auth, "admin");
    // Replace hardcoded Stitch sidebar emergency badge with real pending emergency count
    apiFetch("/api/dashboard/admin/", { portal: "admin", noRedirect: true })
      .then((res) => {
        const emgPending = res?.stats?.emergency_pending ?? 0;
        document.querySelectorAll("aside a[href='/admin-panel/emergency/']").forEach((a) => {
          const badges = a.querySelectorAll("span.rounded-full");
          badges.forEach((b) => {
            if (emgPending > 0) {
              b.textContent = String(emgPending);
              b.classList.remove("hidden");
            } else {
              b.textContent = "0";
              b.classList.add("hidden");
            }
          });
        });
      })
      .catch(() => {});
  };

  // Simple responsive horizontal/vertical bar chart rendered cleanly in Stitch brand colors
  function renderBarChart(items, valueKey, labelKey, formatVal, color = "#087F8C") {
    if (!items || !items.length) {
      return `<p class="text-sm text-on-surface-muted py-6 text-center">No data available yet.</p>`;
    }
    const max = Math.max(1, ...items.map((x) => Number(x[valueKey] || 0)));
    return `
      <div class="space-y-3">
        ${items.map((item) => {
          const val = Number(item[valueKey] || 0);
          const pct = Math.max(3, Math.round((val / max) * 100));
          return `
            <div class="space-y-1">
              <div class="flex justify-between text-xs">
                <span class="text-on-surface-muted">${esc(item[labelKey])}</span>
                <span class="font-mono font-medium text-on-surface">${esc(formatVal ? formatVal(val) : val)}</span>
              </div>
              <div class="w-full h-2.5 rounded-full bg-surface-container overflow-hidden">
                <div class="h-full rounded-full" style="width:${pct}%;background:${color};"></div>
              </div>
            </div>
          `;
        }).join("")}
      </div>
    `;
  }

  // ---------------- Admin Login ----------------
  function initAdminLogin() {
    const form = document.querySelector("form");
    const errBox = document.getElementById("admin-login-error");
    if (form) {
      form.addEventListener("submit", async (e) => {
        e.preventDefault();
        if (errBox) { errBox.hidden = true; errBox.textContent = ""; }
        const email = (document.getElementById("admin-email")?.value || form.querySelector("input[type='email']")?.value || "").trim();
        const password = document.getElementById("admin-password")?.value || form.querySelector("input[type='password']")?.value || "";
        if (!email || !password) {
          const msg = "Please enter administrator email and password.";
          if (errBox) { errBox.textContent = msg; errBox.hidden = false; }
          toast(msg, "warning");
          return;
        }
        const btn = form.querySelector("button[type='submit']");
        if (btn) btn.classList.add("hms-btn-loading");
        try {
          const res = await apiFetch("/api/auth/admin/login/", {
            method: "POST",
            body: { email, password },
            skipAuth: true,
            portal: "admin",
          });
          setAuth("admin", { tokens: res.tokens, user: res.user });
          toast("Administrator login successful.", "success");
          const nextUrl = qs("next");
          window.location.href = nextUrl && nextUrl.startsWith("/admin-panel/") ? nextUrl : "/admin-panel/dashboard/";
        } catch (err) {
          if (errBox) { errBox.textContent = err.message; errBox.hidden = false; }
          toast(err.message, "error");
        } finally {
          if (btn) btn.classList.remove("hms-btn-loading");
        }
      });
    }

    // Wire Forgot Password Modal on Admin Login
    const modal = document.getElementById("forgot-modal");
    const openBtn = document.getElementById("forgot-open-btn");
    const closeBtn = document.getElementById("forgot-close-btn");
    const cancelBtn = document.getElementById("forgot-cancel-btn");
    const sendBtn = document.getElementById("forgot-send-btn");
    const sentMsg = document.getElementById("forgot-sent-msg");
    if (modal && openBtn) {
      const modalEmail = modal.querySelector("input[type='email']");
      const hideModal = () => { modal.hidden = true; };
      openBtn.addEventListener("click", () => {
        if (modalEmail && document.getElementById("admin-email")?.value) {
          modalEmail.value = document.getElementById("admin-email").value.trim();
        } else if (modalEmail) {
          modalEmail.value = "";
        }
        if (sentMsg) sentMsg.hidden = true;
        modal.hidden = false;
      });
      closeBtn?.addEventListener("click", hideModal);
      cancelBtn?.addEventListener("click", hideModal);
      modal.addEventListener("click", (e) => { if (e.target === modal) hideModal(); });
      sendBtn?.addEventListener("click", async () => {
        const email = (modalEmail?.value || "").trim();
        if (!email) {
          toast("Enter your registered admin email.", "warning");
          return;
        }
        try {
          const r = await apiFetch("/api/auth/forgot-password/", {
            method: "POST",
            body: { email },
            skipAuth: true,
            portal: "admin",
          });
          if (sentMsg) {
            sentMsg.textContent = r.debug_reset_token
              ? `${r.message} (Dev Reset Token: ${r.debug_reset_token})`
              : r.message;
            sentMsg.hidden = false;
          }
          toast("Password reset instructions generated.", "success");
        } catch (err) {
          toast(err.message, "error");
        }
      });
    }
  }

  // ---------------- Admin Dashboard ----------------
  async function initAdminDashboard() {
    const auth = requireAuth("admin", "ADMIN");
    if (!auth) return;
    hydrate(auth);
    const main = document.querySelector("main");
    if (!main) return;

    try {
      const res = await apiFetch("/api/dashboard/admin/", { portal: "admin" });
      const st = res.stats;
      const an = res.analytics;
      const recent = res.recent_appointments || [];

      const kpiCards = [
        { label: "Total Patients", value: st.total_patients, icon: "groups", color: "bg-primary-container text-on-primary-container", href: "/admin-panel/patients/" },
        { label: "Active Doctors", value: st.active_doctors, icon: "stethoscope", color: "bg-secondary-container text-on-secondary-container", href: "/admin-panel/doctors/" },
        { label: "Today's Appointments", value: st.todays_appointments, icon: "today", color: "bg-primary-container text-on-primary-container", href: "/admin-panel/appointments/" },
        { label: "Pending Requests", value: st.pending_appointments, icon: "pending_actions", color: "bg-warning-container text-on-warning-container", href: "/admin-panel/appointments/" },
        { label: "Confirmed", value: st.confirmed_appointments, icon: "event_available", color: "bg-success-container text-on-success-container", href: "/admin-panel/appointments/" },
        { label: "Completed", value: st.completed_appointments, icon: "task_alt", color: "bg-tertiary-container text-on-tertiary-container", href: "/admin-panel/appointments/" },
        { label: "Emergency Requests", value: st.emergency_appointments, icon: "emergency", color: "bg-error-container text-on-error-container", href: "/admin-panel/emergency/" },
        { label: "Verified Revenue", value: formatINR(st.total_collected_revenue), icon: "payments", color: "bg-success-container text-on-success-container", href: "/admin-panel/revenue/" },
      ];

      main.innerHTML = `
        <div class="space-y-6">
          <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div>
              <h1 class="font-headline text-headline-md text-on-surface">Hospital Operations Overview</h1>
              <p class="text-sm text-on-surface-muted">Live database metrics · Verified offline revenue only · Cardiology & Physiotherapy</p>
            </div>
            <div class="flex gap-2">
              <a href="/admin-panel/emergency/" class="px-3.5 py-2 rounded bg-error text-on-error text-xs font-medium inline-flex items-center gap-1.5">
                <span class="material-symbols-outlined" style="font-size:16px;">emergency</span> Emergency (${st.emergency_pending})
              </a>
              <a href="/admin-panel/payments/" class="px-3.5 py-2 rounded bg-primary text-on-primary text-xs font-medium inline-flex items-center gap-1.5">
                <span class="material-symbols-outlined" style="font-size:16px;">verified</span> Verify Payments (${st.unpaid_payments_count})
              </a>
            </div>
          </div>

          <div class="grid grid-cols-2 lg:grid-cols-4 gap-4">
            ${kpiCards.map((k) => `
              <a href="${k.href}" class="bg-surface border border-outline-variant rounded-lg p-4 hover:border-primary transition-colors flex flex-col gap-2">
                <div class="flex items-center justify-between">
                  <span class="text-xs font-medium text-on-surface-muted">${esc(k.label)}</span>
                  <span class="w-8 h-8 rounded-full ${k.color} inline-flex items-center justify-center">
                    <span class="material-symbols-outlined" style="font-size:18px;">${k.icon}</span>
                  </span>
                </div>
                <p class="font-mono text-2xl font-bold text-on-surface">${esc(k.value)}</p>
              </a>
            `).join("")}
          </div>

          <div class="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <section class="bg-surface border border-outline-variant rounded-lg p-5">
              <h2 class="font-title text-title-sm text-on-surface mb-4">Cardiology vs Physiotherapy Appointments</h2>
              ${renderBarChart([
                { label: "Cardiology", count: an.speciality_split.cardiology },
                { label: "Physiotherapy", count: an.speciality_split.physiotherapy },
              ], "count", "label", null, "#087F8C")}
              <div class="mt-6">
                <h3 class="font-title text-title-sm text-on-surface mb-3">Emergency vs Advance Bookings</h3>
                ${renderBarChart([
                  { label: "Advance (₹500)", count: an.type_split.advance },
                  { label: "Emergency (₹1,000)", count: an.type_split.emergency },
                ], "count", "label", null, "#176B87")}
              </div>
            </section>
            <section class="bg-surface border border-outline-variant rounded-lg p-5">
              <h2 class="font-title text-title-sm text-on-surface mb-4">Monthly Collected Revenue (Verified Offline)</h2>
              ${renderBarChart(an.monthly_revenue, "revenue", "month", formatINR, "#36A889")}
              <p class="mt-4 text-xs text-on-surface-muted">Unpaid pending receivables: <strong class="font-mono text-on-surface">${formatINR(st.unpaid_amount)}</strong> (${st.unpaid_payments_count} bookings). Excluded from collected revenue.</p>
            </section>
          </div>

          <section class="bg-surface border border-outline-variant rounded-lg overflow-hidden">
            <div class="p-5 border-b border-outline-variant flex items-center justify-between">
              <h2 class="font-title text-title-md text-on-surface">Recent Appointment Requests</h2>
              <a href="/admin-panel/appointments/" class="text-primary text-sm font-medium hover:underline">Manage All</a>
            </div>
            <div class="overflow-x-auto">
              <table class="w-full text-left text-sm">
                <thead class="bg-surface-light text-xs uppercase text-on-surface-muted">
                  <tr>
                    <th class="px-4 py-3">ID</th><th class="px-4 py-3">Patient</th><th class="px-4 py-3">Speciality</th>
                    <th class="px-4 py-3">Date & Time</th><th class="px-4 py-3">Type</th><th class="px-4 py-3">Status</th><th class="px-4 py-3">Action</th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-outline-variant">
                  ${recent.length ? recent.map((a) => `
                    <tr>
                      <td class="px-4 py-3 font-mono text-xs">${esc(a.appointment_code)}</td>
                      <td class="px-4 py-3">${esc(a.patient__user__full_name)}</td>
                      <td class="px-4 py-3">${esc(a.speciality__name)}</td>
                      <td class="px-4 py-3 text-xs">${formatDate(a.appointment_date)} · ${esc(a.appointment_time)}</td>
                      <td class="px-4 py-3">${statusBadge(a.appointment_type)}</td>
                      <td class="px-4 py-3">${statusBadge(a.booking_status)}</td>
                      <td class="px-4 py-3"><a href="/admin-panel/appointments/details/?id=${a.id}" class="text-primary text-xs font-medium hover:underline">Inspect</a></td>
                    </tr>
                  `).join("") : `<tr><td colspan="7" class="px-4 py-8 text-center text-on-surface-muted">No appointments recorded yet.</td></tr>`}
                </tbody>
              </table>
            </div>
          </section>
        </div>
      `;
    } catch (err) {
      toast(err.message, "error");
    }
  }

  // ---------------- Patient Management ----------------
  async function initPatientManagement() {
    const auth = requireAuth("admin", "ADMIN");
    if (!auth) return;
    hydrate(auth);

    const tbody = document.querySelector("table tbody");
    const searchInp = document.getElementById("patient-search");
    const genderSel = document.getElementById("gender-filter");
    const dateInp = document.getElementById("reg-date-filter");
    if (!tbody) return;

    async function load() {
      const p = new URLSearchParams();
      if (searchInp?.value.trim()) p.set("search", searchInp.value.trim());
      if (genderSel?.value && genderSel.value !== "all") p.set("gender", genderSel.value.toUpperCase());
      if (dateInp?.value) p.set("registered_date", dateInp.value);

      try {
        const res = await apiFetch(`/api/patients/?${p.toString()}`, { portal: "admin" });
        const rows = resultsOf(res);
        if (!rows.length) {
          tbody.innerHTML = `<tr><td colspan="9" class="px-4 py-8 text-center text-sm text-on-surface-muted">No patients match your filters.</td></tr>`;
          return;
        }
        tbody.innerHTML = rows.map((pt) => `
          <tr class="hover:bg-surface-light/60">
            <td class="px-4 py-3 font-mono text-xs">${esc(pt.patient_code)}</td>
            <td class="px-4 py-3 text-sm font-medium"><a href="/admin-panel/patients/details/?id=${pt.id}" class="text-primary hover:underline">${esc(pt.full_name)}</a></td>
            <td class="px-4 py-3 text-sm font-mono">${esc(pt.mobile_number)}</td>
            <td class="px-4 py-3 text-sm">${esc(pt.email)}</td>
            <td class="px-4 py-3 text-sm">${esc(pt.gender)}</td>
            <td class="px-4 py-3 text-sm">${formatDate(pt.created_at)}</td>
            <td class="px-4 py-3 text-sm text-center">${pt.total_appointments || 0}</td>
            <td class="px-4 py-3">${statusBadge(pt.is_active ? "ACTIVE" : "INACTIVE")}</td>
            <td class="px-4 py-3 whitespace-nowrap space-x-2">
              <a href="/admin-panel/patients/details/?id=${pt.id}" class="text-primary text-xs font-medium hover:underline">View</a>
              <button type="button" data-toggle="${pt.id}" data-active="${pt.is_active}" class="text-xs font-medium ${pt.is_active ? "text-error" : "text-success"} hover:underline">
                ${pt.is_active ? "Deactivate" : "Activate"}
              </button>
            </td>
          </tr>
        `).join("");

        tbody.querySelectorAll("[data-toggle]").forEach((btn) => {
          btn.addEventListener("click", async () => {
            const id = btn.getAttribute("data-toggle");
            const currentlyActive = btn.getAttribute("data-active") === "true";
            await apiFetch(`/api/patients/${id}/status/`, {
              method: "PATCH",
              body: { is_active: !currentlyActive },
              portal: "admin",
            });
            toast(`Patient account ${currentlyActive ? "deactivated" : "activated"}.`, "success");
            load();
          });
        });
      } catch (err) {
        toast(err.message, "error");
      }
    }

    [searchInp, genderSel, dateInp].forEach((el) => el && el.addEventListener("input", load));
    document.querySelectorAll("button").forEach((b) => {
      if (b.textContent.trim().toLowerCase() === "reset") {
        b.addEventListener("click", () => {
          if (searchInp) searchInp.value = "";
          if (genderSel) genderSel.value = "";
          if (dateInp) dateInp.value = "";
          load();
        });
      }
    });
    load();
  }

  // ---------------- Patient Details ----------------
  async function initPatientDetails() {
    const auth = requireAuth("admin", "ADMIN");
    if (!auth) return;
    hydrate(auth);
    const id = qs("id");
    const main = document.querySelector("main");
    if (!id || !main) return;
    try {
      const res = await apiFetch(`/api/patients/${id}/`, { portal: "admin" });
      const pt = res.patient;
      const appts = pt.appointments || [];
      const pays = pt.payments || [];
      main.innerHTML = `
        <div class="space-y-6">
          <div class="flex items-center justify-between">
            <div>
              <a href="/admin-panel/patients/" class="text-xs text-primary hover:underline">← Back to Patients</a>
              <h1 class="font-headline text-headline-md text-on-surface mt-1">${esc(pt.full_name)} · <span class="font-mono text-lg text-primary">${esc(pt.patient_code)}</span></h1>
            </div>
            ${statusBadge(pt.is_active ? "ACTIVE" : "INACTIVE")}
          </div>
          <div class="bg-surface border border-outline-variant rounded-lg p-5 grid grid-cols-1 sm:grid-cols-3 gap-4 text-sm">
            <div><span class="text-xs text-on-surface-muted block">Email</span><strong>${esc(pt.email)}</strong></div>
            <div><span class="text-xs text-on-surface-muted block">Mobile</span><strong class="font-mono">${esc(pt.mobile_number)}</strong></div>
            <div><span class="text-xs text-on-surface-muted block">DOB / Gender</span><strong>${formatDate(pt.date_of_birth)} · ${esc(pt.gender)}</strong></div>
            <div class="sm:col-span-3"><span class="text-xs text-on-surface-muted block">Address</span><strong>${esc(pt.address)}</strong></div>
          </div>
          <section class="bg-surface border border-outline-variant rounded-lg p-5">
            <h2 class="font-title text-title-md mb-3">Appointment History (${appts.length})</h2>
            <div class="overflow-x-auto"><table class="w-full text-left text-sm">
              <thead class="bg-surface-light text-xs uppercase text-on-surface-muted"><tr><th class="px-3 py-2">Appt ID</th><th class="px-3 py-2">Speciality</th><th class="px-3 py-2">Doctor</th><th class="px-3 py-2">Date</th><th class="px-3 py-2">Type</th><th class="px-3 py-2">Status</th></tr></thead>
              <tbody class="divide-y divide-outline-variant">
                ${appts.length ? appts.map((a) => `<tr><td class="px-3 py-2 font-mono text-xs">${esc(a.appointment_code)}</td><td class="px-3 py-2">${esc(a.speciality_name)}</td><td class="px-3 py-2">${esc(a.doctor_name)}</td><td class="px-3 py-2">${formatDate(a.appointment_date)}</td><td class="px-3 py-2">${statusBadge(a.appointment_type)}</td><td class="px-3 py-2">${statusBadge(a.booking_status)}</td></tr>`).join("") : `<tr><td colspan="6" class="px-3 py-6 text-center text-on-surface-muted">No appointments yet.</td></tr>`}
              </tbody>
            </table></div>
          </section>
          <section class="bg-surface border border-outline-variant rounded-lg p-5">
            <h2 class="font-title text-title-md mb-3">Payment History (${pays.length})</h2>
            <div class="overflow-x-auto"><table class="w-full text-left text-sm">
              <thead class="bg-surface-light text-xs uppercase text-on-surface-muted"><tr><th class="px-3 py-2">Payment ID</th><th class="px-3 py-2">Appointment</th><th class="px-3 py-2">Fee</th><th class="px-3 py-2">Status</th><th class="px-3 py-2">Verified By</th><th class="px-3 py-2">Receipt</th></tr></thead>
              <tbody class="divide-y divide-outline-variant">
                ${pays.length ? pays.map((p) => `<tr><td class="px-3 py-2 font-mono text-xs">${esc(p.payment_code)}</td><td class="px-3 py-2 font-mono text-xs">${esc(p.appointment_code)}</td><td class="px-3 py-2 font-mono">${formatINR(p.amount)}</td><td class="px-3 py-2">${statusBadge(p.payment_status)}</td><td class="px-3 py-2">${esc(p.verified_by_name || "—")}</td><td class="px-3 py-2 font-mono text-xs">${p.receipt_number ? `<a href="/admin-panel/payments/receipt/?id=${p.id}" class="text-primary hover:underline">${esc(p.receipt_number)}</a>` : "—"}</td></tr>`).join("") : `<tr><td colspan="6" class="px-3 py-6 text-center text-on-surface-muted">No payments recorded.</td></tr>`}
              </tbody>
            </table></div>
          </section>
        </div>
      `;
    } catch (err) {
      toast(err.message, "error");
    }
  }

  // ---------------- Doctor Management ----------------
  async function initDoctorManagement() {
    const auth = requireAuth("admin", "ADMIN");
    if (!auth) return;
    hydrate(auth);
    const main = document.querySelector("main");
    if (!main) return;

    async function load() {
      try {
        const res = await apiFetch("/api/doctors/", { portal: "admin" });
        const docs = resultsOf(res);
        main.innerHTML = `
          <div class="space-y-6">
            <div class="flex items-center justify-between gap-3 flex-wrap">
              <div>
                <h1 class="font-headline text-headline-md text-on-surface">Doctor Management</h1>
                <p class="text-sm text-on-surface-muted">Manage Cardiology & Physiotherapy specialists</p>
              </div>
              <a href="/admin-panel/doctors/edit/" class="px-4 py-2.5 rounded bg-primary text-on-primary text-sm font-medium inline-flex items-center gap-1.5 hover:bg-secondary">
                <span class="material-symbols-outlined" style="font-size:18px;">person_add</span> Add New Doctor
              </a>
            </div>
            <div class="grid grid-cols-1 md:grid-cols-2 gap-5">
              ${docs.map((d) => `
                <article class="bg-surface border border-outline-variant rounded-lg p-5 flex gap-4 items-start">
                  <img src="${esc(d.profile_image_url)}" alt="${esc(d.full_name)}" class="w-20 h-20 rounded-xl object-cover object-top shrink-0 border border-outline-variant" />
                  <div class="flex-1 min-w-0 space-y-1.5">
                    <div class="flex items-center justify-between gap-2">
                      <span class="font-mono text-xs text-on-surface-muted">${esc(d.doctor_code)}</span>
                      ${statusBadge(d.availability_status)}
                    </div>
                    <h2 class="font-title text-title-md text-on-surface">${esc(d.full_name)}</h2>
                    <p class="text-xs text-on-surface-muted">${esc(d.qualification)} · ${esc(d.speciality_name)} · ${d.experience_years} yrs exp</p>
                    <p class="text-xs text-on-surface-muted">${esc(d.timings_label)}</p>
                    <p class="text-xs text-on-surface-muted font-mono">${esc(d.mobile_number)} · ${esc(d.email)}</p>
                    <div class="flex items-center gap-3 pt-2">
                      <a href="/admin-panel/doctors/edit/?id=${d.id}" class="text-primary text-xs font-medium hover:underline">Edit Profile</a>
                      <button type="button" data-toggle-active="${d.id}" data-active="${d.is_active}" class="text-xs font-medium ${d.is_active ? "text-error" : "text-success"} hover:underline">
                        ${d.is_active ? "Deactivate" : "Activate"}
                      </button>
                      <button type="button" data-toggle-avail="${d.id}" data-avail="${d.is_available}" class="text-xs font-medium text-secondary hover:underline">
                        ${d.is_available ? "Mark Unavailable" : "Mark Available"}
                      </button>
                    </div>
                  </div>
                </article>
              `).join("")}
            </div>
          </div>
        `;
        main.querySelectorAll("[data-toggle-active]").forEach((b) => {
          b.addEventListener("click", async () => {
            await apiFetch(`/api/doctors/${b.getAttribute("data-toggle-active")}/status/`, {
              method: "PATCH", portal: "admin",
              body: { is_active: b.getAttribute("data-active") !== "true" },
            });
            toast("Doctor active status updated.", "success");
            load();
          });
        });
        main.querySelectorAll("[data-toggle-avail]").forEach((b) => {
          b.addEventListener("click", async () => {
            await apiFetch(`/api/doctors/${b.getAttribute("data-toggle-avail")}/status/`, {
              method: "PATCH", portal: "admin",
              body: { is_available: b.getAttribute("data-avail") !== "true" },
            });
            toast("Doctor availability updated.", "success");
            load();
          });
        });
      } catch (err) {
        toast(err.message, "error");
      }
    }
    load();
  }

  // ---------------- Add / Edit Doctor ----------------
  async function initAddEditDoctor() {
    const auth = requireAuth("admin", "ADMIN");
    if (!auth) return;
    hydrate(auth);
    const id = qs("id");
    const form = document.querySelector("form");
    if (!form) return;

    const specSel = document.getElementById("doc-spec");
    if (specSel) {
      specSel.innerHTML = `<option value="cardiology">Cardiology</option><option value="physiotherapy">Physiotherapy</option>`;
    }
    const statusSel = document.getElementById("doc-status");
    if (statusSel) {
      statusSel.innerHTML = `<option value="AVAILABLE">Available</option><option value="UNAVAILABLE">Unavailable</option><option value="INACTIVE">Inactive</option>`;
    }

    if (id) {
      try {
        const res = await apiFetch(`/api/doctors/${id}/`, { portal: "admin" });
        const d = res.doctor || res;
        document.getElementById("doc-id").value = d.doctor_code || "";
        document.getElementById("doc-name").value = d.full_name || "";
        document.getElementById("doc-qual").value = d.qualification || "";
        if (specSel) specSel.value = d.speciality_slug;
        document.getElementById("doc-exp").value = d.experience_years || 0;
        if (statusSel) statusSel.value = d.availability_status;
        document.getElementById("doc-phone").value = d.mobile_number || "";
        document.getElementById("doc-email").value = d.email || "";
        document.getElementById("doc-timings").value = d.timings_label || "";
      } catch (err) {
        toast(err.message, "error");
      }
    }

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const statusVal = statusSel ? statusSel.value : "AVAILABLE";
      const payload = {
        doctor_code: document.getElementById("doc-id").value.trim(),
        full_name: document.getElementById("doc-name").value.trim(),
        qualification: document.getElementById("doc-qual").value.trim(),
        speciality: specSel ? specSel.value : "cardiology",
        experience_years: parseInt(document.getElementById("doc-exp").value, 10) || 1,
        mobile_number: document.getElementById("doc-phone").value.trim(),
        email: document.getElementById("doc-email").value.trim(),
        timings_label: document.getElementById("doc-timings").value.trim(),
        is_active: statusVal !== "INACTIVE",
        is_available: statusVal === "AVAILABLE",
      };
      try {
        if (id) {
          await apiFetch(`/api/doctors/${id}/`, { method: "PATCH", body: payload, portal: "admin" });
          toast("Doctor profile updated.", "success");
        } else {
          await apiFetch("/api/doctors/", { method: "POST", body: payload, portal: "admin" });
          toast("Doctor added successfully.", "success");
        }
        setTimeout(() => { window.location.href = "/admin-panel/doctors/"; }, 500);
      } catch (err) {
        toast(err.message, "error");
      }
    });
  }

  // ---------------- Speciality Management ----------------
  async function initSpecialityManagement() {
    const auth = requireAuth("admin", "ADMIN");
    if (!auth) return;
    hydrate(auth);
    const main = document.querySelector("main");
    if (!main) return;

    try {
      const res = await apiFetch("/api/specialities/", { portal: "admin" });
      const specs = resultsOf(res);
      main.innerHTML = `
        <div class="space-y-6">
          <div>
            <h1 class="font-headline text-headline-md text-on-surface">Speciality Management</h1>
            <p class="text-sm text-on-surface-muted">Medicare Plus Hospital strictly supports ONLY Cardiology and Physiotherapy.</p>
          </div>
          <div class="grid grid-cols-1 lg:grid-cols-2 gap-6">
            ${specs.map((sp) => `
              <form data-spec-slug="${esc(sp.slug)}" class="bg-surface border border-outline-variant rounded-lg overflow-hidden">
                <img src="/static/images/${sp.slug === "cardiology" ? "cardiology_dept.png" : "physio_dept.png"}" alt="${esc(sp.name)}" class="w-full h-44 object-cover" />
                <div class="p-5 space-y-4">
                  <div class="flex items-center justify-between">
                    <h2 class="font-title text-title-lg text-on-surface">${esc(sp.name)}</h2>
                    ${statusBadge(sp.is_active ? "ACTIVE" : "INACTIVE")}
                  </div>
                  <div>
                    <label class="text-xs font-medium text-on-surface-muted block mb-1">Description</label>
                    <textarea name="description" rows="3" class="w-full rounded border-outline-variant text-sm">${esc(sp.description)}</textarea>
                  </div>
                  <div class="grid grid-cols-2 gap-3">
                    <div>
                      <label class="text-xs font-medium text-on-surface-muted block mb-1">Working Days</label>
                      <input name="working_days" type="text" value="${esc(sp.working_days)}" class="w-full rounded border-outline-variant text-sm" />
                    </div>
                    <div>
                      <label class="text-xs font-medium text-on-surface-muted block mb-1">Timings Display</label>
                      <input name="timings_display" type="text" value="${esc(sp.timings_display)}" class="w-full rounded border-outline-variant text-sm" />
                    </div>
                    <div>
                      <label class="text-xs font-medium text-on-surface-muted block mb-1">Start Time</label>
                      <input name="start_time" type="time" value="${esc((sp.start_time || "").slice(0, 5))}" class="w-full rounded border-outline-variant text-sm" />
                    </div>
                    <div>
                      <label class="text-xs font-medium text-on-surface-muted block mb-1">End Time</label>
                      <input name="end_time" type="time" value="${esc((sp.end_time || "").slice(0, 5))}" class="w-full rounded border-outline-variant text-sm" />
                    </div>
                  </div>
                  <div class="flex items-center justify-between pt-2">
                    <label class="inline-flex items-center gap-2 text-sm">
                      <input type="checkbox" name="is_active" ${sp.is_active ? "checked" : ""} class="rounded text-primary" />
                      <span>Active for bookings (${sp.doctor_count} doctor(s))</span>
                    </label>
                    <button type="submit" class="px-4 py-2 rounded bg-primary text-on-primary text-sm font-medium hover:bg-secondary">Save ${esc(sp.name)}</button>
                  </div>
                </div>
              </form>
            `).join("")}
          </div>
        </div>
      `;
      main.querySelectorAll("form[data-spec-slug]").forEach((form) => {
        form.addEventListener("submit", async (e) => {
          e.preventDefault();
          const slug = form.getAttribute("data-spec-slug");
          try {
            await apiFetch(`/api/specialities/${slug}/`, {
              method: "PATCH",
              portal: "admin",
              body: {
                description: form.description.value.trim(),
                working_days: form.working_days.value.trim(),
                timings_display: form.timings_display.value.trim(),
                start_time: form.start_time.value,
                end_time: form.end_time.value,
                is_active: form.is_active.checked,
              },
            });
            toast(`${slug.toUpperCase()} settings saved.`, "success");
          } catch (err) {
            toast(err.message, "error");
          }
        });
      });
    } catch (err) {
      toast(err.message, "error");
    }
  }

  // ---------------- Appointment Management ----------------
  async function initAppointmentManagement() {
    const auth = requireAuth("admin", "ADMIN");
    if (!auth) return;
    hydrate(auth);
    const tbody = document.querySelector("table tbody");
    if (!tbody) return;

    const searchInp = document.getElementById("apt-search");
    const dateInp = document.getElementById("apt-date");
    const specSel = document.getElementById("apt-spec");
    const typeSel = document.getElementById("apt-type");
    const paySel = document.getElementById("apt-pay");
    const statusSel = document.getElementById("apt-status");

    async function load() {
      const p = new URLSearchParams();
      if (searchInp?.value.trim()) p.set("search", searchInp.value.trim());
      if (dateInp?.value) p.set("date", dateInp.value);
      if (specSel?.value && specSel.value !== "all") p.set("speciality", specSel.value.toLowerCase());
      if (typeSel?.value && typeSel.value !== "all") p.set("type", typeSel.value.toUpperCase());
      if (paySel?.value && paySel.value !== "all") p.set("payment_status", paySel.value.toUpperCase());
      if (statusSel?.value && statusSel.value !== "all") p.set("status", statusSel.value.toUpperCase());

      try {
        const res = await apiFetch(`/api/appointments/?${p.toString()}`, { portal: "admin" });
        const rows = resultsOf(res);
        if (!rows.length) {
          tbody.innerHTML = `<tr><td colspan="12" class="px-4 py-8 text-center text-sm text-on-surface-muted">No appointments found.</td></tr>`;
          return;
        }
        tbody.innerHTML = rows.map((a) => `
          <tr class="hover:bg-surface-light/60 text-xs">
            <td class="px-3 py-3 font-mono"><a href="/admin-panel/appointments/details/?id=${a.id}" class="text-primary hover:underline">${esc(a.appointment_code)}</a></td>
            <td class="px-3 py-3 font-medium">${esc(a.patient_name)}</td>
            <td class="px-3 py-3 font-mono">${esc(a.patient_mobile)}</td>
            <td class="px-3 py-3">${esc(a.speciality_name)}</td>
            <td class="px-3 py-3">${esc(a.doctor_name)}</td>
            <td class="px-3 py-3 whitespace-nowrap">${formatDate(a.appointment_date)}</td>
            <td class="px-3 py-3 font-mono whitespace-nowrap">${esc(a.appointment_time_display)}</td>
            <td class="px-3 py-3">${statusBadge(a.appointment_type)}</td>
            <td class="px-3 py-3 font-mono">${formatINR(a.consultation_fee)}</td>
            <td class="px-3 py-3">${statusBadge(a.payment_status)}</td>
            <td class="px-3 py-3">${statusBadge(a.booking_status)}</td>
            <td class="px-3 py-3 whitespace-nowrap space-x-2">
              ${a.booking_status === "PENDING" ? `<button data-act="confirm" data-id="${a.id}" class="text-success font-medium hover:underline">Confirm</button><button data-act="reject" data-id="${a.id}" class="text-error font-medium hover:underline">Reject</button>` : ""}
              ${["CONFIRMED", "RESCHEDULED"].includes(a.booking_status) ? `<button data-act="complete" data-id="${a.id}" class="text-primary font-medium hover:underline">Complete</button>` : ""}
              <a href="/admin-panel/appointments/details/?id=${a.id}" class="text-secondary font-medium hover:underline">Details</a>
            </td>
          </tr>
        `).join("");

        tbody.querySelectorAll("[data-act]").forEach((btn) => {
          btn.addEventListener("click", async () => {
            const act = btn.getAttribute("data-act");
            const id = btn.getAttribute("data-id");
            try {
              await apiFetch(`/api/appointments/${id}/${act}/`, { method: "PATCH", portal: "admin", body: {} });
              toast(`Appointment ${act}ed.`, "success");
              load();
            } catch (err) {
              toast(err.message, "error");
            }
          });
        });
      } catch (err) {
        toast(err.message, "error");
      }
    }

    [searchInp, dateInp, specSel, typeSel, paySel, statusSel].forEach((el) => el && el.addEventListener("change", load));
    searchInp?.addEventListener("input", load);
    document.querySelectorAll("button").forEach((b) => {
      if (b.textContent.toLowerCase().includes("reset")) {
        b.addEventListener("click", () => {
          [searchInp, dateInp, specSel, typeSel, paySel, statusSel].forEach((el) => { if (el) el.value = ""; });
          load();
        });
      }
    });
    load();
  }

  // ---------------- Appointment Details ----------------
  async function initAppointmentDetails() {
    const auth = requireAuth("admin", "ADMIN");
    if (!auth) return;
    hydrate(auth);
    const id = qs("id");
    const main = document.querySelector("main");
    if (!id || !main) return;

    async function load() {
      try {
        const res = await apiFetch(`/api/appointments/${id}/`, { portal: "admin" });
        const a = res.appointment;
        main.innerHTML = `
          <div class="max-w-4xl space-y-6">
            <div class="flex flex-wrap items-center justify-between gap-3">
              <div>
                <a href="/admin-panel/appointments/" class="text-xs text-primary hover:underline">← Back to Appointments</a>
                <h1 class="font-headline text-headline-md text-on-surface mt-1">Appointment · <span class="font-mono text-primary">${esc(a.appointment_code)}</span></h1>
              </div>
              <div class="flex items-center gap-2">${statusBadge(a.appointment_type)} ${statusBadge(a.booking_status)} ${statusBadge(a.payment_status)}</div>
            </div>
            <div class="grid grid-cols-1 md:grid-cols-2 gap-5">
              <section class="bg-surface border border-outline-variant rounded-lg p-5 space-y-2 text-sm">
                <h2 class="font-title text-title-sm text-on-surface mb-2">Booking Summary</h2>
                <p><span class="text-on-surface-muted">Speciality:</span> <strong>${esc(a.speciality_name)}</strong></p>
                <p><span class="text-on-surface-muted">Doctor:</span> <strong>${esc(a.doctor_name)}</strong></p>
                <p><span class="text-on-surface-muted">Date & Time:</span> <strong>${formatDate(a.appointment_date)} · ${esc(a.appointment_time_display)}</strong></p>
                <p><span class="text-on-surface-muted">Fee:</span> <strong class="font-mono text-primary">${formatINR(a.consultation_fee)}</strong> (${esc(a.payment_method)})</p>
                <p class="text-xs text-on-surface-muted pt-1">${esc(a.pricing_note)}</p>
                ${a.patient_notes ? `<p class="pt-2 border-t border-outline-variant text-xs"><strong>Patient Notes:</strong> ${esc(a.patient_notes)}</p>` : ""}
              </section>
              <section class="bg-surface border border-outline-variant rounded-lg p-5 space-y-2 text-sm">
                <h2 class="font-title text-title-sm text-on-surface mb-2">Patient Information</h2>
                <p><span class="text-on-surface-muted">Name:</span> <a href="/admin-panel/patients/details/?id=${a.patient_id}" class="text-primary font-semibold hover:underline">${esc(a.patient_name)}</a></p>
                <p><span class="text-on-surface-muted">Patient ID:</span> <strong class="font-mono">${esc(a.patient_code)}</strong></p>
                <p><span class="text-on-surface-muted">Mobile:</span> <strong class="font-mono">${esc(a.patient_mobile)}</strong></p>
                <p><span class="text-on-surface-muted">Email:</span> <strong>${esc(a.patient_email)}</strong></p>
                ${a.receipt_number ? `<p><span class="text-on-surface-muted">Receipt:</span> <a href="/admin-panel/payments/receipt/?id=${a.payment_id}" class="text-primary font-mono hover:underline">${esc(a.receipt_number)}</a></p>` : ""}
              </section>
            </div>
            <div class="flex flex-wrap gap-3">
              ${a.booking_status === "PENDING" ? `<button data-do="confirm" class="px-4 py-2 rounded bg-success text-on-success text-sm font-medium">Confirm Appointment</button><button data-do="reject" class="px-4 py-2 rounded bg-error text-on-error text-sm font-medium">Reject</button>` : ""}
              ${["CONFIRMED", "RESCHEDULED"].includes(a.booking_status) ? `<button data-do="complete" class="px-4 py-2 rounded bg-primary text-on-primary text-sm font-medium">Mark Completed</button>` : ""}
              ${["PENDING", "CONFIRMED", "RESCHEDULED"].includes(a.booking_status) ? `<button data-do="cancel" class="px-4 py-2 rounded border border-error text-error text-sm font-medium">Cancel</button>` : ""}
              ${a.payment_id && a.payment_status === "UNPAID" && !["CANCELLED", "REJECTED"].includes(a.booking_status) ? `<button id="btn-verify-pay" class="px-4 py-2 rounded bg-secondary text-on-secondary text-sm font-medium">Verify Offline Payment (${formatINR(a.consultation_fee)})</button>` : ""}
            </div>
          </div>
        `;
        main.querySelectorAll("[data-do]").forEach((b) => {
          b.addEventListener("click", async () => {
            const act = b.getAttribute("data-do");
            await apiFetch(`/api/appointments/${id}/${act}/`, { method: "PATCH", portal: "admin", body: {} });
            toast(`Appointment ${act}ed.`, "success");
            load();
          });
        });
        document.getElementById("btn-verify-pay")?.addEventListener("click", async () => {
          try {
            const pr = await apiFetch(`/api/payments/${a.payment_id}/verify/`, { method: "POST", portal: "admin", body: {} });
            toast(pr.message, "success");
            load();
          } catch (err) {
            toast(err.message, "error");
          }
        });
      } catch (err) {
        toast(err.message, "error");
      }
    }
    load();
  }

  // ---------------- Emergency Appointment Management ----------------
  async function initEmergencyManagement() {
    const auth = requireAuth("admin", "ADMIN");
    if (!auth) return;
    hydrate(auth);
    const tbody = document.querySelector("table tbody");
    if (!tbody) return;

    async function load() {
      try {
        const [emgRes, docRes] = await Promise.all([
          apiFetch("/api/appointments/emergency/", { portal: "admin" }),
          apiFetch("/api/doctors/", { portal: "admin" }),
        ]);
        const rows = resultsOf(emgRes);
        const docs = resultsOf(docRes);
        if (!rows.length) {
          tbody.innerHTML = `<tr><td colspan="8" class="px-4 py-8 text-center text-sm text-on-surface-muted">No emergency appointment requests.</td></tr>`;
          return;
        }
        tbody.innerHTML = rows.map((a) => {
          const sameSpecDocs = docs.filter((d) => d.speciality_slug === a.speciality_slug && d.is_active);
          return `
            <tr class="hover:bg-error-container/10 text-sm">
              <td class="px-3 py-3 font-mono text-xs text-error font-semibold">${esc(a.appointment_code)}</td>
              <td class="px-3 py-3 font-medium">${esc(a.patient_name)}</td>
              <td class="px-3 py-3 font-mono text-xs">${esc(a.patient_mobile)}</td>
              <td class="px-3 py-3">${esc(a.speciality_name)}</td>
              <td class="px-3 py-3">
                <select data-doc-for="${a.id}" class="rounded border-outline-variant text-xs">
                  ${sameSpecDocs.map((d) => `<option value="${d.id}" ${d.id === a.doctor ? "selected" : ""}>${esc(d.full_name)}</option>`).join("")}
                </select>
              </td>
              <td class="px-3 py-3 text-xs">${formatDate(a.appointment_date)} · ${esc(a.appointment_time_display)}</td>
              <td class="px-3 py-3">${statusBadge(a.booking_status)}</td>
              <td class="px-3 py-3 whitespace-nowrap space-x-2">
                ${a.booking_status === "PENDING" ? `
                  <button data-emg-confirm="${a.id}" class="px-2.5 py-1 rounded bg-success text-on-success text-xs font-medium">Verify & Confirm</button>
                  <button data-emg-reject="${a.id}" class="px-2.5 py-1 rounded bg-error text-on-error text-xs font-medium">Reject</button>
                ` : `<a href="/admin-panel/appointments/details/?id=${a.id}" class="text-primary text-xs hover:underline">View</a>`}
              </td>
            </tr>
          `;
        }).join("");

        tbody.querySelectorAll("[data-emg-confirm]").forEach((btn) => {
          btn.addEventListener("click", async () => {
            const id = btn.getAttribute("data-emg-confirm");
            const docSel = tbody.querySelector(`select[data-doc-for="${id}"]`);
            await apiFetch(`/api/appointments/${id}/confirm/`, {
              method: "PATCH", portal: "admin",
              body: { doctor: docSel ? Number(docSel.value) : undefined },
            });
            toast("Emergency appointment verified and confirmed.", "success");
            load();
          });
        });
        tbody.querySelectorAll("[data-emg-reject]").forEach((btn) => {
          btn.addEventListener("click", async () => {
            const id = btn.getAttribute("data-emg-reject");
            await apiFetch(`/api/appointments/${id}/reject/`, { method: "PATCH", portal: "admin", body: { reason: "No specialist available immediately." } });
            toast("Emergency request rejected.", "info");
            load();
          });
        });
      } catch (err) {
        toast(err.message, "error");
      }
    }
    load();
  }

  // ---------------- Schedule Management ----------------
  async function initScheduleManagement() {
    const auth = requireAuth("admin", "ADMIN");
    if (!auth) return;
    hydrate(auth);
    const main = document.querySelector("main");
    if (!main) return;
    let currentView = "daily";
    let currentDate = new Date().toISOString().slice(0, 10);

    async function load() {
      try {
        const res = await apiFetch(`/api/schedules/?view=${currentView}&date=${currentDate}`, { portal: "admin" });
        const schedules = res.schedules || [];
        main.innerHTML = `
          <div class="space-y-6">
            <div class="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h1 class="font-headline text-headline-md text-on-surface">Schedule Management</h1>
                <p class="text-sm text-on-surface-muted">Click any available slot to block it, or blocked slot to re-open it.</p>
              </div>
              <div class="flex items-center gap-2">
                <input id="sch-date" type="date" value="${currentDate}" class="rounded border-outline-variant text-sm" />
                <button id="sch-daily" class="px-3 py-2 rounded text-xs font-medium ${currentView === "daily" ? "bg-primary text-on-primary" : "bg-surface border border-outline-variant"}">Daily View</button>
                <button id="sch-weekly" class="px-3 py-2 rounded text-xs font-medium ${currentView === "weekly" ? "bg-primary text-on-primary" : "bg-surface border border-outline-variant"}">Weekly View</button>
              </div>
            </div>
            ${schedules.map((doc) => `
              <section class="bg-surface border border-outline-variant rounded-lg p-5 space-y-4">
                <div class="flex items-center justify-between">
                  <div>
                    <h2 class="font-title text-title-md text-on-surface">${esc(doc.speciality)} · ${esc(doc.doctor_name)}</h2>
                    <p class="text-xs text-on-surface-muted">${esc(doc.timings_label)}</p>
                  </div>
                  <button data-leave-doc="${doc.doctor_id}" data-leave-name="${esc(doc.doctor_name)}" class="px-3 py-1.5 rounded border border-outline-variant text-xs font-medium hover:bg-surface-light">Add Leave</button>
                </div>
                <div class="space-y-3">
                  ${doc.days.map((day) => `
                    <div class="border border-outline-variant/60 rounded-lg p-3">
                      <p class="text-xs font-semibold text-on-surface mb-2">${formatDate(day.date)} ${day.on_leave ? `<span class="hms-badge hms-badge-red ml-2">On Leave: ${esc(day.reason)}</span>` : !day.is_working_day ? `<span class="hms-badge hms-badge-gray ml-2">${esc(day.reason || "Off Day")}</span>` : ""}</p>
                      <div class="flex flex-wrap gap-2">
                        ${day.slots.map((s) => {
                          const cls = s.status === "AVAILABLE" ? "bg-success-container/60 text-on-success-container border-success/30"
                            : s.status === "BLOCKED" ? "bg-error-container/60 text-on-error-container border-error/30"
                            : s.status === "BOOKED" ? "bg-secondary-container text-on-secondary-container border-secondary/30"
                            : "bg-surface-light text-on-surface-muted border-outline-variant";
                          return `<button type="button" data-slot-toggle data-doc="${doc.doctor_id}" data-date="${day.date}" data-time="${s.time}" data-status="${s.status}" ${s.status === "BOOKED" || s.status === "PAST" ? "disabled" : ""}
                            class="px-2.5 py-1.5 rounded border text-xs font-mono ${cls}">${esc(s.label)} · ${s.status}</button>`;
                        }).join("")}
                      </div>
                    </div>
                  `).join("")}
                </div>
              </section>
            `).join("")}
          </div>
        `;
        document.getElementById("sch-date").addEventListener("change", (e) => { currentDate = e.target.value; load(); });
        document.getElementById("sch-daily").addEventListener("click", () => { currentView = "daily"; load(); });
        document.getElementById("sch-weekly").addEventListener("click", () => { currentView = "weekly"; load(); });
        main.querySelectorAll("[data-slot-toggle]:not([disabled])").forEach((btn) => {
          btn.addEventListener("click", async () => {
            const isBlocked = btn.getAttribute("data-status") !== "BLOCKED";
            await apiFetch("/api/schedules/blocks/", {
              method: "POST", portal: "admin",
              body: {
                doctor: Number(btn.getAttribute("data-doc")),
                date: btn.getAttribute("data-date"),
                slot_time: btn.getAttribute("data-time"),
                is_blocked: isBlocked,
                reason: isBlocked ? "Blocked by Admin" : "",
              },
            });
            toast(`Slot ${isBlocked ? "blocked" : "opened"}.`, "success");
            load();
          });
        });
        main.querySelectorAll("[data-leave-doc]").forEach((btn) => {
          btn.addEventListener("click", () => {
            const docId = Number(btn.getAttribute("data-leave-doc"));
            const docName = btn.getAttribute("data-leave-name");
            openModal({
              title: `Add Leave — ${docName}`,
              bodyHtml: `
                <div class="space-y-3">
                  <div><label class="text-xs block mb-1">Start Date</label><input id="lv-s" type="date" value="${currentDate}" class="w-full rounded border-outline-variant text-sm" /></div>
                  <div><label class="text-xs block mb-1">End Date</label><input id="lv-e" type="date" value="${currentDate}" class="w-full rounded border-outline-variant text-sm" /></div>
                  <div><label class="text-xs block mb-1">Reason</label><input id="lv-r" type="text" placeholder="Medical leave / Conference" class="w-full rounded border-outline-variant text-sm" /></div>
                  <button id="lv-save" class="w-full py-2.5 rounded bg-primary text-on-primary text-sm font-medium">Save Leave</button>
                </div>`,
              onMount: (el, close) => {
                el.querySelector("#lv-save").addEventListener("click", async () => {
                  try {
                    await apiFetch("/api/schedules/leaves/", {
                      method: "POST", portal: "admin",
                      body: { doctor: docId, start_date: el.querySelector("#lv-s").value, end_date: el.querySelector("#lv-e").value, reason: el.querySelector("#lv-r").value || "Scheduled Leave" },
                    });
                    toast("Doctor leave added.", "success");
                    close();
                    load();
                  } catch (err) { toast(err.message, "error"); }
                });
              },
            });
          });
        });
      } catch (err) {
        toast(err.message, "error");
      }
    }
    load();
  }

  // ---------------- Payment Management ----------------
  async function initPaymentManagement() {
    const auth = requireAuth("admin", "ADMIN");
    if (!auth) return;
    hydrate(auth);
    const tbody = document.querySelector("table tbody");
    const statusSel = document.getElementById("pay-status-filter");
    const main = document.querySelector("main");
    if (!tbody) return;

    // Add export toolbar once
    if (main && !document.getElementById("hms-pay-exports")) {
      const bar = document.createElement("div");
      bar.id = "hms-pay-exports";
      bar.className = "flex flex-wrap gap-2 mb-4 justify-end";
      bar.innerHTML = `
        <button data-exp="csv" class="px-3 py-1.5 rounded border border-outline-variant bg-surface text-xs font-medium hover:bg-surface-light">Export CSV</button>
        <button data-exp="xlsx" class="px-3 py-1.5 rounded border border-outline-variant bg-surface text-xs font-medium hover:bg-surface-light">Export Excel</button>
        <button data-exp="pdf" class="px-3 py-1.5 rounded border border-outline-variant bg-surface text-xs font-medium hover:bg-surface-light">Export PDF</button>
      `;
      main.prepend(bar);
      bar.querySelectorAll("[data-exp]").forEach((b) => {
        b.addEventListener("click", () => download(`/api/payments/export/?format=${b.getAttribute("data-exp")}`, `payments.${b.getAttribute("data-exp")}`, "admin"));
      });
    }

    async function load() {
      const q = statusSel?.value && statusSel.value !== "all" ? `?status=${statusSel.value.toUpperCase()}` : "";
      try {
        const res = await apiFetch(`/api/payments/${q}`, { portal: "admin" });
        const rows = resultsOf(res);
        if (!rows.length) {
          tbody.innerHTML = `<tr><td colspan="8" class="px-4 py-8 text-center text-sm text-on-surface-muted">No payment records found.</td></tr>`;
          return;
        }
        tbody.innerHTML = rows.map((p) => `
          <tr class="hover:bg-surface-light/60 text-sm">
            <td class="px-3 py-3 font-mono text-xs">${esc(p.payment_code)}</td>
            <td class="px-3 py-3 font-mono text-xs">${esc(p.appointment_code)}</td>
            <td class="px-3 py-3">${esc(p.patient_name)}</td>
            <td class="px-3 py-3">${statusBadge(p.appointment_type)}</td>
            <td class="px-3 py-3 font-mono font-medium">${formatINR(p.amount)}</td>
            <td class="px-3 py-3">${statusBadge(p.payment_status)}</td>
            <td class="px-3 py-3 text-xs">${esc(p.verified_by_name || "—")}</td>
            <td class="px-3 py-3 whitespace-nowrap space-x-2">
              ${p.payment_status === "UNPAID" && !["CANCELLED", "REJECTED"].includes(p.booking_status) ? `<button data-verify="${p.id}" class="px-2.5 py-1 rounded bg-success text-on-success text-xs font-medium">Verify & Mark Paid</button>` : ""}
              ${p.receipt_number ? `<a href="/admin-panel/payments/receipt/?id=${p.id}" class="text-primary text-xs font-medium hover:underline">Receipt</a>` : ""}
            </td>
          </tr>
        `).join("");
        tbody.querySelectorAll("[data-verify]").forEach((btn) => {
          btn.addEventListener("click", async () => {
            try {
              const vr = await apiFetch(`/api/payments/${btn.getAttribute("data-verify")}/verify/`, { method: "POST", portal: "admin", body: {} });
              toast(vr.message, "success");
              load();
            } catch (err) {
              toast(err.message, "error");
            }
          });
        });
      } catch (err) {
        toast(err.message, "error");
      }
    }

    statusSel?.addEventListener("change", load);
    document.querySelectorAll("button").forEach((b) => {
      if (b.textContent.toLowerCase().includes("unpaid only")) {
        b.addEventListener("click", () => {
          if (statusSel) statusSel.value = "UNPAID";
          load();
        });
      }
    });
    load();
  }

  // ---------------- Payment Receipt ----------------
  async function initPaymentReceipt() {
    const auth = requireAuth("admin", "ADMIN");
    if (!auth) return;
    const id = qs("id");
    const main = document.querySelector("main") || document.body;
    if (!id) return;
    try {
      const res = await apiFetch(`/api/payments/${id}/receipt/`, { portal: "admin" });
      const r = res.receipt;
      const p = r.payment;
      main.innerHTML = `
        <div class="max-w-2xl mx-auto my-8 bg-surface border border-outline-variant rounded-xl p-8 space-y-6 print:border-0">
          <div class="flex items-start justify-between border-b border-outline-variant pb-4">
            <div>
              <h1 class="font-headline text-2xl text-primary">${esc(r.hospital_name)}</h1>
              <p class="text-xs text-on-surface-muted">${esc(r.hospital_address)}</p>
              <p class="text-xs text-on-surface-muted">${esc(r.hospital_phone)} · ${esc(r.hospital_email)}</p>
            </div>
            <div class="text-right">
              <p class="text-xs uppercase font-semibold text-on-surface-muted">Official Receipt</p>
              <p class="font-mono text-base font-bold text-on-surface">${esc(p.receipt_number || "UNVERIFIED")}</p>
              ${statusBadge(p.payment_status)}
            </div>
          </div>
          <div class="grid grid-cols-2 gap-4 text-sm">
            <div><span class="text-xs text-on-surface-muted block">Patient</span><strong>${esc(p.patient_name)}</strong> (${esc(p.patient_code)})</div>
            <div><span class="text-xs text-on-surface-muted block">Appointment</span><strong class="font-mono">${esc(p.appointment_code)}</strong></div>
            <div><span class="text-xs text-on-surface-muted block">Speciality & Doctor</span><strong>${esc(p.speciality_name)} · ${esc(p.doctor_name)}</strong></div>
            <div><span class="text-xs text-on-surface-muted block">Date & Time</span><strong>${formatDate(p.appointment_date)} · ${esc(p.appointment_time)}</strong></div>
            <div><span class="text-xs text-on-surface-muted block">Payment Method</span><strong>Offline at Hospital Reception</strong></div>
            <div><span class="text-xs text-on-surface-muted block">Verified By</span><strong>${esc(p.verified_by_name || "Pending")}</strong></div>
          </div>
          <div class="bg-surface-light border border-outline-variant rounded-lg p-4 flex items-center justify-between">
            <span class="text-sm font-medium text-on-surface">Total Amount</span>
            <span class="font-mono text-2xl font-bold text-primary">${formatINR(p.amount)}</span>
          </div>
          <div class="flex flex-wrap gap-3 justify-between print:hidden">
            <a href="/admin-panel/payments/" class="px-4 py-2 rounded border border-outline-variant text-sm">Back to Payments</a>
            <div class="flex gap-2">
              <button onclick="window.print()" class="px-4 py-2 rounded border border-outline-variant text-sm">Print</button>
              <button id="rcp-pdf" class="px-4 py-2 rounded bg-primary text-on-primary text-sm font-medium">Download PDF</button>
            </div>
          </div>
        </div>
      `;
      document.getElementById("rcp-pdf")?.addEventListener("click", () => download(`/api/payments/${id}/receipt/pdf/`, `${p.receipt_number || p.payment_code}.pdf`, "admin"));
    } catch (err) {
      toast(err.message, "error");
    }
  }

  // ---------------- Revenue Reports ----------------
  async function initRevenueReports() {
    const auth = requireAuth("admin", "ADMIN");
    if (!auth) return;
    hydrate(auth);
    const main = document.querySelector("main");
    if (!main) return;

    async function load(start = "", end = "") {
      const q = new URLSearchParams();
      if (start) q.set("start_date", start);
      if (end) q.set("end_date", end);
      try {
        const res = await apiFetch(`/api/reports/revenue/?${q.toString()}`, { portal: "admin" });
        const sum = res.summary || {};
        const bySpec = Object.entries(sum.by_speciality || {}).map(([label, val]) => ({ label, val }));
        const byType = Object.entries(sum.by_booking_type || {}).map(([label, val]) => ({ label, val }));
        main.innerHTML = `
          <div class="space-y-6">
            <div class="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h1 class="font-headline text-headline-md text-on-surface">Revenue Reports</h1>
                <p class="text-sm text-on-surface-muted">Verified offline payments only (unpaid/rejected excluded)</p>
              </div>
              <div class="flex flex-wrap items-center gap-2">
                <input id="rev-s" type="date" value="${start}" class="rounded border-outline-variant text-xs" />
                <input id="rev-e" type="date" value="${end}" class="rounded border-outline-variant text-xs" />
                <button id="rev-filter" class="px-3 py-1.5 rounded bg-primary text-on-primary text-xs font-medium">Filter</button>
                <button data-exp="csv" class="px-3 py-1.5 rounded border border-outline-variant bg-surface text-xs">CSV</button>
                <button data-exp="xlsx" class="px-3 py-1.5 rounded border border-outline-variant bg-surface text-xs">Excel</button>
                <button data-exp="pdf" class="px-3 py-1.5 rounded border border-outline-variant bg-surface text-xs">PDF</button>
              </div>
            </div>
            <div class="bg-surface border border-outline-variant rounded-lg p-6">
              <p class="text-xs text-on-surface-muted uppercase">Total Collected Revenue</p>
              <p class="font-mono text-4xl font-bold text-primary mt-1">${formatINR(sum.total_verified_revenue)}</p>
              <p class="text-xs text-on-surface-muted mt-1">${sum.verified_count || 0} verified offline transactions</p>
            </div>
            <div class="grid grid-cols-1 md:grid-cols-2 gap-6">
              <section class="bg-surface border border-outline-variant rounded-lg p-5">
                <h2 class="font-title text-title-sm mb-4">Revenue by Speciality</h2>
                ${renderBarChart(bySpec, "val", "label", formatINR, "#087F8C")}
              </section>
              <section class="bg-surface border border-outline-variant rounded-lg p-5">
                <h2 class="font-title text-title-sm mb-4">Revenue by Booking Type</h2>
                ${renderBarChart(byType, "val", "label", formatINR, "#36A889")}
              </section>
            </div>
            <section class="bg-surface border border-outline-variant rounded-lg overflow-hidden">
              <div class="overflow-x-auto"><table class="w-full text-left text-sm">
                <thead class="bg-surface-light text-xs uppercase text-on-surface-muted"><tr>${(res.headers || []).map((h) => `<th class="px-4 py-3">${esc(h)}</th>`).join("")}</tr></thead>
                <tbody class="divide-y divide-outline-variant">
                  ${(res.rows || []).length ? res.rows.map((r) => `<tr>${r.map((c, i) => `<td class="px-4 py-2.5 ${i === r.length - 1 ? "font-mono font-medium" : ""}">${esc(i === r.length - 1 ? formatINR(c) : c)}</td>`).join("")}</tr>`).join("") : `<tr><td colspan="7" class="px-4 py-8 text-center text-on-surface-muted">No verified revenue records in selected range.</td></tr>`}
                </tbody>
              </table></div>
            </section>
          </div>
        `;
        document.getElementById("rev-filter").addEventListener("click", () => load(document.getElementById("rev-s").value, document.getElementById("rev-e").value));
        main.querySelectorAll("[data-exp]").forEach((b) => b.addEventListener("click", () => {
          const fmt = b.getAttribute("data-exp");
          const s = document.getElementById("rev-s").value;
          const e = document.getElementById("rev-e").value;
          download(`/api/reports/revenue/?export=${fmt}&start_date=${s}&end_date=${e}`, `revenue_report.${fmt}`, "admin");
        }));
      } catch (err) { toast(err.message, "error"); }
    }
    load();
  }

  // ---------------- Reports & Analytics ----------------
  async function initReportsAnalytics() {
    const auth = requireAuth("admin", "ADMIN");
    if (!auth) return;
    hydrate(auth);
    const main = document.querySelector("main");
    if (!main) return;

    let reportType = "doctors";
    async function load() {
      try {
        const [dashRes, repRes] = await Promise.all([
          apiFetch("/api/dashboard/admin/", { portal: "admin" }),
          apiFetch(`/api/reports/${reportType}/`, { portal: "admin" }),
        ]);
        const an = dashRes.analytics;
        main.innerHTML = `
          <div class="space-y-6">
            <div class="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h1 class="font-headline text-headline-md text-on-surface">Reports & Analytics</h1>
                <p class="text-sm text-on-surface-muted">Generate & export real database reports (CSV, Excel, PDF)</p>
              </div>
              <div class="flex flex-wrap items-center gap-2">
                <select id="rep-type" class="rounded border-outline-variant text-sm">
                  <option value="patients" ${reportType === "patients" ? "selected" : ""}>Patient Reports</option>
                  <option value="appointments" ${reportType === "appointments" ? "selected" : ""}>Appointment Reports</option>
                  <option value="doctors" ${reportType === "doctors" ? "selected" : ""}>Doctor Reports</option>
                  <option value="emergency" ${reportType === "emergency" ? "selected" : ""}>Emergency Reports</option>
                  <option value="payments" ${reportType === "payments" ? "selected" : ""}>Payment Reports</option>
                  <option value="specialities" ${reportType === "specialities" ? "selected" : ""}>Speciality Reports</option>
                </select>
                <button data-exp="csv" class="px-3 py-2 rounded border border-outline-variant bg-surface text-xs font-medium">CSV</button>
                <button data-exp="xlsx" class="px-3 py-2 rounded border border-outline-variant bg-surface text-xs font-medium">Excel</button>
                <button data-exp="pdf" class="px-3 py-2 rounded border border-outline-variant bg-surface text-xs font-medium">PDF</button>
              </div>
            </div>
            <div class="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <section class="bg-surface border border-outline-variant rounded-lg p-5">
                <h2 class="font-title text-title-sm mb-3">Monthly Appointments</h2>
                ${renderBarChart(an.monthly_appointments, "count", "month", null, "#087F8C")}
              </section>
              <section class="bg-surface border border-outline-variant rounded-lg p-5">
                <h2 class="font-title text-title-sm mb-3">Patient Registration Growth</h2>
                ${renderBarChart(an.patient_growth, "count", "month", null, "#36A889")}
              </section>
            </div>
            <section class="bg-surface border border-outline-variant rounded-lg overflow-hidden">
              <div class="p-4 border-b border-outline-variant"><h2 class="font-title text-title-sm">${esc(repRes.title)} (${repRes.count})</h2></div>
              <div class="overflow-x-auto"><table class="w-full text-left text-xs">
                <thead class="bg-surface-light uppercase text-on-surface-muted"><tr>${(repRes.headers || []).map((h) => `<th class="px-3 py-2.5">${esc(h)}</th>`).join("")}</tr></thead>
                <tbody class="divide-y divide-outline-variant">
                  ${(repRes.rows || []).length ? repRes.rows.map((r) => `<tr>${r.map((c) => `<td class="px-3 py-2.5">${esc(c)}</td>`).join("")}</tr>`).join("") : `<tr><td colspan="${(repRes.headers || []).length || 1}" class="px-4 py-8 text-center text-on-surface-muted">No rows found.</td></tr>`}
                </tbody>
              </table></div>
            </section>
          </div>
        `;
        document.getElementById("rep-type").addEventListener("change", (e) => { reportType = e.target.value; load(); });
        main.querySelectorAll("[data-exp]").forEach((b) => b.addEventListener("click", () => download(`/api/reports/${reportType}/?export=${b.getAttribute("data-exp")}`, `${reportType}_report.${b.getAttribute("data-exp")}`, "admin")));
      } catch (err) { toast(err.message, "error"); }
    }
    load();
  }

  // ---------------- Notification Centre ----------------
  async function initNotificationCentre() {
    const auth = requireAuth("admin", "ADMIN");
    if (!auth) return;
    hydrate(auth);
    const main = document.querySelector("main");
    if (!main) return;

    async function load() {
      try {
        const res = await apiFetch("/api/notifications/", { portal: "admin" });
        const items = resultsOf(res);
        main.innerHTML = `
          <div class="max-w-4xl space-y-5">
            <div class="flex items-center justify-between">
              <h1 class="font-headline text-headline-md text-on-surface">Notification Centre</h1>
              <button id="adm-read-all" class="px-4 py-2 rounded border border-outline-variant bg-surface text-sm font-medium hover:bg-surface-light">Mark All as Read</button>
            </div>
            <div class="space-y-3">
              ${!items.length ? `<div class="bg-surface border border-outline-variant rounded-lg p-8 text-center text-sm text-on-surface-muted">No notifications.</div>` : items.map((n) => `
                <article class="bg-surface border ${n.is_read ? "border-outline-variant" : "border-primary bg-primary-container/15"} rounded-lg p-4 flex items-start justify-between gap-4">
                  <div>
                    <h3 class="font-title text-sm font-semibold text-on-surface">${esc(n.title)}</h3>
                    <p class="text-sm text-on-surface-muted">${esc(n.message)}</p>
                    <p class="text-xs text-on-surface-muted/80 mt-1">${formatDateTime(n.created_at)}</p>
                  </div>
                  ${!n.is_read ? `<button data-read="${n.id}" class="text-xs text-primary font-medium hover:underline shrink-0">Mark Read</button>` : ""}
                </article>
              `).join("")}
            </div>
          </div>
        `;
        document.getElementById("adm-read-all")?.addEventListener("click", async () => {
          await apiFetch("/api/notifications/read-all/", { method: "PATCH", portal: "admin" });
          toast("All notifications marked as read.", "success");
          load();
          hydrate(auth);
        });
        main.querySelectorAll("[data-read]").forEach((b) => b.addEventListener("click", async () => {
          await apiFetch(`/api/notifications/${b.getAttribute("data-read")}/read/`, { method: "PATCH", portal: "admin" });
          load();
          hydrate(auth);
        }));
      } catch (err) { toast(err.message, "error"); }
    }
    load();
  }

  // ---------------- Admin Profile ----------------
  async function initAdminProfile() {
    const auth = requireAuth("admin", "ADMIN");
    if (!auth) return;
    hydrate(auth);
    const main = document.querySelector("main");
    if (!main) return;
    try {
      const res = await apiFetch("/api/auth/me/", { portal: "admin" });
      const u = res.user;
      main.innerHTML = `
        <div class="max-w-2xl space-y-6">
          <h1 class="font-headline text-headline-md text-on-surface">Admin Profile</h1>
          <form id="adm-prof-form" class="bg-surface border border-outline-variant rounded-lg p-6 space-y-4">
            <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div><label class="text-xs block mb-1">Full Name</label><input name="full_name" type="text" value="${esc(u.full_name)}" class="w-full rounded border-outline-variant text-sm" /></div>
              <div><label class="text-xs block mb-1">Email</label><input name="email" type="email" value="${esc(u.email)}" class="w-full rounded border-outline-variant text-sm" /></div>
              <div><label class="text-xs block mb-1">Mobile Number</label><input name="mobile_number" type="tel" value="${esc(u.mobile_number)}" class="w-full rounded border-outline-variant text-sm" /></div>
              <div><label class="text-xs block mb-1">Designation</label><input name="designation" type="text" value="${esc(u.designation)}" class="w-full rounded border-outline-variant text-sm" /></div>
            </div>
            <button type="submit" class="px-5 py-2.5 rounded bg-primary text-on-primary text-sm font-medium">Save Profile</button>
          </form>
          <form id="adm-pw-form" class="bg-surface border border-outline-variant rounded-lg p-6 space-y-4">
            <h2 class="font-title text-title-md">Change Password</h2>
            <input name="current_password" type="password" placeholder="Current Password" class="w-full rounded border-outline-variant text-sm" />
            <input name="new_password" type="password" placeholder="New Password" class="w-full rounded border-outline-variant text-sm" />
            <input name="confirm_password" type="password" placeholder="Confirm New Password" class="w-full rounded border-outline-variant text-sm" />
            <button type="submit" class="px-5 py-2.5 rounded bg-secondary text-on-secondary text-sm font-medium">Update Password</button>
          </form>
        </div>
      `;
      document.getElementById("adm-prof-form").addEventListener("submit", async (e) => {
        e.preventDefault();
        const f = e.target;
        const r = await apiFetch("/api/auth/me/", {
          method: "PATCH", portal: "admin",
          body: { full_name: f.full_name.value.trim(), email: f.email.value.trim(), mobile_number: f.mobile_number.value.trim(), designation: f.designation.value.trim() },
        });
        setAuth("admin", { tokens: auth.tokens, user: r.user });
        toast("Admin profile updated.", "success");
      });
      document.getElementById("adm-pw-form").addEventListener("submit", async (e) => {
        e.preventDefault();
        const f = e.target;
        try {
          const ch = await apiFetch("/api/auth/change-password/", {
            method: "POST", portal: "admin",
            body: { current_password: f.current_password.value, new_password: f.new_password.value, confirm_password: f.confirm_password.value },
          });
          if (ch.tokens) setAuth("admin", { tokens: ch.tokens, user: auth.user });
          f.reset();
          toast("Password updated.", "success");
        } catch (err) { toast(err.message, "error"); }
      });
    } catch (err) { toast(err.message, "error"); }
  }

  // ---------------- Admin Settings ----------------
  async function initAdminSettings() {
    const auth = requireAuth("admin", "ADMIN");
    if (!auth) return;
    hydrate(auth);
    const main = document.querySelector("main");
    if (!main) return;
    try {
      const [hRes, logRes] = await Promise.all([
        apiFetch("/api/hospital/", { portal: "admin" }),
        apiFetch("/api/auth/audit-logs/?page_size=15", { portal: "admin" }),
      ]);
      const h = hRes.hospital;
      const logs = resultsOf(logRes);
      main.innerHTML = `
        <div class="max-w-4xl space-y-6">
          <h1 class="font-headline text-headline-md text-on-surface">Hospital & System Settings</h1>
          <form id="hms-settings-form" class="bg-surface border border-outline-variant rounded-lg p-6 space-y-4">
            <h2 class="font-title text-title-md">Hospital Identity & Contact</h2>
            <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div><label class="text-xs block mb-1">Hospital Name</label><input name="name" value="${esc(h.name)}" class="w-full rounded border-outline-variant text-sm" /></div>
              <div><label class="text-xs block mb-1">Email</label><input name="email" type="email" value="${esc(h.email)}" class="w-full rounded border-outline-variant text-sm" /></div>
              <div><label class="text-xs block mb-1">Contact Number</label><input name="contact_number" value="${esc(h.contact_number)}" class="w-full rounded border-outline-variant text-sm" /></div>
              <div><label class="text-xs block mb-1">Emergency Contact (24/7)</label><input name="emergency_contact_number" value="${esc(h.emergency_contact_number)}" class="w-full rounded border-outline-variant text-sm" /></div>
              <div class="sm:col-span-2"><label class="text-xs block mb-1">Address</label><input name="address" value="${esc(h.address)}" class="w-full rounded border-outline-variant text-sm" /></div>
              <div><label class="text-xs block mb-1">City</label><input name="city" value="${esc(h.city)}" class="w-full rounded border-outline-variant text-sm" /></div>
              <div><label class="text-xs block mb-1">State</label><input name="state" value="${esc(h.state)}" class="w-full rounded border-outline-variant text-sm" /></div>
              <div><label class="text-xs block mb-1">PIN Code</label><input name="pin_code" value="${esc(h.pin_code)}" class="w-full rounded border-outline-variant text-sm" /></div>
              <div><label class="text-xs block mb-1">Google Maps URL</label><input name="google_maps_url" value="${esc(h.google_maps_url)}" class="w-full rounded border-outline-variant text-sm" /></div>
              <div><label class="text-xs block mb-1">Latitude</label><input name="latitude" value="${esc(h.latitude)}" class="w-full rounded border-outline-variant text-sm" /></div>
              <div><label class="text-xs block mb-1">Longitude</label><input name="longitude" value="${esc(h.longitude)}" class="w-full rounded border-outline-variant text-sm" /></div>
              <div><label class="text-xs block mb-1">Advance Fee (₹)</label><input name="advance_appointment_fee" type="number" value="${esc(h.advance_appointment_fee)}" class="w-full rounded border-outline-variant text-sm" /></div>
              <div><label class="text-xs block mb-1">Emergency Fee (₹)</label><input name="emergency_appointment_fee" type="number" value="${esc(h.emergency_appointment_fee)}" class="w-full rounded border-outline-variant text-sm" /></div>
              <div><label class="text-xs block mb-1">Advance Min Days</label><input name="advance_min_days" type="number" value="${esc(h.advance_min_days)}" class="w-full rounded border-outline-variant text-sm" /></div>
              <div><label class="text-xs block mb-1">Availability</label><input name="availability_hours" value="${esc(h.availability_hours)}" class="w-full rounded border-outline-variant text-sm" /></div>
            </div>
            <button type="submit" class="px-5 py-2.5 rounded bg-primary text-on-primary text-sm font-medium">Save Settings</button>
          </form>

          <section class="bg-surface border border-outline-variant rounded-lg overflow-hidden">
            <div class="p-4 border-b border-outline-variant"><h2 class="font-title text-title-md">Recent Audit History</h2></div>
            <div class="overflow-x-auto"><table class="w-full text-left text-xs">
              <thead class="bg-surface-light uppercase text-on-surface-muted"><tr><th class="px-4 py-2.5">Timestamp</th><th class="px-4 py-2.5">Administrator</th><th class="px-4 py-2.5">Action</th><th class="px-4 py-2.5">Description</th></tr></thead>
              <tbody class="divide-y divide-outline-variant">
                ${logs.length ? logs.map((l) => `<tr><td class="px-4 py-2 whitespace-nowrap">${formatDateTime(l.created_at)}</td><td class="px-4 py-2">${esc(l.actor_name)}</td><td class="px-4 py-2 font-mono">${esc(l.action)}</td><td class="px-4 py-2">${esc(l.description)}</td></tr>`).join("") : `<tr><td colspan="4" class="px-4 py-6 text-center text-on-surface-muted">No audit logs yet.</td></tr>`}
              </tbody>
            </table></div>
          </section>
        </div>
      `;
      document.getElementById("hms-settings-form").addEventListener("submit", async (e) => {
        e.preventDefault();
        const fd = new FormData(e.target);
        const body = Object.fromEntries(fd.entries());
        try {
          await apiFetch("/api/hospital/", { method: "PATCH", portal: "admin", body });
          toast("Hospital settings saved.", "success");
        } catch (err) { toast(err.message, "error"); }
      });
    } catch (err) { toast(err.message, "error"); }
  }

  window.HMS_ADMIN_INIT = function (page) {
    switch (page) {
      case "admin_login": return initAdminLogin();
      case "admin_dashboard": return initAdminDashboard();
      case "patient_management": return initPatientManagement();
      case "patient_details": return initPatientDetails();
      case "doctor_management": return initDoctorManagement();
      case "add_edit_doctor": return initAddEditDoctor();
      case "speciality_management": return initSpecialityManagement();
      case "appointment_management": return initAppointmentManagement();
      case "appointment_details": return initAppointmentDetails();
      case "emergency_appointment_management": return initEmergencyManagement();
      case "schedule_management": return initScheduleManagement();
      case "payment_management": return initPaymentManagement();
      case "payment_receipt": return initPaymentReceipt();
      case "revenue_reports": return initRevenueReports();
      case "reports_and_analytics": return initReportsAnalytics();
      case "notification_centre": return initNotificationCentre();
      case "admin_profile": return initAdminProfile();
      case "admin_settings": return initAdminSettings();
    }
  };
})();
