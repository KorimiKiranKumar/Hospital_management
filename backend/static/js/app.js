/**
 * Medicare Plus Hospital — Frontend Integration Layer
 * Connects all Stitch Public & Patient Portal screens to Django REST APIs.
 */
(function () {
  "use strict";

  const {
    apiFetch, getAuth, setAuth, requireAuth, logout, toast, openModal,
    esc, formatINR, formatDate, formatDateTime, statusBadge, qs, resultsOf, download,
  } = window.HMS;

  const PAGE = document.body.getAttribute("data-hms-page") || "";

  // ---------------- Shared UI Wiring ----------------
  function initSharedUI() {
    // Mobile menu drawer toggle
    const menuBtn = document.getElementById("mobile-menu-btn") || document.querySelector("header button[aria-label*='menu' i], header button");
    const mobileMenu = document.getElementById("mobile-menu") || document.getElementById("patient-sidebar") || document.getElementById("admin-sidebar");
    if (menuBtn && mobileMenu && menuBtn.textContent.includes("menu")) {
      menuBtn.addEventListener("click", () => {
        if (mobileMenu.hasAttribute("hidden")) {
          mobileMenu.removeAttribute("hidden");
        } else if (mobileMenu.classList.contains("hidden")) {
          mobileMenu.classList.remove("hidden");
          mobileMenu.classList.add("fixed", "inset-y-0", "left-0", "z-50", "flex");
        } else if (mobileMenu.id === "mobile-menu") {
          mobileMenu.setAttribute("hidden", "");
        } else {
          mobileMenu.classList.add("hidden");
          mobileMenu.classList.remove("fixed", "inset-y-0", "left-0", "z-50", "flex");
        }
      });
    }

    // Password eye toggle buttons
    document.querySelectorAll("button").forEach((btn) => {
      if (btn.textContent.trim() === "visibility" || btn.textContent.trim() === "visibility_off") {
        btn.type = "button";
        btn.addEventListener("click", () => {
          const wrap = btn.closest("div");
          const inp = wrap ? wrap.querySelector("input[type='password'], input[type='text']") : null;
          if (!inp) return;
          const isPw = inp.type === "password";
          inp.type = isPw ? "text" : "password";
          const icon = btn.querySelector(".material-symbols-outlined") || btn;
          icon.textContent = isPw ? "visibility_off" : "visibility";
        });
      }
    });

    // Logout links in sidebars
    document.querySelectorAll("a[href='/login/'], a[href='/admin-panel/login/']").forEach((a) => {
      const txt = a.textContent.toLowerCase();
      if (txt.includes("logout") || txt.includes("sign out")) {
        a.addEventListener("click", (e) => {
          e.preventDefault();
          const portal = a.getAttribute("href").includes("admin-panel") ? "admin" : "patient";
          logout(portal);
        });
      }
    });
  }

  function applyPatientAvatar(url, fullName) {
    if (!url) return;
    document.querySelectorAll("header a[href='/patient/profile/'] img, #prof-header-img").forEach((img) => {
      if (img.getAttribute("src") !== url) img.src = url;
      if (fullName) img.alt = fullName;
    });
  }

  function hydrateSidebarUser(auth, portal) {
    if (!auth || !auth.user) return;
    // Replace placeholder patient/admin names in header & sidebar
    const nameTargets = document.querySelectorAll("[data-user-name], aside p, header span");
    nameTargets.forEach((el) => {
      if (el.children.length > 0) return;
      const t = el.textContent.trim();
      if (portal === "patient" && (t === "Ananya Sharma" || t === "Patient Name" || t === "Patient")) {
        el.textContent = auth.user.full_name;
      }
      if (portal === "admin" && (t === "Vikram Malhotra" || t === "Admin Name")) {
        el.textContent = auth.user.full_name;
      }
    });
    // Sync patient profile photo immediately from cache, then refresh from backend
    if (portal === "patient") {
      if (auth.user.profile_image_url) {
        applyPatientAvatar(auth.user.profile_image_url, auth.user.full_name);
      }
      apiFetch("/api/patients/me/", { portal: "patient", noRedirect: true })
        .then((res) => {
          const p = res && res.patient;
          if (!p) return;
          applyPatientAvatar(p.profile_image_url, p.full_name);
          const headerName = document.querySelector("header a[href='/patient/profile/'] span");
          if (headerName) headerName.textContent = p.full_name || auth.user.full_name;
          if (
            auth.user.profile_image_url !== p.profile_image_url ||
            auth.user.full_name !== p.full_name
          ) {
            auth.user.profile_image_url = p.profile_image_url;
            auth.user.full_name = p.full_name;
            setAuth("patient", auth);
          }
        })
        .catch(() => {});
    }
    // Live unread notification count badge (remove any stale static pill when count === 0)
    apiFetch("/api/notifications/unread-count/", { portal, noRedirect: true })
      .then((res) => {
        const count = res.unread_count || 0;
        document.querySelectorAll("aside a[href$='/notifications/']").forEach((a) => {
          let badge = a.querySelector(".hms-notif-badge");
          if (count > 0) {
            if (!badge) {
              badge = document.createElement("span");
              badge.className = "hms-notif-badge ml-auto inline-flex items-center justify-center min-w-[20px] h-5 px-1.5 rounded-full bg-error text-on-error text-[11px] font-semibold";
              a.appendChild(badge);
            }
            badge.textContent = count > 99 ? "99+" : String(count);
          } else if (badge) {
            badge.remove();
          }
        });
      })
      .catch(() => {});
  }

  function replacePlaceholderText(root, replacements) {
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    let node;
    while ((node = walker.nextNode())) {
      let val = node.nodeValue;
      let changed = false;
      for (const [needle, rep] of replacements) {
        if (val.includes(needle)) {
          val = val.split(needle).join(rep);
          changed = true;
        }
      }
      if (changed) node.nodeValue = val;
    }
  }

  // ---------------- Public Homepage ----------------
  async function initPublicHomepage() {
    try {
      const [hRes, sRes, dRes] = await Promise.all([
        apiFetch("/api/hospital/", { skipAuth: true }),
        apiFetch("/api/specialities/", { skipAuth: true }),
        apiFetch("/api/doctors/?available=true", { skipAuth: true }),
      ]);
      const h = hRes.hospital;
      if (h) {
        replacePlaceholderText(document.body, [
          ["[Enter Actual Hospital Address]", h.full_address],
          ["[Enter Hospital Phone Number]", h.contact_number],
          ["[Enter Hospital Email]", h.email],
          ["[Enter Emergency Number]", h.emergency_contact_number],
        ]);
        document.querySelectorAll('a[href*="maps.google.com"]').forEach((a) => {
          a.href = h.google_maps_url || `https://maps.google.com/?q=${h.latitude},${h.longitude}`;
        });
        // Update emergency contact phone & availability clearly
        const emgPhoneEl = document.getElementById("hms-contact-emergency-phone");
        if (emgPhoneEl && h.emergency_contact_number) {
          emgPhoneEl.textContent = `Emergency Hotline: ${h.emergency_contact_number}`;
        }
        const emgHoursEl = document.getElementById("hms-contact-emergency-hours");
        if (emgHoursEl && h.availability_hours) {
          emgHoursEl.textContent = `${h.emergency_availability || "Available 24/7"} (${h.availability_hours})`;
        }
        const footerEmgEl = document.getElementById("hms-footer-emergency-phone");
        if (footerEmgEl && h.emergency_contact_number) {
          footerEmgEl.textContent = h.emergency_contact_number;
        }
        // Replace ONLY the right-hand map card (#hms-hospital-map), preserving the Contact & Location column
        const mapBox = document.getElementById("hms-hospital-map") || document.querySelector("#contact .lg\\:col-span-7");
        if (mapBox) {
          const mapsUrl = h.google_maps_url || `https://maps.google.com/?q=${h.latitude},${h.longitude}`;
          mapBox.innerHTML = `
            <span class="inline-flex items-center justify-center w-14 h-14 rounded-full bg-primary-container text-on-primary-container shrink-0">
              <span class="material-symbols-outlined" style="font-size:28px;" aria-hidden="true">location_on</span>
            </span>
            <h3 class="font-title text-title-lg text-on-surface">${esc(h.name)}</h3>
            <p class="font-body text-body-md text-on-surface-muted max-w-md">${esc(h.full_address)}</p>
            <p class="font-mono text-mono-sm text-on-surface-muted tabular-nums">Lat: ${esc(h.latitude)} &middot; Lng: ${esc(h.longitude)}</p>
            <p class="font-body text-body-sm text-success font-medium">${esc(h.availability_hours)} &middot; ${esc(h.emergency_availability)}</p>
            <a href="${esc(mapsUrl)}" target="_blank" rel="noopener noreferrer"
               class="mt-1 inline-flex items-center gap-2 px-5 py-2.5 rounded bg-primary text-on-primary hover:bg-secondary transition-colors font-label text-label-lg whitespace-nowrap">
              <span class="material-symbols-outlined" style="font-size:18px;" aria-hidden="true">directions</span>
              <span>Open in Google Maps</span>
            </a>
          `;
        }
        // Rewrite tel: links
        document.querySelectorAll("a[href^='tel:']").forEach((a) => {
          a.href = `tel:${h.emergency_contact_number.replace(/\s+/g, "")}`;
        });
      }

      // Dynamically render speciality timings & descriptions
      const specs = resultsOf(sRes);
      const specSection = document.getElementById("specialities");
      if (specSection && specs.length) {
        specs.forEach((sp) => {
          const card = Array.from(specSection.querySelectorAll("article, div.rounded-lg, div.border")).find(
            (el) => el.querySelector("h3") && el.querySelector("h3").textContent.toLowerCase().includes(sp.slug)
          );
          if (!card) return;
          const desc = card.querySelector("p");
          if (desc && sp.description) desc.textContent = sp.description;
          const timeNode = Array.from(card.querySelectorAll("p, span")).find(
            (el) => el.children.length === 0 && (el.textContent.includes("AM") || el.textContent.includes("PM"))
          );
          if (timeNode) timeNode.textContent = `${sp.working_days}: ${sp.timings_display}`;
        });
      }

      // Dynamically render doctor cards
      const doctors = resultsOf(dRes);
      const docsSection = document.getElementById("doctors");
      if (docsSection && doctors.length) {
        const grid = docsSection.querySelector(".grid");
        if (grid) {
          grid.innerHTML = doctors.map((d) => `
            <article class="bg-surface border border-outline-variant rounded-lg overflow-hidden shadow-sm flex flex-col">
              <div class="aspect-[4/3] bg-surface-light overflow-hidden">
                <img src="${esc(d.profile_image_url)}" alt="${esc(d.full_name)}" class="w-full h-full object-cover object-top" />
              </div>
              <div class="p-6 flex flex-col gap-3 flex-1">
                <div class="flex items-center justify-between gap-2">
                  <span class="hms-badge ${d.speciality_slug === "cardiology" ? "hms-badge-blue" : "hms-badge-green"}">${esc(d.speciality_name)}</span>
                  ${statusBadge(d.availability_status)}
                </div>
                <h3 class="font-title text-title-lg text-on-surface">${esc(d.full_name)}</h3>
                <p class="font-body text-body-sm text-on-surface-muted">${esc(d.qualification)} · ${esc(d.experience_years)} yrs experience</p>
                <p class="font-body text-body-sm text-on-surface-muted flex items-center gap-1.5">
                  <span class="material-symbols-outlined text-primary" style="font-size:16px;">schedule</span>
                  ${esc(d.timings_label)}
                </p>
                <a href="/patient/book-appointment/?speciality=${esc(d.speciality_slug)}&doctor=${d.id}"
                   class="mt-auto inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded bg-primary text-on-primary hover:bg-secondary transition-colors font-label text-label-lg">
                  Book Consultation
                </a>
              </div>
            </article>
          `).join("");
        }
      }
    } catch (err) {
      console.warn("Homepage API hydrate warning:", err);
    }
  }

  // ---------------- Patient Login ----------------
  function initPatientLogin() {
    const form = document.querySelector("form");
    if (!form) return;
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const inputs = form.querySelectorAll("input");
      const idInput = inputs[0];
      const pwInput = document.getElementById("login-pw") || inputs[1];
      const btn = form.querySelector("button[type='submit']") || form.querySelector("button:last-of-type");

      const identifier = (idInput.value || "").trim();
      const password = pwInput.value || "";
      if (!identifier || !password) {
        toast("Please enter your email/mobile number and password.", "warning");
        return;
      }

      if (btn) btn.classList.add("hms-btn-loading");
      try {
        const res = await apiFetch("/api/auth/login/", {
          method: "POST",
          body: { identifier, password },
          skipAuth: true,
        });
        setAuth("patient", { tokens: res.tokens, user: res.user });
        toast("Signed in successfully!", "success");
        const nextUrl = qs("next");
        window.location.href = nextUrl && nextUrl.startsWith("/patient/") ? nextUrl : "/patient/dashboard/";
      } catch (err) {
        toast(err.message, "error");
      } finally {
        if (btn) btn.classList.remove("hms-btn-loading");
      }
    });
  }

  // ---------------- Patient Registration ----------------
  function initPatientRegistration() {
    const form = document.querySelector("form");
    if (!form) return;
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const payload = {
        full_name: (document.getElementById("reg-name")?.value || "").trim(),
        date_of_birth: document.getElementById("reg-dob")?.value || "",
        gender: (document.getElementById("reg-gender")?.value || "").toUpperCase(),
        mobile_number: (document.getElementById("reg-mobile")?.value || "").trim(),
        email: (document.getElementById("reg-email")?.value || "").trim(),
        password: document.getElementById("reg-password")?.value || "",
        confirm_password: document.getElementById("reg-confirm")?.value || "",
        address: (document.getElementById("reg-address")?.value || "").trim(),
      };
      const terms = document.getElementById("reg-terms");
      if (terms && !terms.checked) {
        toast("Please accept the terms and conditions.", "warning");
        return;
      }
      if (payload.password !== payload.confirm_password) {
        toast("Passwords do not match.", "error");
        return;
      }
      if (!payload.gender) {
        toast("Please select your gender.", "warning");
        return;
      }
      const btn = form.querySelector("button[type='submit']");
      if (btn) btn.classList.add("hms-btn-loading");
      try {
        const res = await apiFetch("/api/auth/register/", {
          method: "POST",
          body: payload,
          skipAuth: true,
        });
        setAuth("patient", { tokens: res.tokens, user: res.user });
        toast("Account created successfully! Redirecting...", "success");
        setTimeout(() => { window.location.href = "/patient/dashboard/"; }, 400);
      } catch (err) {
        toast(err.message, "error");
      } finally {
        if (btn) btn.classList.remove("hms-btn-loading");
      }
    });
  }

  // ---------------- Forgot / Reset Password ----------------
  function initForgotPassword() {
    const form = document.querySelector("form");
    if (!form) return;
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const inp = form.querySelector("input");
      const identifier = (inp?.value || "").trim();
      if (!identifier) {
        toast("Enter your registered email or mobile number.", "warning");
        return;
      }
      try {
        const res = await apiFetch("/api/auth/forgot-password/", {
          method: "POST",
          body: { identifier },
          skipAuth: true,
        });
        toast(res.message, "success", 6000);
        // Show reset password box directly so user can complete reset with token
        let resetBox = document.getElementById("hms-reset-box");
        if (!resetBox) {
          resetBox = document.createElement("div");
          resetBox.id = "hms-reset-box";
          resetBox.className = "mt-6 p-4 rounded-lg bg-surface-light border border-outline-variant space-y-3";
          resetBox.innerHTML = `
            <p class="font-title text-sm font-semibold text-on-surface">Enter Reset Token & New Password</p>
            ${res.debug_reset_token ? `<p class="text-xs text-primary font-mono break-all">Dev Token: ${esc(res.debug_reset_token)}</p>` : ""}
            <input id="reset-token-inp" type="text" placeholder="Reset token" value="${esc(res.debug_reset_token || "")}" class="w-full rounded border-outline-variant text-sm" />
            <input id="reset-new-pw" type="password" placeholder="New password (min 6 chars)" class="w-full rounded border-outline-variant text-sm" />
            <input id="reset-conf-pw" type="password" placeholder="Confirm new password" class="w-full rounded border-outline-variant text-sm" />
            <button type="button" id="reset-submit-btn" class="w-full py-2.5 rounded bg-primary text-on-primary text-sm font-medium hover:bg-secondary">Reset Password</button>
          `;
          form.after(resetBox);
          document.getElementById("reset-submit-btn").addEventListener("click", async () => {
            try {
              const r = await apiFetch("/api/auth/reset-password/", {
                method: "POST",
                skipAuth: true,
                body: {
                  token: document.getElementById("reset-token-inp").value.trim(),
                  new_password: document.getElementById("reset-new-pw").value,
                  confirm_password: document.getElementById("reset-conf-pw").value,
                },
              });
              toast(r.message, "success");
              setTimeout(() => { window.location.href = "/login/"; }, 800);
            } catch (err2) {
              toast(err2.message, "error");
            }
          });
        }
      } catch (err) {
        toast(err.message, "error");
      }
    });
  }

  // ---------------- Patient Dashboard ----------------
  async function initPatientDashboard() {
    const auth = requireAuth("patient", "PATIENT");
    if (!auth) return;
    hydrateSidebarUser(auth, "patient");
    try {
      const [dashRes, apptRes] = await Promise.all([
        apiFetch("/api/dashboard/patient/"),
        apiFetch("/api/appointments/my/?page_size=5"),
      ]);
      const p = dashRes.patient;
      const st = dashRes.stats;
      const welcome = document.getElementById("pd-welcome");
      if (welcome && p) welcome.textContent = `Welcome back, ${p.full_name}!`;

      const setTxt = (id, val) => { const el = document.getElementById(id); if (el) el.textContent = String(val); };
      setTxt("pd-total", st.total_appointments);
      setTxt("pd-upcoming", st.upcoming_appointments);
      setTxt("pd-completed", st.completed_appointments);
      setTxt("pd-cancelled", st.cancelled_appointments);

      const nextCard = document.getElementById("pd-next-appointment");
      if (nextCard) {
        const na = dashRes.next_appointment;
        if (!na) {
          nextCard.className = "bg-surface border border-outline-variant rounded-lg p-gutter-xl shadow-sm flex flex-col items-center justify-center text-center gap-3";
          nextCard.innerHTML = `
            <span class="inline-flex items-center justify-center w-12 h-12 rounded-full bg-surface-light text-primary">
              <span class="material-symbols-outlined" style="font-size:26px;" aria-hidden="true">calendar_today</span>
            </span>
            <h3 class="font-title text-title-lg text-on-surface">No Upcoming Appointments</h3>
            <p class="font-body text-body-sm text-on-surface-muted max-w-md">
              You don't have any Cardiology or Physiotherapy appointments booked yet. Schedule a consultation when you're ready.
            </p>
            <a href="/patient/book-appointment/" class="mt-1 inline-flex items-center gap-2 px-5 py-2.5 rounded bg-primary text-on-primary hover:bg-secondary transition-colors font-label text-label-lg">
              <span class="material-symbols-outlined" style="font-size:18px;" aria-hidden="true">calendar_add_on</span>
              Book Appointment
            </a>
          `;
        } else {
          nextCard.className = "bg-surface border border-outline-variant rounded-lg p-gutter-xl shadow-sm flex flex-col gap-gutter-lg";
          nextCard.innerHTML = `
            <header class="flex flex-col sm:flex-row sm:items-center justify-between gap-gutter-sm pb-gutter-md border-b border-outline-variant">
              <div class="flex items-center gap-3">
                <span class="inline-flex items-center justify-center w-10 h-10 rounded-md bg-primary-container text-on-primary-container">
                  <span class="material-symbols-outlined" aria-hidden="true">${na.speciality_slug === "cardiology" ? "cardiology" : "accessibility_new"}</span>
                </span>
                <div>
                  <h3 class="font-title text-title-lg text-on-surface">Next Appointment</h3>
                  <p class="font-mono text-mono-sm text-on-surface-muted tabular-nums">ID: ${esc(na.appointment_code)}</p>
                </div>
              </div>
              <div class="flex items-center gap-2">${statusBadge(na.booking_status)} ${statusBadge(na.payment_status)}</div>
            </header>
            <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-gutter-lg text-left">
              <div><span class="text-xs text-on-surface-muted uppercase block">Speciality</span><strong class="text-sm text-on-surface">${esc(na.speciality_name)}</strong></div>
              <div><span class="text-xs text-on-surface-muted uppercase block">Doctor</span><strong class="text-sm text-on-surface">${esc(na.doctor_name)}</strong><span class="block text-xs text-on-surface-muted">${esc(na.doctor_qualification || "")}</span></div>
              <div><span class="text-xs text-on-surface-muted uppercase block">Date &amp; Time</span><strong class="text-sm text-on-surface">${formatDate(na.appointment_date)}</strong><span class="block text-xs text-on-surface-muted font-mono">${esc(na.appointment_time_display)}</span></div>
              <div><span class="text-xs text-on-surface-muted uppercase block">Type</span>${statusBadge(na.appointment_type)}</div>
              <div><span class="text-xs text-on-surface-muted uppercase block">Consultation Fee</span><strong class="font-mono text-base text-primary">${formatINR(na.consultation_fee)}</strong></div>
              <div><span class="text-xs text-on-surface-muted uppercase block">Payment Method</span><span class="text-sm text-on-surface">Offline at hospital reception</span></div>
            </div>
            <footer class="pt-gutter-md border-t border-outline-variant flex flex-wrap items-center justify-between gap-3">
              <p class="text-xs text-on-surface-muted">Please arrive 15 minutes early to complete offline fee payment at reception.</p>
              <a href="/patient/appointments/" class="text-sm font-medium text-primary hover:underline">Manage All Appointments →</a>
            </footer>
          `;
        }
      }

      const main = document.querySelector("main");
      const appts = resultsOf(apptRes);
      if (main && appts.length) {
        let section = document.getElementById("hms-patient-dash-appts");
        if (!section) {
          section = document.createElement("section");
          section.id = "hms-patient-dash-appts";
          section.className = "bg-surface border border-outline-variant rounded-lg p-6 shadow-sm";
          main.appendChild(section);
        }
        section.innerHTML = `
          <div class="flex items-center justify-between mb-4">
            <h3 class="font-title text-title-md text-on-surface">Recent Appointments</h3>
            <a href="/patient/appointments/" class="text-primary text-sm font-medium hover:underline">View all</a>
          </div>
          <div class="overflow-x-auto">
            <table class="w-full text-left text-sm">
              <thead class="bg-surface-light text-on-surface-muted text-xs uppercase">
                <tr>
                  <th class="px-3 py-2">Appt ID</th>
                  <th class="px-3 py-2">Speciality</th>
                  <th class="px-3 py-2">Doctor</th>
                  <th class="px-3 py-2">Date & Time</th>
                  <th class="px-3 py-2">Fee</th>
                  <th class="px-3 py-2">Payment</th>
                  <th class="px-3 py-2">Status</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-outline-variant">
                ${appts.map((a) => `
                  <tr>
                    <td class="px-3 py-2.5 font-mono text-xs">${esc(a.appointment_code)}</td>
                    <td class="px-3 py-2.5">${esc(a.speciality_name)}</td>
                    <td class="px-3 py-2.5">${esc(a.doctor_name)}</td>
                    <td class="px-3 py-2.5">${formatDate(a.appointment_date)} · ${esc(a.appointment_time_display)}</td>
                    <td class="px-3 py-2.5 font-mono">${formatINR(a.consultation_fee)}</td>
                    <td class="px-3 py-2.5">${statusBadge(a.payment_status)}</td>
                    <td class="px-3 py-2.5">${statusBadge(a.booking_status)}</td>
                  </tr>
                `).join("")}
              </tbody>
            </table>
          </div>
        `;
      }
    } catch (err) {
      toast(err.message, "error");
    }
  }

  // ---------------- Book Appointment ----------------
  async function initBookAppointment() {
    const auth = requireAuth("patient", "PATIENT");
    if (!auth) return;
    hydrateSidebarUser(auth, "patient");

    const main = document.querySelector("main");
    if (!main) return;

    let doctors = [];
    let selectedSpec = (qs("speciality") || "cardiology").toLowerCase();
    let selectedDoctorId = Number(qs("doctor")) || null;
    let selectedType = (qs("type") || "ADVANCE").toUpperCase();
    let selectedDate = "";
    let selectedTime = "";
    let feePreview = null;

    // Default date = +2 days for advance, today for emergency
    const today = new Date();
    const defDate = new Date(today);
    if (selectedType === "ADVANCE") defDate.setDate(defDate.getDate() + 2);
    selectedDate = defDate.toISOString().slice(0, 10);

    try {
      const [specRes, docRes] = await Promise.all([
        apiFetch("/api/specialities/", { skipAuth: true }),
        apiFetch("/api/doctors/?available=true", { skipAuth: true }),
      ]);
      const specs = resultsOf(specRes);
      doctors = resultsOf(docRes);

      const container = document.createElement("div");
      container.className = "max-w-5xl mx-auto space-y-6";
      container.innerHTML = `
        <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <div>
            <h1 class="font-headline text-headline-md text-on-surface">Book Appointment</h1>
            <p class="font-body text-body-sm text-on-surface-muted">Cardiology & Physiotherapy ONLY · Offline payment at hospital reception</p>
          </div>
          <a href="/patient/appointments/" class="text-sm text-primary font-medium hover:underline">My Appointments</a>
        </div>

        <div class="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div class="lg:col-span-8 space-y-5">
            <!-- Step 1: Speciality -->
            <section class="bg-surface border border-outline-variant rounded-lg p-5">
              <h2 class="font-title text-title-md text-on-surface mb-3">Step 1: Select Speciality</h2>
              <div class="grid grid-cols-1 sm:grid-cols-2 gap-3" id="bk-spec-grid">
                ${specs.map((sp) => `
                  <label class="cursor-pointer border rounded-lg p-4 flex items-start gap-3 transition-colors ${sp.slug === selectedSpec ? "border-primary bg-primary-container/30" : "border-outline-variant"}">
                    <input type="radio" name="hms_spec" value="${esc(sp.slug)}" ${sp.slug === selectedSpec ? "checked" : ""} class="mt-1 text-primary" />
                    <div>
                      <p class="font-title text-sm font-semibold text-on-surface">${esc(sp.name)}</p>
                      <p class="text-xs text-on-surface-muted">${esc(sp.working_days)} · ${esc(sp.timings_display)}</p>
                    </div>
                  </label>
                `).join("")}
              </div>
            </section>

            <!-- Step 2: Doctor -->
            <section class="bg-surface border border-outline-variant rounded-lg p-5">
              <h2 class="font-title text-title-md text-on-surface mb-3">Step 2: Select Doctor</h2>
              <div class="grid grid-cols-1 sm:grid-cols-2 gap-3" id="bk-doc-grid"></div>
            </section>

            <!-- Step 3: Appointment Type -->
            <section class="bg-surface border border-outline-variant rounded-lg p-5">
              <h2 class="font-title text-title-md text-on-surface mb-3">Step 3: Select Appointment Type</h2>
              <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <label class="cursor-pointer border rounded-lg p-4 flex items-start gap-3 ${selectedType === "ADVANCE" ? "border-primary bg-primary-container/30" : "border-outline-variant"}">
                  <input type="radio" name="hms_type" value="ADVANCE" ${selectedType === "ADVANCE" ? "checked" : ""} class="mt-1 text-primary" />
                  <div>
                    <p class="font-title text-sm font-semibold text-on-surface">Advance Appointment · ₹500</p>
                    <p class="text-xs text-on-surface-muted">Must be booked at least 2 calendar days before appointment date.</p>
                  </div>
                </label>
                <label class="cursor-pointer border rounded-lg p-4 flex items-start gap-3 ${selectedType === "EMERGENCY" ? "border-error bg-error-container/30" : "border-outline-variant"}">
                  <input type="radio" name="hms_type" value="EMERGENCY" ${selectedType === "EMERGENCY" ? "checked" : ""} class="mt-1 text-error" />
                  <div>
                    <p class="font-title text-sm font-semibold text-on-surface">Emergency Appointment · ₹1,000</p>
                    <p class="text-xs text-on-surface-muted">Available 24/7 subject to admin doctor availability verification.</p>
                  </div>
                </label>
              </div>
            </section>

            <!-- Step 4: Date & Slot -->
            <section class="bg-surface border border-outline-variant rounded-lg p-5 space-y-4">
              <h2 class="font-title text-title-md text-on-surface">Step 4: Select Date & Time</h2>
              <div>
                <label class="block text-xs font-medium text-on-surface-muted mb-1">Appointment Date</label>
                <input id="bk-date" type="date" min="${today.toISOString().slice(0, 10)}" value="${selectedDate}" class="w-full sm:w-64 rounded border-outline-variant text-sm" />
              </div>
              <div id="bk-fee-banner" class="hidden rounded-lg p-3 text-xs border"></div>
              <div>
                <label class="block text-xs font-medium text-on-surface-muted mb-2">Available Time Slots</label>
                <div id="bk-slots-grid" class="flex flex-wrap gap-2"></div>
              </div>
              <div>
                <label class="block text-xs font-medium text-on-surface-muted mb-1">Patient Notes / Symptoms (Optional)</label>
                <textarea id="bk-notes" rows="2" placeholder="Briefly describe your symptoms or reason for visit..." class="w-full rounded border-outline-variant text-sm"></textarea>
              </div>
            </section>
          </div>

          <!-- Step 5: Summary -->
          <aside class="lg:col-span-4">
            <div class="bg-surface border border-outline-variant rounded-lg p-5 sticky top-6 space-y-4">
              <h2 class="font-title text-title-md text-on-surface">Step 5: Appointment Summary</h2>
              <dl class="space-y-2.5 text-sm border-y border-outline-variant py-4">
                <div class="flex justify-between"><dt class="text-on-surface-muted">Speciality</dt><dd id="sum-spec" class="font-medium text-on-surface">—</dd></div>
                <div class="flex justify-between"><dt class="text-on-surface-muted">Doctor</dt><dd id="sum-doc" class="font-medium text-on-surface text-right">—</dd></div>
                <div class="flex justify-between"><dt class="text-on-surface-muted">Date</dt><dd id="sum-date" class="font-medium text-on-surface">—</dd></div>
                <div class="flex justify-between"><dt class="text-on-surface-muted">Time</dt><dd id="sum-time" class="font-medium text-on-surface">—</dd></div>
                <div class="flex justify-between"><dt class="text-on-surface-muted">Effective Type</dt><dd id="sum-type">—</dd></div>
                <div class="flex justify-between"><dt class="text-on-surface-muted">Payment Method</dt><dd class="font-medium text-on-surface">Offline at Reception</dd></div>
              </dl>
              <div class="flex items-baseline justify-between">
                <span class="text-sm text-on-surface-muted">Calculated Fee</span>
                <span id="sum-fee" class="font-mono text-2xl font-bold text-primary">—</span>
              </div>
              <button id="bk-submit-btn" type="button" class="w-full py-3 rounded bg-primary text-on-primary font-label text-sm font-semibold hover:bg-secondary transition-colors">
                Confirm Appointment Request
              </button>
              <p class="text-xs text-on-surface-muted text-center">No online payment required. Final fee is calculated strictly on the server.</p>
            </div>
          </aside>
        </div>
      `;

      // Replace main content area inside the existing Stitch sidebar layout
      main.innerHTML = "";
      main.className = "flex-1 p-4 sm:p-6 lg:p-8 bg-surface-light overflow-x-hidden";
      main.appendChild(container);

      const docGrid = document.getElementById("bk-doc-grid");
      const slotsGrid = document.getElementById("bk-slots-grid");
      const dateInput = document.getElementById("bk-date");
      const feeBanner = document.getElementById("bk-fee-banner");

      function updateSummary() {
        const doc = doctors.find((d) => d.id === selectedDoctorId);
        document.getElementById("sum-spec").textContent = selectedSpec === "cardiology" ? "Cardiology" : "Physiotherapy";
        document.getElementById("sum-doc").textContent = doc ? doc.full_name : "Select a doctor";
        document.getElementById("sum-date").textContent = selectedDate ? formatDate(selectedDate) : "—";
        document.getElementById("sum-time").textContent = selectedTime || "Select a slot";
        if (feePreview) {
          document.getElementById("sum-type").innerHTML = statusBadge(feePreview.effective_type);
          document.getElementById("sum-fee").textContent = formatINR(feePreview.consultation_fee);
        } else {
          document.getElementById("sum-type").textContent = selectedType;
          document.getElementById("sum-fee").textContent = "—";
        }
      }

      function renderDoctors() {
        const filtered = doctors.filter((d) => d.speciality_slug === selectedSpec);
        if (!filtered.some((d) => d.id === selectedDoctorId)) {
          selectedDoctorId = filtered[0] ? filtered[0].id : null;
        }
        if (!filtered.length) {
          docGrid.innerHTML = `<p class="text-sm text-on-surface-muted col-span-2">No doctors currently available in this speciality.</p>`;
          return;
        }
        docGrid.innerHTML = filtered.map((d) => `
          <button type="button" data-doc-id="${d.id}" class="text-left border rounded-lg p-3.5 flex items-center gap-3 transition-colors ${d.id === selectedDoctorId ? "border-primary bg-primary-container/30" : "border-outline-variant hover:border-primary/50"}">
            <img src="${esc(d.profile_image_url)}" alt="${esc(d.full_name)}" class="w-12 h-12 rounded-full object-cover object-top shrink-0" />
            <div>
              <p class="font-title text-sm font-semibold text-on-surface">${esc(d.full_name)}</p>
              <p class="text-xs text-on-surface-muted">${esc(d.qualification)}</p>
              <p class="text-xs text-primary">${esc(d.experience_years)} yrs exp</p>
            </div>
          </button>
        `).join("");
        docGrid.querySelectorAll("[data-doc-id]").forEach((btn) => {
          btn.addEventListener("click", () => {
            selectedDoctorId = Number(btn.getAttribute("data-doc-id"));
            selectedTime = "";
            renderDoctors();
            loadSlots();
            updateSummary();
          });
        });
      }

      async function loadFeePreview() {
        if (!selectedDate) return;
        try {
          feePreview = await apiFetch(`/api/appointments/calculate-fee/?date=${selectedDate}&type=${selectedType}`, { skipAuth: true });
          feeBanner.classList.remove("hidden");
          const isWarn = feePreview.effective_type === "EMERGENCY";
          feeBanner.className = `rounded-lg p-3 text-xs border ${isWarn ? "bg-warning-container/60 border-warning/30 text-on-warning-container" : "bg-success-container/50 border-success/30 text-on-success-container"}`;
          feeBanner.textContent = feePreview.pricing_note;
        } catch (err) {
          feePreview = null;
          feeBanner.classList.remove("hidden");
          feeBanner.className = "rounded-lg p-3 text-xs border bg-error-container/50 border-error/30 text-on-error-container";
          feeBanner.textContent = err.message;
        }
        updateSummary();
      }

      async function loadSlots() {
        if (!selectedDoctorId || !selectedDate) {
          slotsGrid.innerHTML = `<span class="text-xs text-on-surface-muted">Select doctor and date to view available slots.</span>`;
          return;
        }
        slotsGrid.innerHTML = `<span class="text-xs text-on-surface-muted">Loading live slots...</span>`;
        try {
          const info = await apiFetch(`/api/schedules/available-slots/?doctor_id=${selectedDoctorId}&date=${selectedDate}`, { skipAuth: true });
          if (selectedType === "EMERGENCY" && (!info.slots || !info.slots.some((s) => s.available))) {
            // Allow emergency request time selection even outside regular schedule
            const emgTimes = ["09:00", "10:00", "11:00", "12:00", "14:00", "16:00", "18:00", "20:00"];
            slotsGrid.innerHTML = `<p class="w-full text-xs text-warning mb-1">Regular slots unavailable. Choose a preferred emergency request time (subject to admin doctor verification):</p>` +
              emgTimes.map((t) => `<button type="button" data-slot="${t}" class="px-3 py-1.5 rounded border text-xs font-mono ${selectedTime === t ? "bg-error text-on-error border-error" : "border-outline-variant bg-surface"}">${t}</button>`).join("");
          } else if (!info.slots || !info.slots.length) {
            slotsGrid.innerHTML = `<p class="text-xs text-on-surface-muted">${esc(info.reason || "No available slots on this date.")}</p>`;
            return;
          } else {
            slotsGrid.innerHTML = info.slots.map((s) => {
              const dis = !s.available;
              const active = selectedTime === s.time;
              return `<button type="button" data-slot="${s.time}" ${dis ? "disabled" : ""} title="${esc(s.reason || "")}"
                class="px-3 py-1.5 rounded border text-xs font-mono transition-colors ${dis ? "bg-surface-light text-on-surface-muted/50 border-outline-variant cursor-not-allowed line-through" : active ? "bg-primary text-on-primary border-primary" : "bg-surface text-on-surface border-outline-variant hover:border-primary"}">
                ${esc(s.label)}
              </button>`;
            }).join("");
          }
          slotsGrid.querySelectorAll("[data-slot]:not([disabled])").forEach((btn) => {
            btn.addEventListener("click", () => {
              selectedTime = btn.getAttribute("data-slot");
              loadSlots();
              updateSummary();
            });
          });
        } catch (err) {
          slotsGrid.innerHTML = `<p class="text-xs text-error">${esc(err.message)}</p>`;
        }
      }

      document.querySelectorAll("input[name='hms_spec']").forEach((r) => {
        r.addEventListener("change", () => {
          selectedSpec = r.value;
          selectedTime = "";
          document.querySelectorAll("#bk-spec-grid label").forEach((l) => {
            const active = l.querySelector("input").value === selectedSpec;
            l.className = `cursor-pointer border rounded-lg p-4 flex items-start gap-3 transition-colors ${active ? "border-primary bg-primary-container/30" : "border-outline-variant"}`;
          });
          renderDoctors();
          loadSlots();
          updateSummary();
        });
      });

      document.querySelectorAll("input[name='hms_type']").forEach((r) => {
        r.addEventListener("change", () => {
          selectedType = r.value;
          loadFeePreview();
          loadSlots();
        });
      });

      dateInput.addEventListener("change", () => {
        selectedDate = dateInput.value;
        selectedTime = "";
        loadFeePreview();
        loadSlots();
      });

      document.getElementById("bk-submit-btn").addEventListener("click", async () => {
        if (!selectedDoctorId || !selectedDate || !selectedTime) {
          toast("Please select a doctor, date, and available time slot.", "warning");
          return;
        }
        const btn = document.getElementById("bk-submit-btn");
        btn.classList.add("hms-btn-loading");
        try {
          const res = await apiFetch("/api/appointments/", {
            method: "POST",
            body: {
              doctor: selectedDoctorId,
              speciality: selectedSpec,
              appointment_date: selectedDate,
              appointment_time: selectedTime,
              appointment_type: selectedType,
              patient_notes: document.getElementById("bk-notes").value.trim(),
            },
          });
          sessionStorage.setItem("hms_last_appointment", JSON.stringify(res.appointment));
          toast("Appointment request submitted!", "success");
          window.location.href = `/patient/appointment-confirmation/?id=${res.appointment.id}`;
        } catch (err) {
          toast(err.message, "error");
          loadSlots();
        } finally {
          btn.classList.remove("hms-btn-loading");
        }
      });

      renderDoctors();
      await loadFeePreview();
      await loadSlots();
    } catch (err) {
      toast(err.message, "error");
    }
  }

  // ---------------- Appointment Confirmation ----------------
  async function initAppointmentConfirmation() {
    const auth = requireAuth("patient", "PATIENT");
    if (!auth) return;
    hydrateSidebarUser(auth, "patient");
    const id = qs("id");
    let appt = null;
    try {
      if (id) {
        const res = await apiFetch(`/api/appointments/${id}/`);
        appt = res.appointment;
      } else {
        const cached = sessionStorage.getItem("hms_last_appointment");
        if (cached) appt = JSON.parse(cached);
      }
    } catch (err) {
      toast(err.message, "error");
    }
    if (!appt) return;
    const main = document.querySelector("main");
    if (!main) return;
    main.innerHTML = `
      <div class="max-w-2xl mx-auto bg-surface border border-outline-variant rounded-xl p-8 text-center space-y-5">
        <div class="inline-flex w-16 h-16 rounded-full bg-success-container text-on-success-container items-center justify-center mx-auto">
          <span class="material-symbols-outlined text-4xl">check_circle</span>
        </div>
        <h1 class="font-headline text-headline-md text-on-surface">Appointment Request Submitted</h1>
        <p class="text-sm text-on-surface-muted">${esc(appt.pricing_note || "Your appointment request has been recorded. Please pay offline at hospital reception.")}</p>
        <div class="bg-surface-light border border-outline-variant rounded-lg p-5 text-left text-sm grid grid-cols-2 gap-y-3 gap-x-4">
          <div><span class="text-on-surface-muted block text-xs">Appointment ID</span><strong class="font-mono">${esc(appt.appointment_code)}</strong></div>
          <div><span class="text-on-surface-muted block text-xs">Status</span>${statusBadge(appt.booking_status)}</div>
          <div><span class="text-on-surface-muted block text-xs">Speciality</span><strong>${esc(appt.speciality_name)}</strong></div>
          <div><span class="text-on-surface-muted block text-xs">Doctor</span><strong>${esc(appt.doctor_name)}</strong></div>
          <div><span class="text-on-surface-muted block text-xs">Date & Time</span><strong>${formatDate(appt.appointment_date)} · ${esc(appt.appointment_time_display)}</strong></div>
          <div><span class="text-on-surface-muted block text-xs">Booking Type</span>${statusBadge(appt.appointment_type)}</div>
          <div><span class="text-on-surface-muted block text-xs">Consultation Fee</span><strong class="font-mono text-primary text-base">${formatINR(appt.consultation_fee)}</strong></div>
          <div><span class="text-on-surface-muted block text-xs">Payment Method</span><strong>Offline at Hospital</strong> ${statusBadge(appt.payment_status)}</div>
        </div>
        <div class="flex flex-wrap justify-center gap-3 pt-2">
          <a href="/patient/appointments/" class="px-5 py-2.5 rounded bg-primary text-on-primary text-sm font-medium hover:bg-secondary">View My Appointments</a>
          <a href="/patient/payments/" class="px-5 py-2.5 rounded border border-outline-variant text-sm font-medium hover:bg-surface-light">Payment Details</a>
          <a href="/patient/dashboard/" class="px-5 py-2.5 rounded border border-outline-variant text-sm font-medium hover:bg-surface-light">Go to Dashboard</a>
        </div>
      </div>
    `;
  }

  // ---------------- My Appointments ----------------
  async function initMyAppointments() {
    const auth = requireAuth("patient", "PATIENT");
    if (!auth) return;
    hydrateSidebarUser(auth, "patient");
    const tbody = document.querySelector("table tbody");
    if (!tbody) return;

    async function load() {
      try {
        const res = await apiFetch("/api/appointments/my/");
        const rows = resultsOf(res);
        if (!rows.length) {
          tbody.innerHTML = `<tr><td colspan="10" class="px-4 py-8 text-center text-sm text-on-surface-muted">No appointments found. <a href="/patient/book-appointment/" class="text-primary underline">Book an appointment</a>.</td></tr>`;
          return;
        }
        tbody.innerHTML = rows.map((a) => `
          <tr class="hover:bg-surface-light/60">
            <td class="px-4 py-3 font-mono text-xs">${esc(a.appointment_code)}</td>
            <td class="px-4 py-3 text-sm">${esc(a.speciality_name)}</td>
            <td class="px-4 py-3 text-sm">${esc(a.doctor_name)}</td>
            <td class="px-4 py-3 text-sm">${formatDate(a.appointment_date)}</td>
            <td class="px-4 py-3 text-sm font-mono">${esc(a.appointment_time_display)}</td>
            <td class="px-4 py-3">${statusBadge(a.appointment_type)}</td>
            <td class="px-4 py-3 font-mono text-sm">${formatINR(a.consultation_fee)}</td>
            <td class="px-4 py-3">${statusBadge(a.payment_status)}</td>
            <td class="px-4 py-3">${statusBadge(a.booking_status)}</td>
            <td class="px-4 py-3 whitespace-nowrap">
              <a href="/patient/appointment-confirmation/?id=${a.id}" class="text-primary text-xs font-medium hover:underline mr-2">View</a>
              ${["PENDING", "CONFIRMED", "RESCHEDULED"].includes(a.booking_status) ? `<button type="button" data-cancel="${a.id}" class="text-error text-xs font-medium hover:underline">Cancel</button>` : ""}
            </td>
          </tr>
        `).join("");
        tbody.querySelectorAll("[data-cancel]").forEach((btn) => {
          btn.addEventListener("click", async () => {
            if (!confirm("Cancel this appointment? The time slot will be released.")) return;
            try {
              await apiFetch(`/api/appointments/${btn.getAttribute("data-cancel")}/cancel/`, { method: "PATCH", body: { reason: "Cancelled by patient" } });
              toast("Appointment cancelled.", "success");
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
    load();
  }

  // ---------------- Appointment History ----------------
  async function initAppointmentHistory() {
    const auth = requireAuth("patient", "PATIENT");
    if (!auth) return;
    hydrateSidebarUser(auth, "patient");
    const tbody = document.querySelector("table tbody");
    if (!tbody) return;
    let specFilter = "";

    async function load() {
      try {
        const q = specFilter ? `?speciality=${specFilter}` : "";
        const res = await apiFetch(`/api/appointments/history/${q}`);
        const rows = resultsOf(res);
        if (!rows.length) {
          tbody.innerHTML = `<tr><td colspan="7" class="px-4 py-8 text-center text-sm text-on-surface-muted">No past appointments found.</td></tr>`;
          return;
        }
        tbody.innerHTML = rows.map((a) => `
          <tr>
            <td class="px-4 py-3 font-mono text-xs">${esc(a.appointment_code)}</td>
            <td class="px-4 py-3 text-sm">${esc(a.speciality_name)}</td>
            <td class="px-4 py-3 text-sm">${esc(a.doctor_name)}</td>
            <td class="px-4 py-3 text-sm">${formatDate(a.appointment_date)} · ${esc(a.appointment_time_display)}</td>
            <td class="px-4 py-3 font-mono text-sm">${formatINR(a.consultation_fee)}</td>
            <td class="px-4 py-3">${statusBadge(a.payment_status)}</td>
            <td class="px-4 py-3">${statusBadge(a.booking_status)}</td>
          </tr>
        `).join("");
      } catch (err) {
        toast(err.message, "error");
      }
    }

    document.querySelectorAll("button").forEach((b) => {
      const t = b.textContent.trim().toLowerCase();
      if (["all", "cardiology", "physiotherapy"].includes(t)) {
        b.addEventListener("click", () => {
          specFilter = t === "all" ? "" : t;
          load();
        });
      }
    });
    load();
  }

  // ---------------- Payment Details ----------------
  async function initPaymentDetails() {
    const auth = requireAuth("patient", "PATIENT");
    if (!auth) return;
    hydrateSidebarUser(auth, "patient");
    const tbody = document.querySelector("table tbody");
    if (!tbody) return;
    try {
      const res = await apiFetch("/api/payments/my/");
      const rows = resultsOf(res);
      if (!rows.length) {
        tbody.innerHTML = `<tr><td colspan="6" class="px-4 py-8 text-center text-sm text-on-surface-muted">No payment records yet.</td></tr>`;
        return;
      }
      tbody.innerHTML = rows.map((p) => `
        <tr>
          <td class="px-4 py-3 font-mono text-xs">${esc(p.appointment_code)}</td>
          <td class="px-4 py-3 font-mono text-sm font-medium">${formatINR(p.amount)}</td>
          <td class="px-4 py-3 text-sm">Offline at Reception</td>
          <td class="px-4 py-3">${statusBadge(p.payment_status)}</td>
          <td class="px-4 py-3 text-sm">${p.payment_date ? formatDate(p.payment_date) : "Pending"}</td>
          <td class="px-4 py-3 text-sm font-mono">
            ${p.receipt_number ? `<button type="button" data-pdf="${p.id}" class="text-primary hover:underline font-medium">${esc(p.receipt_number)} (PDF)</button>` : "—"}
          </td>
        </tr>
      `).join("");
      tbody.querySelectorAll("[data-pdf]").forEach((btn) => {
        btn.addEventListener("click", () => download(`/api/payments/${btn.getAttribute("data-pdf")}/receipt/pdf/`, "receipt.pdf", "patient"));
      });
    } catch (err) {
      toast(err.message, "error");
    }
  }

  // ---------------- My Profile ----------------
  async function initMyProfile() {
    const auth = requireAuth("patient", "PATIENT");
    if (!auth) return;
    hydrateSidebarUser(auth, "patient");

    const profForm = document.getElementById("profile-form");
    const pwForm = document.getElementById("pw-form");
    const savedBanner = document.getElementById("profile-saved");
    const errBanner = document.getElementById("profile-error");
    const pwFeedback = document.getElementById("pw-feedback");
    const avatarInput = document.getElementById("prof-avatar-input");

    function paintHeader(p) {
      const nameEl = document.getElementById("prof-header-name");
      const codeEl = document.getElementById("prof-header-code");
      const metaEl = document.getElementById("prof-header-meta");
      const imgEl = document.getElementById("prof-header-img");
      if (nameEl) nameEl.textContent = p.full_name || "—";
      if (codeEl) codeEl.textContent = `Patient ID: ${p.patient_code || "—"}`;
      if (metaEl) metaEl.textContent = `${p.email || "—"} · ${p.mobile_number || "—"}`;
      if (imgEl && p.profile_image_url) imgEl.src = p.profile_image_url;
      // Sync header avatar thumbnail too
      const headerThumb = document.querySelector("header a[href='/patient/profile/'] img");
      if (headerThumb && p.profile_image_url) headerThumb.src = p.profile_image_url;
      const headerName = document.querySelector("header a[href='/patient/profile/'] span");
      if (headerName) headerName.textContent = p.full_name || "Patient";
    }

    function fillForm(p) {
      const setVal = (id, v) => { const el = document.getElementById(id); if (el) el.value = v ?? ""; };
      setVal("prof-full-name", p.full_name);
      setVal("prof-dob", p.date_of_birth);
      setVal("prof-gender", (p.gender || "MALE").toUpperCase());
      setVal("prof-mobile", p.mobile_number);
      setVal("prof-blood-group", p.blood_group || "");
      setVal("prof-emergency-contact", p.emergency_contact || "");
      setVal("prof-email", p.email);
      setVal("prof-address", p.address);
    }

    try {
      const res = await apiFetch("/api/patients/me/");
      let currentPatient = res.patient;
      paintHeader(currentPatient);
      fillForm(currentPatient);

      // Profile image upload handler
      avatarInput?.addEventListener("change", async () => {
        const file = avatarInput.files && avatarInput.files[0];
        if (!file) return;
        const fd = new FormData();
        fd.append("profile_image", file);
        try {
          const upd = await apiFetch("/api/patients/me/", { method: "PATCH", body: fd });
          currentPatient = upd.patient;
          paintHeader(currentPatient);
          auth.user.profile_image_url = currentPatient.profile_image_url;
          setAuth("patient", auth);
          toast("Profile photo updated.", "success");
        } catch (err) {
          toast(err.message, "error");
        } finally {
          avatarInput.value = "";
        }
      });

      // Profile details save handler
      profForm?.addEventListener("submit", async (e) => {
        e.preventDefault();
        if (savedBanner) savedBanner.hidden = true;
        if (errBanner) { errBanner.hidden = true; errBanner.textContent = ""; }

        const saveBtn = document.getElementById("prof-save-btn");
        if (saveBtn) saveBtn.classList.add("hms-btn-loading");

        const body = {
          full_name: (document.getElementById("prof-full-name")?.value || "").trim(),
          date_of_birth: document.getElementById("prof-dob")?.value || "",
          gender: (document.getElementById("prof-gender")?.value || "MALE").toUpperCase(),
          mobile_number: (document.getElementById("prof-mobile")?.value || "").trim(),
          blood_group: document.getElementById("prof-blood-group")?.value || "",
          emergency_contact: (document.getElementById("prof-emergency-contact")?.value || "").trim(),
          email: (document.getElementById("prof-email")?.value || "").trim(),
          address: (document.getElementById("prof-address")?.value || "").trim(),
        };

        try {
          const upd = await apiFetch("/api/patients/me/", { method: "PATCH", body });
          currentPatient = upd.patient;
          paintHeader(currentPatient);
          fillForm(currentPatient);
          auth.user.full_name = currentPatient.full_name;
          auth.user.email = currentPatient.email;
          auth.user.mobile_number = currentPatient.mobile_number;
          setAuth("patient", auth);
          if (savedBanner) savedBanner.hidden = false;
          toast("Profile updated successfully.", "success");
        } catch (err) {
          if (errBanner) { errBanner.textContent = err.message; errBanner.hidden = false; }
          toast(err.message, "error");
        } finally {
          if (saveBtn) saveBtn.classList.remove("hms-btn-loading");
        }
      });

      // Change Password handler
      pwForm?.addEventListener("submit", async (e) => {
        e.preventDefault();
        if (pwFeedback) { pwFeedback.hidden = true; pwFeedback.textContent = ""; }
        const cur = document.getElementById("pw-current")?.value || "";
        const nw = document.getElementById("pw-new")?.value || "";
        const conf = document.getElementById("pw-confirm")?.value || "";
        if (nw !== conf) {
          if (pwFeedback) {
            pwFeedback.className = "px-4 py-3 rounded bg-error-container text-on-error-container font-body text-body-sm";
            pwFeedback.textContent = "New password and confirmation do not match.";
            pwFeedback.hidden = false;
          }
          toast("New passwords do not match.", "error");
          return;
        }
        const pwBtn = document.getElementById("pw-save-btn");
        if (pwBtn) pwBtn.classList.add("hms-btn-loading");
        try {
          const ch = await apiFetch("/api/auth/change-password/", {
            method: "POST",
            body: { current_password: cur, new_password: nw, confirm_password: conf },
          });
          if (ch.tokens) setAuth("patient", { tokens: ch.tokens, user: auth.user });
          pwForm.reset();
          if (pwFeedback) {
            pwFeedback.className = "px-4 py-3 rounded bg-success-container text-on-success-container font-body text-body-sm";
            pwFeedback.textContent = "Password updated successfully.";
            pwFeedback.hidden = false;
          }
          toast("Password updated successfully.", "success");
        } catch (err) {
          if (pwFeedback) {
            pwFeedback.className = "px-4 py-3 rounded bg-error-container text-on-error-container font-body text-body-sm";
            pwFeedback.textContent = err.message;
            pwFeedback.hidden = false;
          }
          toast(err.message, "error");
        } finally {
          if (pwBtn) pwBtn.classList.remove("hms-btn-loading");
        }
      });
    } catch (err) {
      if (errBanner) { errBanner.textContent = err.message; errBanner.hidden = false; }
      toast(err.message, "error");
    }
  }

  // ---------------- Patient Notifications ----------------
  async function initPatientNotifications() {
    const auth = requireAuth("patient", "PATIENT");
    if (!auth) return;
    hydrateSidebarUser(auth, "patient");
    const main = document.querySelector("main");
    if (!main) return;

    async function load() {
      try {
        const res = await apiFetch("/api/notifications/");
        const items = resultsOf(res);
        main.innerHTML = `
          <div class="max-w-4xl mx-auto space-y-5">
            <div class="flex items-center justify-between">
              <h1 class="font-headline text-headline-md text-on-surface">Notifications</h1>
              <button id="hms-mark-all-read" type="button" class="px-4 py-2 rounded border border-outline-variant bg-surface text-sm font-medium hover:bg-surface-light">Mark all as read</button>
            </div>
            <div class="space-y-3">
              ${!items.length ? `<div class="bg-surface border border-outline-variant rounded-lg p-8 text-center text-sm text-on-surface-muted">No notifications yet.</div>` : items.map((n) => `
                <article class="bg-surface border ${n.is_read ? "border-outline-variant" : "border-primary bg-primary-container/15"} rounded-lg p-4 flex items-start justify-between gap-4">
                  <div>
                    <div class="flex items-center gap-2 mb-1">
                      ${!n.is_read ? `<span class="w-2 h-2 rounded-full bg-primary"></span>` : ""}
                      <h3 class="font-title text-sm font-semibold text-on-surface">${esc(n.title)}</h3>
                    </div>
                    <p class="text-sm text-on-surface-muted">${esc(n.message)}</p>
                    <p class="text-xs text-on-surface-muted/80 mt-1">${formatDateTime(n.created_at)}</p>
                  </div>
                  ${!n.is_read ? `<button type="button" data-read="${n.id}" class="shrink-0 text-xs text-primary font-medium hover:underline">Mark read</button>` : ""}
                </article>
              `).join("")}
            </div>
          </div>
        `;
        document.getElementById("hms-mark-all-read")?.addEventListener("click", async () => {
          await apiFetch("/api/notifications/read-all/", { method: "PATCH" });
          toast("All notifications marked as read.", "success");
          load();
          hydrateSidebarUser(auth, "patient");
        });
        main.querySelectorAll("[data-read]").forEach((btn) => {
          btn.addEventListener("click", async () => {
            await apiFetch(`/api/notifications/${btn.getAttribute("data-read")}/read/`, { method: "PATCH" });
            load();
            hydrateSidebarUser(auth, "patient");
          });
        });
      } catch (err) {
        toast(err.message, "error");
      }
    }
    load();
  }

  // Expose helper for admin_pages.js
  window.HMS_UI = { hydrateSidebarUser, replacePlaceholderText };

  document.addEventListener("DOMContentLoaded", () => {
    initSharedUI();
    switch (PAGE) {
      case "public_homepage": return initPublicHomepage();
      case "patient_login": return initPatientLogin();
      case "patient_registration": return initPatientRegistration();
      case "forgot_password": return initForgotPassword();
      case "patient_dashboard": return initPatientDashboard();
      case "book_appointment": return initBookAppointment();
      case "appointment_confirmation": return initAppointmentConfirmation();
      case "my_appointments": return initMyAppointments();
      case "appointment_history": return initAppointmentHistory();
      case "payment_details": return initPaymentDetails();
      case "my_profile": return initMyProfile();
      case "notifications": return initPatientNotifications();
      default:
        if (window.HMS_ADMIN_INIT) window.HMS_ADMIN_INIT(PAGE);
    }
  });
})();
