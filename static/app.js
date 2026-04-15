const bootstrap = document.getElementById("app-state");
let appState = JSON.parse(bootstrap.textContent);

const filters = {
  search: "",
  status: "All",
};

const elements = {
  statsGrid: document.getElementById("stats-grid"),
  statusFilter: document.getElementById("status-filter"),
  searchInput: document.getElementById("search-input"),
  tableBody: document.getElementById("lead-table-body"),
  syncForm: document.getElementById("sync-form"),
  syncPill: document.getElementById("sync-pill"),
  workbookSource: document.getElementById("workbook-source"),
  workbookSheet: document.getElementById("workbook-sheet"),
  workbookFreeze: document.getElementById("workbook-freeze"),
  headerChipGrid: document.getElementById("header-chip-grid"),
  newLeadButton: document.getElementById("new-lead-btn"),
  syncNowButton: document.getElementById("sync-now-btn"),
  toast: document.getElementById("toast"),
  modal: document.getElementById("lead-modal"),
  modalTitle: document.getElementById("modal-title"),
  modalEyebrow: document.getElementById("modal-eyebrow"),
  leadForm: document.getElementById("lead-form"),
  leadStatusSelect: document.getElementById("lead-status-select"),
  leadIdPreview: document.getElementById("lead-id-preview"),
  cancelButton: document.getElementById("cancel-btn"),
};

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function formatCurrency(value) {
  if (value === null || value === "" || value === undefined) {
    return "—";
  }
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(value);
}

function formatDate(value) {
  if (!value) {
    return "—";
  }
  const parsed = new Date(`${value}T00:00:00`);
  if (Number.isNaN(parsed.getTime())) {
    return value;
  }
  return new Intl.DateTimeFormat("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  }).format(parsed);
}

function statusTone(status) {
  switch (status) {
    case "Won":
      return "status-won";
    case "Quoted":
      return "status-quoted";
    case "Negotiation":
      return "status-negotiation";
    case "Contacted":
      return "status-contacted";
    case "Lost":
      return "status-lost";
    default:
      return "status-new";
  }
}

function buildStatCard(label, value, tone, helper) {
  return `
    <article class="stat-card ${tone}">
      <p>${escapeHtml(label)}</p>
      <strong>${escapeHtml(value)}</strong>
      <span>${escapeHtml(helper)}</span>
    </article>
  `;
}

function renderStats() {
  const summary = appState.summary;
  const cards = [
    buildStatCard("Total Leads", String(summary.total_leads), "tone-dark", `${summary.open_leads} still open`),
    buildStatCard("Pipeline Value", formatCurrency(summary.total_pipeline_value), "tone-gold", "Current sheet pipeline"),
    buildStatCard("Follow-ups Due", String(summary.follow_ups_due), "tone-ember", "Due today or earlier"),
    buildStatCard("Needs Enrichment", String(summary.needs_enrichment), "tone-slate", "Missing contact detail or mostly blank"),
  ];
  elements.statsGrid.innerHTML = cards.join("");
}

function renderStatusFilter() {
  const options = ["All", ...appState.status_options];
  elements.statusFilter.innerHTML = options
    .map(
      (option) =>
        `<option value="${escapeHtml(option)}" ${filters.status === option ? "selected" : ""}>${escapeHtml(option)}</option>`
    )
    .join("");
}

function renderLeadStatusOptions(selectedValue = "") {
  const options = ["", ...appState.status_options];
  elements.leadStatusSelect.innerHTML = options
    .map((option) => {
      const label = option || "Unassigned";
      const selected = option === selectedValue ? "selected" : "";
      return `<option value="${escapeHtml(option)}" ${selected}>${escapeHtml(label)}</option>`;
    })
    .join("");
}

function getFilteredLeads() {
  const needle = filters.search.trim().toLowerCase();
  return appState.leads.filter((lead) => {
    const matchesStatus = filters.status === "All" || lead.status_category === filters.status;
    if (!matchesStatus) {
      return false;
    }
    if (!needle) {
      return true;
    }
    const haystack = [
      lead.lead_id,
      lead.company_name,
      lead.contact_person,
      lead.phone,
      lead.email,
      lead.city_location,
      lead.product_interest,
      lead.notes,
    ]
      .join(" ")
      .toLowerCase();
    return haystack.includes(needle);
  });
}

function renderTable() {
  const leads = getFilteredLeads();
  if (!leads.length) {
    elements.tableBody.innerHTML = `
      <tr>
        <td colspan="8" class="empty-state">No leads match the current filters.</td>
      </tr>
    `;
    return;
  }

  elements.tableBody.innerHTML = leads
    .map((lead) => {
      const notePreview = lead.notes ? lead.notes : "No notes yet";
      const contactMeta = [lead.contact_person || "No contact", [lead.phone, lead.email].filter(Boolean).join(" · ") || "No phone or email"];
      return `
        <tr>
          <td>
            <div class="lead-primary">
              <strong>${escapeHtml(lead.primary_label)}</strong>
              <span class="lead-code">${escapeHtml(lead.lead_id)}</span>
              ${lead.is_placeholder ? '<span class="mini-flag">Blank shell</span>' : ""}
            </div>
            <div class="subline">${escapeHtml(contactMeta[0])}</div>
            <div class="subline">${escapeHtml(contactMeta[1])}</div>
          </td>
          <td>
            <div>${escapeHtml(lead.city_location || "—")}</div>
            <div class="subline">${escapeHtml(lead.industry || "Unspecified industry")}</div>
          </td>
          <td>${escapeHtml(lead.product_interest || "—")}</td>
          <td><span class="status-pill ${statusTone(lead.status_category)}">${escapeHtml(lead.status_category || "Unassigned")}</span></td>
          <td>${escapeHtml(formatCurrency(lead.estimated_value))}</td>
          <td>
            <div><strong>Last:</strong> ${escapeHtml(formatDate(lead.last_contact))}</div>
            <div class="subline"><strong>Next:</strong> ${escapeHtml(formatDate(lead.follow_up_date))}</div>
          </td>
          <td class="notes-cell">${escapeHtml(notePreview)}</td>
          <td class="actions-cell">
            <button class="table-action" type="button" data-action="edit" data-id="${lead.id}">Edit</button>
            <button class="table-action danger" type="button" data-action="delete" data-id="${lead.id}">Delete</button>
          </td>
        </tr>
      `;
    })
    .join("");
}

function renderWorkbookProfile() {
  const profile = appState.workbook_profile;
  elements.workbookSource.textContent = profile.source_workbook;
  elements.workbookSheet.textContent = profile.sheet_name;
  elements.workbookFreeze.textContent = profile.freeze_panes;
  elements.headerChipGrid.innerHTML = profile.headers
    .map((header) => `<span class="chip">${escapeHtml(header)}</span>`)
    .join("");
}

function renderSyncForm() {
  const settings = appState.sync_settings;
  elements.syncForm.script_url.value = settings.script_url || "";
  elements.syncForm.spreadsheet_id.value = settings.spreadsheet_id || "";
  elements.syncForm.sheet_name.value = settings.sheet_name || "Leads";
  elements.syncForm.shared_secret.value = settings.shared_secret || "";
  elements.syncPill.textContent = settings.configured ? "Connected" : "Not Connected";
  elements.syncPill.className = `sync-pill ${settings.configured ? "connected" : "disconnected"}`;
}

function renderAll() {
  renderStats();
  renderStatusFilter();
  renderTable();
  renderWorkbookProfile();
  renderSyncForm();
}

function showToast(message, kind = "success") {
  elements.toast.textContent = message;
  elements.toast.hidden = false;
  elements.toast.className = `toast ${kind}`;
  window.clearTimeout(showToast.timer);
  showToast.timer = window.setTimeout(() => {
    elements.toast.hidden = true;
  }, 3600);
}

function openModal(lead = null) {
  elements.leadForm.reset();
  renderLeadStatusOptions(lead?.lead_status || "");
  if (lead) {
    elements.modalEyebrow.textContent = "Update Lead";
    elements.modalTitle.textContent = lead.primary_label;
    elements.leadIdPreview.textContent = `Editing ${lead.lead_id}`;
    elements.leadForm.row_id.value = lead.id;
    elements.leadForm.company_name.value = lead.company_name || "";
    elements.leadForm.contact_person.value = lead.contact_person || "";
    elements.leadForm.phone.value = lead.phone || "";
    elements.leadForm.email.value = lead.email || "";
    elements.leadForm.city_location.value = lead.city_location || "";
    elements.leadForm.industry.value = lead.industry || "";
    elements.leadForm.product_interest.value = lead.product_interest || "";
    elements.leadForm.lead_source.value = lead.lead_source || "";
    elements.leadForm.estimated_value.value = lead.estimated_value ?? "";
    elements.leadForm.last_contact.value = lead.last_contact || "";
    elements.leadForm.follow_up_date.value = lead.follow_up_date || "";
    elements.leadForm.notes.value = lead.notes || "";
  } else {
    elements.modalEyebrow.textContent = "Create Lead";
    elements.modalTitle.textContent = "New Lead";
    elements.leadIdPreview.textContent = "Lead ID will be generated automatically when you save.";
    elements.leadForm.row_id.value = "";
  }
  elements.modal.hidden = false;
  document.body.classList.add("modal-open");
}

function closeModal() {
  elements.modal.hidden = true;
  document.body.classList.remove("modal-open");
}

async function requestJson(url, options = {}) {
  const response = await fetch(url, {
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
    ...options,
  });
  const payload = await response.json().catch(() => ({ ok: false, message: "Unexpected server response." }));
  if (!response.ok || payload.ok === false) {
    const error = new Error(payload.message || "Request failed.");
    error.payload = payload;
    throw error;
  }
  return payload;
}

function updateState(nextState) {
  if (!nextState) {
    return;
  }
  appState = nextState;
  renderAll();
}

async function handleLeadSubmit(event) {
  event.preventDefault();
  const formData = new FormData(elements.leadForm);
  const rowId = formData.get("row_id");
  const payload = Object.fromEntries(formData.entries());
  delete payload.row_id;

  try {
    const result = await requestJson(rowId ? `/api/leads/${rowId}` : "/api/leads", {
      method: rowId ? "PUT" : "POST",
      body: JSON.stringify(payload),
    });
    updateState(result.state);
    closeModal();
    const syncSuffix =
      result.sync_result && result.sync_result.status === "error"
        ? ` ${result.sync_result.message}`
        : "";
    showToast(`${result.message}${syncSuffix}`);
  } catch (error) {
    if (error.payload?.state) {
      updateState(error.payload.state);
    }
    showToast(error.message, "error");
  }
}

async function handleDelete(rowId) {
  const lead = appState.leads.find((item) => String(item.id) === String(rowId));
  const label = lead ? lead.primary_label : "this lead";
  if (!window.confirm(`Delete ${label}?`)) {
    return;
  }

  try {
    const result = await requestJson(`/api/leads/${rowId}`, { method: "DELETE" });
    updateState(result.state);
    const syncSuffix =
      result.sync_result && result.sync_result.status === "error"
        ? ` ${result.sync_result.message}`
        : "";
    showToast(`${result.message}${syncSuffix}`);
  } catch (error) {
    showToast(error.message, "error");
  }
}

async function handleSaveSyncSettings(event) {
  event.preventDefault();
  const payload = Object.fromEntries(new FormData(elements.syncForm).entries());

  try {
    const result = await requestJson("/api/sync-settings", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    updateState(result.state);
    showToast(result.message);
  } catch (error) {
    showToast(error.message, "error");
  }
}

async function handleSyncNow() {
  try {
    const result = await requestJson("/api/sync-now", {
      method: "POST",
      body: JSON.stringify({}),
    });
    updateState(result.state);
    showToast(result.message);
  } catch (error) {
    if (error.payload?.state) {
      updateState(error.payload.state);
    }
    showToast(error.message, "error");
  }
}

elements.newLeadButton.addEventListener("click", () => openModal());
elements.cancelButton.addEventListener("click", closeModal);
elements.syncForm.addEventListener("submit", handleSaveSyncSettings);
elements.leadForm.addEventListener("submit", handleLeadSubmit);
elements.syncNowButton.addEventListener("click", handleSyncNow);
elements.searchInput.addEventListener("input", (event) => {
  filters.search = event.target.value;
  renderTable();
});
elements.statusFilter.addEventListener("change", (event) => {
  filters.status = event.target.value;
  renderTable();
});

elements.tableBody.addEventListener("click", (event) => {
  const button = event.target.closest("button[data-action]");
  if (!button) {
    return;
  }
  const rowId = button.dataset.id;
  if (button.dataset.action === "edit") {
    const lead = appState.leads.find((item) => String(item.id) === String(rowId));
    if (lead) {
      openModal(lead);
    }
    return;
  }
  if (button.dataset.action === "delete") {
    handleDelete(rowId);
  }
});

document.querySelectorAll("[data-close-modal]").forEach((node) => {
  node.addEventListener("click", closeModal);
});

document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && !elements.modal.hidden) {
    closeModal();
  }
});

renderAll();
