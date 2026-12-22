/**
 * Logique d'interface DigitalBoost : rendu des vues, modales, filtres et actions API.
 */
(function () {
  const api = window.DigitalBoostAPI;
  const state = {
    options: null,
    clients: [],
    demandes: [],
    campagnes: [],
    employes: [],
    taches: [],
    rapports: [],
    filters: {
      clientType: "Tous",
      demandeStatut: "Tous",
      campagneStatut: "Tous",
      tacheStatut: "Tous",
      rapportEval: "Tous",
    },
  };

  // --- Icônes SVG professionnelles ---
  const ICONS = {
    edit: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20h9"/><path d="M16.5 3.5a2.12 2.12 0 1 1 3 3L7 19l-4 1 1-4Z"/></svg>`,
    trash: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M3 6h18"/><path d="M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6"/><path d="M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"/></svg>`,
    rocket: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M7 17 17 7"/><path d="M7 7h10v10"/></svg>`,
    eye: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M2 12s3-7 10-7 10 7 10 7-3 7-10 7-10-7-10-7Z"/><circle cx="12" cy="12" r="3"/></svg>`,
    tasks: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M9 11l3 3L22 4"/><path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/></svg>`,
    users: `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75"><path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/></svg>`,
    megaphone: `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75"><path d="m3 11 18-5v12L3 14v-3z"/><path d="M11.6 16.8a3 3 0 1 1-5.8-1.6"/></svg>`,
    wallet: `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75"><path d="M19 7V4a1 1 0 0 0-1-1H5a2 2 0 0 0 0 4h15a1 1 0 0 1 1 1v4h-3a2 2 0 0 0 0 4h3a1 1 0 0 0 1-1v-2a1 1 0 0 0-1-1"/><path d="M3 5v14a2 2 0 0 0 2 2h15a1 1 0 0 0 1-1v-4"/></svg>`,
    trending: `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75"><path d="M3 3v18h18"/><path d="m19 9-5 5-4-4-3 3"/></svg>`,
  };

  // --- Utilitaires UI ---
  function escapeHtml(val) {
    return String(val ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#39;");
  }

  function formatNumber(val) {
    return Number(val || 0).toLocaleString("fr-FR");
  }

  function formatMoney(val) {
    const n = Number(val || 0);
    return `${n.toLocaleString("fr-FR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })} MAD`;
  }

  function todayIso() {
    return new Date().toISOString().slice(0, 10);
  }

  function badgeClass(label) {
    const txt = String(label || "").toLowerCase();
    if (["acceptée", "en cours", "terminée", "excellente", "bonne"].includes(txt)) {
      return "ui-badge ui-badge--positive";
    }
    if (["en attente", "plannifié", "à faire", "moyenne"].includes(txt)) {
      return "ui-badge ui-badge--warning";
    }
    if (["refusée", "annulée", "faible"].includes(txt)) {
      return "ui-badge ui-badge--negative";
    }
    return "ui-badge";
  }

  function showToast(message, type = "default") {
    const stack = document.getElementById("toastStack");
    if (!stack) return;
    const el = document.createElement("div");
    el.className = `ui-toast ${type === "error" ? "ui-toast--error" : type === "positive" ? "ui-toast--positive" : ""}`;
    el.innerHTML = `<span>${escapeHtml(message)}</span>`;
    stack.appendChild(el);
    setTimeout(() => el.remove(), 3600);
  }

  function openModal(id) {
    const el = document.getElementById(id);
    if (el) el.classList.add("is-open");
  }

  function closeModal(id) {
    const el = document.getElementById(id);
    if (el) el.classList.remove("is-open");
  }

  function setupCommonEvents() {
    const menuBtn = document.getElementById("mobileMenuBtn");
    const rail = document.getElementById("sidebarRail");
    if (menuBtn && rail) {
      menuBtn.addEventListener("click", () => rail.classList.toggle("is-open"));
    }

    document.querySelectorAll("[data-close-modal]").forEach((btn) => {
      btn.addEventListener("click", () => closeModal(btn.dataset.closeModal));
    });

    document.querySelectorAll(".ui-modal-backdrop").forEach((backdrop) => {
      backdrop.addEventListener("click", (e) => {
        if (e.target === backdrop) backdrop.classList.remove("is-open");
      });
    });

    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        document.querySelectorAll(".ui-modal-backdrop.is-open").forEach((m) => m.classList.remove("is-open"));
      }
    });
  }

  function fillSelect(selectId, items, { valueKey = null, labelKey = null, emptyLabel = null } = {}) {
    const select = document.getElementById(selectId);
    if (!select) return;
    const opts = [];
    if (emptyLabel !== null) {
      opts.push(`<option value="">${escapeHtml(emptyLabel)}</option>`);
    }
    items.forEach((item) => {
      const val = valueKey ? item[valueKey] : item;
      const lbl = labelKey ? item[labelKey] : item;
      opts.push(`<option value="${escapeHtml(val)}">${escapeHtml(lbl)}</option>`);
    });
    select.innerHTML = opts.join("");
  }

  function renderSegmentedFilter(containerId, values, current, onChange) {
    const container = document.getElementById(containerId);
    if (!container) return;
    const all = ["Tous", ...values];
    container.innerHTML = all
      .map(
        (v) =>
          `<button type="button" class="ui-segmented__btn ${v === current ? "is-active" : ""}" data-filter-val="${escapeHtml(v)}">${escapeHtml(v)}</button>`
      )
      .join("");
    container.querySelectorAll("button").forEach((btn) => {
      btn.addEventListener("click", () => onChange(btn.dataset.filterVal));
    });
  }

  // --- Vue : Tableau de bord ---
  async function initDashboard() {
    const data = await api.getDashboard();
    const k = data.kpis;

    document.getElementById("dashboardKpis").innerHTML = `
      <article class="ui-surface ui-kpi">
        <div class="ui-kpi__top"><span class="ui-eyebrow">Clients</span>${ICONS.users}</div>
        <div class="ui-kpi__value ui-tabular">${formatNumber(k.nb_clients)}</div>
        <div class="ui-kpi__meta">${formatNumber(k.nb_demandes_attente)} demande(s) en attente</div>
      </article>
      <article class="ui-surface ui-kpi">
        <div class="ui-kpi__top"><span class="ui-eyebrow">Campagnes</span>${ICONS.megaphone}</div>
        <div class="ui-kpi__value ui-tabular">${formatNumber(k.nb_campagnes_actives)} <span class="ui-muted" style="font-size:0.9rem;font-weight:500">/ ${formatNumber(k.nb_campagnes)}</span></div>
        <div class="ui-kpi__meta">${formatNumber(k.nb_taches_terminees)}/${formatNumber(k.nb_taches)} tâches terminées</div>
      </article>
      <article class="ui-surface ui-kpi">
        <div class="ui-kpi__top"><span class="ui-eyebrow">Budget / Dépenses</span>${ICONS.wallet}</div>
        <div class="ui-kpi__value ui-tabular">${formatMoney(k.depenses_totales)}</div>
        <div class="ui-kpi__meta">Sur ${formatMoney(k.budget_total)} alloués</div>
      </article>
      <article class="ui-surface ui-kpi">
        <div class="ui-kpi__top"><span class="ui-eyebrow">Taux de conversion</span>${ICONS.trending}</div>
        <div class="ui-kpi__value ui-tabular">${escapeHtml(k.taux_conversion_moyen)} %</div>
        <div class="ui-kpi__meta">${formatNumber(k.total_conversions)} conversions totales</div>
      </article>
    `;

    const maxImp = Math.max(k.total_impressions, 1);
    const pctClics = Math.min(100, Math.round((k.total_clics / maxImp) * 1000) / 10);
    const pctConv = k.total_clics > 0 ? Math.min(100, Math.round((k.total_conversions / k.total_clics) * 1000) / 10) : 0;

    document.getElementById("dashboardFunnel").innerHTML = `
      <div class="ui-funnel__row">
        <div class="ui-funnel__head"><span>Impressions publicitaires</span><strong class="ui-tabular">${formatNumber(k.total_impressions)}</strong></div>
        <div class="ui-progress"><div class="ui-progress__fill" style="width:100%"></div></div>
      </div>
      <div class="ui-funnel__row">
        <div class="ui-funnel__head"><span>Clics générés (CTR global : ${pctClics}%)</span><strong class="ui-tabular">${formatNumber(k.total_clics)}</strong></div>
        <div class="ui-progress"><div class="ui-progress__fill" style="width:${Math.max(pctClics * 4, k.total_clics ? 6 : 0)}%"></div></div>
      </div>
      <div class="ui-funnel__row">
        <div class="ui-funnel__head"><span>Conversions validées (Taux : ${pctConv}%)</span><strong class="ui-tabular">${formatNumber(k.total_conversions)}</strong></div>
        <div class="ui-progress"><div class="ui-progress__fill ui-progress__fill--positive" style="width:${Math.max(pctConv * 3, k.total_conversions ? 6 : 0)}%"></div></div>
      </div>
    `;

    const demBody = document.getElementById("dashboardDemandesBody");
    demBody.innerHTML = data.demandes_recentes.length
      ? data.demandes_recentes
          .map(
            (d) => `
          <tr>
            <td>
              <div class="ui-cell-title">${escapeHtml(d.client_nom || "Client")}</div>
              <div class="ui-cell-sub">${escapeHtml(d.description)}</div>
            </td>
            <td class="ui-tabular">${escapeHtml(d.dateDemande)}</td>
            <td><span class="${badgeClass(d.statut)}">${escapeHtml(d.statut)}</span></td>
          </tr>`
          )
          .join("")
      : `<tr><td colspan="3" class="ui-empty">Aucune demande enregistrée.</td></tr>`;

    const campBody = document.getElementById("dashboardCampagnesBody");
    campBody.innerHTML = data.campagnes_resume.length
      ? data.campagnes_resume
          .map((c) => {
            const budget = Number(c.budget || 1);
            const dep = Number(c.total_depenses || 0);
            const ratio = Math.min(100, Math.round((dep / budget) * 100));
            const evalTxt = c.rapport ? `${c.rapport.evaluation} (${c.rapport.taux_conversion}%)` : "Aucun rapport";
            const evalCls = c.rapport ? badgeClass(c.rapport.evaluation) : "ui-badge";
            return `
            <tr>
              <td>
                <div class="ui-cell-title">${escapeHtml(c.nom)}</div>
                <div class="ui-cell-sub">${escapeHtml(c.objectif)}</div>
              </td>
              <td><span class="${badgeClass(c.statut)}">${escapeHtml(c.statut)}</span></td>
              <td class="ui-tabular" style="min-width:190px">
                <div style="display:flex;justify-content:space-between;font-size:0.75rem;margin-bottom:4px">
                  <span>${formatMoney(dep)}</span>
                  <span class="ui-muted">${formatMoney(budget)}</span>
                </div>
                <div class="ui-progress"><div class="ui-progress__fill ${dep > budget ? "ui-progress__fill--negative" : ""}" style="width:${ratio}%"></div></div>
              </td>
              <td class="ui-tabular">${formatNumber(c.nb_taches)}</td>
              <td><span class="${evalCls}">${escapeHtml(evalTxt)}</span></td>
            </tr>`;
          })
          .join("")
      : `<tr><td colspan="5" class="ui-empty">Aucune campagne créée.</td></tr>`;
  }

  // --- Vue : Clients ---
  function renderClients() {
    const q = (document.getElementById("clientSearch")?.value || "").toLowerCase().trim();
    const filtreType = state.filters.clientType;
    const liste = state.clients.filter((c) => {
      const okType = filtreType === "Tous" || c.type === filtreType;
      const okTexte = !q || c.nom.toLowerCase().includes(q) || c.email.toLowerCase().includes(q);
      return okType && okTexte;
    });

    const tbody = document.getElementById("clientsBody");
    tbody.innerHTML = liste.length
      ? liste
          .map(
            (c) => `
          <tr>
            <td><div class="ui-cell-title">${escapeHtml(c.nom)}</div></td>
            <td>${escapeHtml(c.email)}</td>
            <td class="ui-tabular">${escapeHtml(c.telephone)}</td>
            <td><span class="ui-badge">${escapeHtml(c.type)}</span></td>
            <td class="ui-tabular">${formatNumber(c.nb_demandes)}</td>
            <td>
              <div class="ui-actions">
                <button type="button" class="ui-btn ui-btn--icon" data-edit-client="${c.id}" title="Modifier">${ICONS.edit}</button>
                <button type="button" class="ui-btn ui-btn--icon ui-btn--danger" data-del-client="${c.id}" title="Supprimer">${ICONS.trash}</button>
              </div>
            </td>
          </tr>`
          )
          .join("")
      : `<tr><td colspan="6" class="ui-empty">Aucun client ne correspond à votre recherche.</td></tr>`;

    tbody.querySelectorAll("[data-edit-client]").forEach((b) =>
      b.addEventListener("click", () => {
        const c = state.clients.find((x) => x.id === Number(b.dataset.editClient));
        if (!c) return;
        document.getElementById("clientModalTitle").textContent = "Modifier le client";
        document.getElementById("clientId").value = c.id;
        document.getElementById("clientNom").value = c.nom;
        document.getElementById("clientEmail").value = c.email;
        document.getElementById("clientTel").value = c.telephone;
        document.getElementById("clientType").value = c.type;
        openModal("clientModal");
      })
    );

    tbody.querySelectorAll("[data-del-client]").forEach((b) =>
      b.addEventListener("click", async () => {
        if (!confirm("Supprimer ce client et ses demandes associées ?")) return;
        try {
          await api.deleteClient(Number(b.dataset.delClient));
          showToast("Client supprimé.", "positive");
          await refreshClients();
        } catch (err) {
          showToast(err.message, "error");
        }
      })
    );
  }

  async function refreshClients() {
    state.clients = await api.getClients();
    renderClients();
  }

  async function initClients() {
    fillSelect("clientType", state.options.types_client);
    renderSegmentedFilter("clientTypeFilter", state.options.types_client, state.filters.clientType, (val) => {
      state.filters.clientType = val;
      initClientsFilterOnly();
    });
    document.getElementById("clientSearch").addEventListener("input", renderClients);
    document.getElementById("btnNouveauClient").addEventListener("click", () => {
      document.getElementById("clientForm").reset();
      document.getElementById("clientId").value = "";
      document.getElementById("clientModalTitle").textContent = "Nouveau client";
      openModal("clientModal");
    });

    document.getElementById("clientForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const id = document.getElementById("clientId").value;
      const payload = {
        nom: document.getElementById("clientNom").value,
        email: document.getElementById("clientEmail").value,
        telephone: document.getElementById("clientTel").value,
        type: document.getElementById("clientType").value,
      };
      try {
        if (id) {
          await api.updateClient(Number(id), payload);
          showToast("Client mis à jour.", "positive");
        } else {
          await api.createClient(payload);
          showToast("Client ajouté.", "positive");
        }
        closeModal("clientModal");
        await refreshClients();
      } catch (err) {
        showToast(err.message, "error");
      }
    });

    await refreshClients();
  }

  function initClientsFilterOnly() {
    renderSegmentedFilter("clientTypeFilter", state.options.types_client, state.filters.clientType, (val) => {
      state.filters.clientType = val;
      initClientsFilterOnly();
    });
    renderClients();
  }

  // --- Vue : Demandes ---
  function renderDemandes() {
    const q = (document.getElementById("demandeSearch")?.value || "").toLowerCase().trim();
    const filtre = state.filters.demandeStatut;
    const liste = state.demandes.filter((d) => {
      const okStatut = filtre === "Tous" || d.statut === filtre;
      const okText =
        !q ||
        d.description.toLowerCase().includes(q) ||
        (d.client_nom || "").toLowerCase().includes(q);
      return okStatut && okText;
    });

    const tbody = document.getElementById("demandesBody");
    tbody.innerHTML = liste.length
      ? liste
          .map((d) => {
            const optsStatut = state.options.statuts_demande
              .map((s) => `<option value="${escapeHtml(s)}" ${s === d.statut ? "selected" : ""}>${escapeHtml(s)}</option>`)
              .join("");
            return `
            <tr>
              <td><div class="ui-cell-title">${escapeHtml(d.client_nom || "Client #" + d.client_id)}</div></td>
              <td>${escapeHtml(d.description)}</td>
              <td class="ui-tabular">${escapeHtml(d.dateDemande)}</td>
              <td>
                <select class="ui-select ui-select--inline" data-demande-statut="${d.id}">${optsStatut}</select>
              </td>
              <td>
                ${
                  d.campagne_id
                    ? `<a class="ui-badge ui-badge--positive" href="campagnes.html">Campagne #${d.campagne_id}</a>`
                    : `<span class="ui-muted">Aucune</span>`
                }
              </td>
              <td>
                <div class="ui-actions">
                  ${
                    !d.campagne_id
                      ? `<button type="button" class="ui-btn ui-btn--sm" data-convert-demande="${d.id}" title="Convertir en campagne">${ICONS.rocket} Convertir</button>`
                      : ""
                  }
                  <button type="button" class="ui-btn ui-btn--icon" data-edit-demande="${d.id}" title="Modifier">${ICONS.edit}</button>
                  <button type="button" class="ui-btn ui-btn--icon ui-btn--danger" data-del-demande="${d.id}" title="Supprimer">${ICONS.trash}</button>
                </div>
              </td>
            </tr>`;
          })
          .join("")
      : `<tr><td colspan="6" class="ui-empty">Aucune demande trouvée.</td></tr>`;

    tbody.querySelectorAll("[data-demande-statut]").forEach((sel) =>
      sel.addEventListener("change", async () => {
        try {
          await api.changeDemandeStatut(Number(sel.dataset.demandeStatut), sel.value);
          showToast("Statut de demande mis à jour.", "positive");
          await refreshDemandes();
        } catch (err) {
          showToast(err.message, "error");
          await refreshDemandes();
        }
      })
    );

    tbody.querySelectorAll("[data-convert-demande]").forEach((btn) =>
      btn.addEventListener("click", () => {
        const d = state.demandes.find((x) => x.id === Number(btn.dataset.convertDemande));
        if (!d) return;
        document.getElementById("convertForm").reset();
        document.getElementById("convertDemandeId").value = d.id;
        document.getElementById("convertNom").value = `${d.client_nom || "Client"} — Campagne`;
        document.getElementById("convertObjectif").value = d.description;
        document.getElementById("convertBudget").value = "10000.00";
        document.getElementById("convertDebut").value = todayIso();
        const fin = new Date();
        fin.setDate(fin.getDate() + 30);
        document.getElementById("convertFin").value = fin.toISOString().slice(0, 10);
        openModal("convertModal");
      })
    );

    tbody.querySelectorAll("[data-edit-demande]").forEach((btn) =>
      btn.addEventListener("click", () => {
        const d = state.demandes.find((x) => x.id === Number(btn.dataset.editDemande));
        if (!d) return;
        document.getElementById("demandeModalTitle").textContent = "Modifier la demande";
        document.getElementById("demandeId").value = d.id;
        document.getElementById("demandeClient").value = d.client_id;
        document.getElementById("demandeClient").disabled = true;
        document.getElementById("demandeDate").value = d.dateDemande;
        document.getElementById("demandeStatut").value = d.statut;
        document.getElementById("demandeDesc").value = d.description;
        openModal("demandeModal");
      })
    );

    tbody.querySelectorAll("[data-del-demande]").forEach((btn) =>
      btn.addEventListener("click", async () => {
        if (!confirm("Supprimer cette demande ?")) return;
        try {
          await api.deleteDemande(Number(btn.dataset.delDemande));
          showToast("Demande supprimée.", "positive");
          await refreshDemandes();
        } catch (err) {
          showToast(err.message, "error");
        }
      })
    );
  }

  async function refreshDemandes() {
    const [clients, demandes] = await Promise.all([api.getClients(), api.getDemandes()]);
    state.clients = clients;
    state.demandes = demandes;
    fillSelect("demandeClient", state.clients, { valueKey: "id", labelKey: "nom" });
    renderDemandes();
  }

  async function initDemandes() {
    fillSelect("demandeStatut", state.options.statuts_demande);
    fillSelect("convertStatut", state.options.statuts_campagne);
    const renderDemandeFilter = () => {
      renderSegmentedFilter("demandeStatutFilter", state.options.statuts_demande, state.filters.demandeStatut, (v) => {
        state.filters.demandeStatut = v;
        renderDemandeFilter();
        renderDemandes();
      });
    };
    renderDemandeFilter();

    document.getElementById("demandeSearch").addEventListener("input", renderDemandes);
    document.getElementById("btnNouvelleDemande").addEventListener("click", () => {
      document.getElementById("demandeForm").reset();
      document.getElementById("demandeId").value = "";
      document.getElementById("demandeClient").disabled = false;
      document.getElementById("demandeDate").value = todayIso();
      document.getElementById("demandeStatut").value = "En attente";
      document.getElementById("demandeModalTitle").textContent = "Nouvelle demande";
      openModal("demandeModal");
    });

    document.getElementById("demandeForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const id = document.getElementById("demandeId").value;
      const payload = {
        client_id: Number(document.getElementById("demandeClient").value),
        dateDemande: document.getElementById("demandeDate").value,
        statut: document.getElementById("demandeStatut").value,
        description: document.getElementById("demandeDesc").value,
      };
      try {
        if (id) {
          await api.updateDemande(Number(id), payload);
          showToast("Demande mise à jour.", "positive");
        } else {
          await api.createDemande(payload);
          showToast("Demande créée via client.creerDemande().", "positive");
        }
        closeModal("demandeModal");
        await refreshDemandes();
      } catch (err) {
        showToast(err.message, "error");
      }
    });

    document.getElementById("convertForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const demandeId = Number(document.getElementById("convertDemandeId").value);
      try {
        await api.convertDemande(demandeId, {
          nom: document.getElementById("convertNom").value,
          objectif: document.getElementById("convertObjectif").value,
          budget: document.getElementById("convertBudget").value,
          statut: document.getElementById("convertStatut").value,
          dateDebut: document.getElementById("convertDebut").value,
          dateFin: document.getElementById("convertFin").value,
        });
        closeModal("convertModal");
        showToast("Campagne créée à partir de la demande !", "positive");
        await refreshDemandes();
      } catch (err) {
        showToast(err.message, "error");
      }
    });

    await refreshDemandes();
  }

  // --- Vue : Campagnes ---
  function renderCampagnes() {
    const q = (document.getElementById("campagneSearch")?.value || "").toLowerCase().trim();
    const filtre = state.filters.campagneStatut;
    const liste = state.campagnes.filter((c) => {
      const okStatut = filtre === "Tous" || c.statut === filtre;
      const okText = !q || c.nom.toLowerCase().includes(q) || c.objectif.toLowerCase().includes(q);
      return okStatut && okText;
    });

    const tbody = document.getElementById("campagnesBody");
    tbody.innerHTML = liste.length
      ? liste
          .map((c) => {
            const optsStatut = state.options.statuts_campagne
              .map((s) => `<option value="${escapeHtml(s)}" ${s === c.statut ? "selected" : ""}>${escapeHtml(s)}</option>`)
              .join("");
            return `
            <tr>
              <td>
                <div class="ui-cell-title">${escapeHtml(c.nom)}</div>
                <div class="ui-cell-sub">${escapeHtml(c.objectif)}</div>
              </td>
              <td class="ui-tabular">${escapeHtml(c.dateDebut)} → ${escapeHtml(c.dateFin)}</td>
              <td class="ui-tabular">
                <div class="ui-cell-title">${formatMoney(c.budget)}</div>
                <div class="ui-cell-sub">Dépensé : ${formatMoney(c.total_depenses)}</div>
              </td>
              <td>
                <select class="ui-select ui-select--inline" data-campagne-statut="${c.id}">${optsStatut}</select>
              </td>
              <td class="ui-tabular">${formatNumber(c.nb_taches)}</td>
              <td>
                <div class="ui-actions">
                  <button type="button" class="ui-btn ui-btn--icon" data-detail-campagne="${c.id}" title="Détails">${ICONS.eye}</button>
                  <button type="button" class="ui-btn ui-btn--icon" data-edit-campagne="${c.id}" title="Modifier">${ICONS.edit}</button>
                  <button type="button" class="ui-btn ui-btn--icon ui-btn--danger" data-del-campagne="${c.id}" title="Supprimer">${ICONS.trash}</button>
                </div>
              </td>
            </tr>`;
          })
          .join("")
      : `<tr><td colspan="6" class="ui-empty">Aucune campagne trouvée.</td></tr>`;

    tbody.querySelectorAll("[data-campagne-statut]").forEach((sel) =>
      sel.addEventListener("change", async () => {
        try {
          await api.changeCampagneStatut(Number(sel.dataset.campagneStatut), sel.value);
          showToast("Statut de campagne mis à jour.", "positive");
          await refreshCampagnes();
        } catch (err) {
          showToast(err.message, "error");
          await refreshCampagnes();
        }
      })
    );

    tbody.querySelectorAll("[data-detail-campagne]").forEach((btn) =>
      btn.addEventListener("click", () => {
        const c = state.campagnes.find((x) => x.id === Number(btn.dataset.detailCampagne));
        if (!c) return;
        document.getElementById("campagneDetailTitle").textContent = c.nom;
        const tachesHtml = c.taches.length
          ? c.taches
              .map(
                (t) => `<div style="display:flex;justify-content:space-between;padding:8px 0;border-bottom:1px solid var(--ui-border-subtle)">
                  <div><strong>${escapeHtml(t.titre)}</strong><div class="ui-cell-sub">${escapeHtml(t.employe_nom || "Non assignée")} · Échéance ${escapeHtml(t.dateLimite)}</div></div>
                  <span class="${badgeClass(t.statut)}">${escapeHtml(t.statut)}</span>
                </div>`
              )
              .join("")
          : `<p class="ui-muted">Aucune tâche rattachée pour le moment.</p>`;

        const rapportHtml = c.rapport
          ? `<div class="ui-surface ui-surface--flat" style="padding:12px;background:var(--ui-bg-rail)">
              <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px">
                <strong>Dernier rapport (${escapeHtml(c.rapport.dateRapport)})</strong>
                <span class="${badgeClass(c.rapport.evaluation)}">${escapeHtml(c.rapport.evaluation)}</span>
              </div>
              <div class="ui-tabular ui-cell-sub">
                ${formatNumber(c.rapport.impressions)} impressions · ${formatNumber(c.rapport.clics)} clics · ${formatNumber(c.rapport.conversions)} conversions (${escapeHtml(c.rapport.taux_conversion)}%)
              </div>
            </div>`
          : `<p class="ui-muted">Aucun rapport généré.</p>`;

        document.getElementById("campagneDetailContent").innerHTML = `
          <p class="ui-muted" style="margin-bottom:12px">${escapeHtml(c.objectif)}</p>
          ${c.demande_id ? `<p class="ui-cell-sub" style="margin-bottom:12px">Demande liée : #${c.demande_id}${c.demande_description ? " — " + escapeHtml(c.demande_description) : ""}</p>` : ""}
          <div style="margin-bottom:16px">${rapportHtml}</div>
          <h3 class="ui-eyebrow" style="margin-bottom:6px">Tâches (${c.taches.length})</h3>
          <div>${tachesHtml}</div>
        `;
        openModal("campagneDetailModal");
      })
    );

    tbody.querySelectorAll("[data-edit-campagne]").forEach((btn) =>
      btn.addEventListener("click", () => {
        const c = state.campagnes.find((x) => x.id === Number(btn.dataset.editCampagne));
        if (!c) return;
        document.getElementById("campagneModalTitle").textContent = "Modifier la campagne";
        document.getElementById("campagneId").value = c.id;
        document.getElementById("campagneNom").value = c.nom;
        document.getElementById("campagneObjectif").value = c.objectif;
        document.getElementById("campagneBudget").value = c.budget;
        document.getElementById("campagneStatut").value = c.statut;
        document.getElementById("campagneDebut").value = c.dateDebut;
        document.getElementById("campagneFin").value = c.dateFin;
        document.getElementById("campagneDemandeWrap").style.display = "none";
        openModal("campagneModal");
      })
    );

    tbody.querySelectorAll("[data-del-campagne]").forEach((btn) =>
      btn.addEventListener("click", async () => {
        if (!confirm("Supprimer cette campagne et ses tâches/rapports ?")) return;
        try {
          await api.deleteCampagne(Number(btn.dataset.delCampagne));
          showToast("Campagne supprimée.", "positive");
          await refreshCampagnes();
        } catch (err) {
          showToast(err.message, "error");
        }
      })
    );
  }

  async function refreshCampagnes() {
    const [campagnes, demandes] = await Promise.all([api.getCampagnes(), api.getDemandes()]);
    state.campagnes = campagnes;
    state.demandes = demandes;
    const dispo = demandes.filter((d) => !d.campagne_id);
    fillSelect(
      "campagneDemande",
      dispo.map((d) => ({ id: d.id, label: `#${d.id} — ${d.client_nom || "Client"} : ${d.description.slice(0, 40)}` })),
      { valueKey: "id", labelKey: "label", emptyLabel: "Aucune demande liée" }
    );
    renderCampagnes();
  }

  async function initCampagnes() {
    fillSelect("campagneStatut", state.options.statuts_campagne);
    const renderFilter = () => {
      renderSegmentedFilter("campagneStatutFilter", state.options.statuts_campagne, state.filters.campagneStatut, (v) => {
        state.filters.campagneStatut = v;
        renderFilter();
        renderCampagnes();
      });
    };
    renderFilter();

    document.getElementById("campagneSearch").addEventListener("input", renderCampagnes);
    document.getElementById("btnNouvelleCampagne").addEventListener("click", () => {
      document.getElementById("campagneForm").reset();
      document.getElementById("campagneId").value = "";
      document.getElementById("campagneDebut").value = todayIso();
      const fin = new Date();
      fin.setDate(fin.getDate() + 30);
      document.getElementById("campagneFin").value = fin.toISOString().slice(0, 10);
      document.getElementById("campagneStatut").value = "Plannifié";
      document.getElementById("campagneDemandeWrap").style.display = "";
      document.getElementById("campagneModalTitle").textContent = "Nouvelle campagne";
      openModal("campagneModal");
    });

    document.getElementById("campagneForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const id = document.getElementById("campagneId").value;
      const payload = {
        nom: document.getElementById("campagneNom").value,
        objectif: document.getElementById("campagneObjectif").value,
        budget: document.getElementById("campagneBudget").value,
        statut: document.getElementById("campagneStatut").value,
        dateDebut: document.getElementById("campagneDebut").value,
        dateFin: document.getElementById("campagneFin").value,
        demande_id: document.getElementById("campagneDemande").value || null,
      };
      try {
        if (id) {
          await api.updateCampagne(Number(id), payload);
          showToast("Campagne mise à jour.", "positive");
        } else {
          await api.createCampagne(payload);
          showToast("Campagne créée.", "positive");
        }
        closeModal("campagneModal");
        await refreshCampagnes();
      } catch (err) {
        showToast(err.message, "error");
      }
    });

    await refreshCampagnes();
  }

  // --- Vue : Employés ---
  function renderEmployes() {
    const q = (document.getElementById("employeSearch")?.value || "").toLowerCase().trim();
    const liste = state.employes.filter(
      (e) => !q || e.nom.toLowerCase().includes(q) || e.role.toLowerCase().includes(q) || e.email.toLowerCase().includes(q)
    );

    const tbody = document.getElementById("employesBody");
    tbody.innerHTML = liste.length
      ? liste
          .map(
            (e) => `
          <tr>
            <td><div class="ui-cell-title">${escapeHtml(e.nom)}</div></td>
            <td>${escapeHtml(e.email)}</td>
            <td><span class="ui-badge">${escapeHtml(e.role)}</span></td>
            <td>
              <button type="button" class="ui-btn ui-btn--sm" data-voir-taches="${e.id}">
                ${ICONS.tasks} <span class="ui-tabular">${formatNumber(e.nb_taches)}</span> tâche(s)
              </button>
            </td>
            <td>
              <div class="ui-actions">
                <button type="button" class="ui-btn ui-btn--icon" data-edit-employe="${e.id}" title="Modifier">${ICONS.edit}</button>
                <button type="button" class="ui-btn ui-btn--icon ui-btn--danger" data-del-employe="${e.id}" title="Supprimer">${ICONS.trash}</button>
              </div>
            </td>
          </tr>`
          )
          .join("")
      : `<tr><td colspan="5" class="ui-empty">Aucun employé trouvé.</td></tr>`;

    tbody.querySelectorAll("[data-voir-taches]").forEach((btn) =>
      btn.addEventListener("click", async () => {
        try {
          const emp = await api.getEmploye(Number(btn.dataset.voirTaches));
          document.getElementById("employeTachesTitle").textContent = `Tâches de ${emp.nom}`;
          const taches = emp.taches || [];
          document.getElementById("employeTachesList").innerHTML = taches.length
            ? taches
                .map(
                  (t) => `<div style="display:flex;justify-content:space-between;padding:10px 0;border-bottom:1px solid var(--ui-border-subtle)">
                    <div><strong>${escapeHtml(t.titre)}</strong><div class="ui-cell-sub">${escapeHtml(t.description)} · Échéance ${escapeHtml(t.dateLimite)}</div></div>
                    <span class="${badgeClass(t.statut)}">${escapeHtml(t.statut)}</span>
                  </div>`
                )
                .join("")
            : `<p class="ui-empty">Aucune tâche assignée à cet employé.</p>`;
          openModal("employeTachesModal");
        } catch (err) {
          showToast(err.message, "error");
        }
      })
    );

    tbody.querySelectorAll("[data-edit-employe]").forEach((btn) =>
      btn.addEventListener("click", () => {
        const emp = state.employes.find((x) => x.id === Number(btn.dataset.editEmploye));
        if (!emp) return;
        document.getElementById("employeModalTitle").textContent = "Modifier l'employé";
        document.getElementById("employeId").value = emp.id;
        document.getElementById("employeNom").value = emp.nom;
        document.getElementById("employeEmail").value = emp.email;
        document.getElementById("employeRole").value = emp.role;
        openModal("employeModal");
      })
    );

    tbody.querySelectorAll("[data-del-employe]").forEach((btn) =>
      btn.addEventListener("click", async () => {
        if (!confirm("Supprimer cet employé ?")) return;
        try {
          await api.deleteEmploye(Number(btn.dataset.delEmploye));
          showToast("Employé supprimé.", "positive");
          await refreshEmployes();
        } catch (err) {
          showToast(err.message, "error");
        }
      })
    );
  }

  async function refreshEmployes() {
    state.employes = await api.getEmployes();
    renderEmployes();
  }

  async function initEmployes() {
    document.getElementById("employeSearch").addEventListener("input", renderEmployes);
    document.getElementById("btnNouvelEmploye").addEventListener("click", () => {
      document.getElementById("employeForm").reset();
      document.getElementById("employeId").value = "";
      document.getElementById("employeModalTitle").textContent = "Nouvel employé";
      openModal("employeModal");
    });

    document.getElementById("employeForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const id = document.getElementById("employeId").value;
      const payload = {
        nom: document.getElementById("employeNom").value,
        email: document.getElementById("employeEmail").value,
        role: document.getElementById("employeRole").value,
      };
      try {
        if (id) {
          await api.updateEmploye(Number(id), payload);
          showToast("Employé mis à jour.", "positive");
        } else {
          await api.createEmploye(payload);
          showToast("Employé ajouté.", "positive");
        }
        closeModal("employeModal");
        await refreshEmployes();
      } catch (err) {
        showToast(err.message, "error");
      }
    });

    await refreshEmployes();
  }

  // --- Vue : Tâches ---
  function renderTaches() {
    const q = (document.getElementById("tacheSearch")?.value || "").toLowerCase().trim();
    const filtre = state.filters.tacheStatut;
    const liste = state.taches.filter((t) => {
      const okStatut = filtre === "Tous" || t.statut === filtre;
      const okText =
        !q ||
        t.titre.toLowerCase().includes(q) ||
        t.description.toLowerCase().includes(q) ||
        (t.campagne_nom || "").toLowerCase().includes(q);
      return okStatut && okText;
    });

    const tbody = document.getElementById("tachesBody");
    tbody.innerHTML = liste.length
      ? liste
          .map((t) => {
            const optsStatut = state.options.statuts_tache
              .map((s) => `<option value="${escapeHtml(s)}" ${s === t.statut ? "selected" : ""}>${escapeHtml(s)}</option>`)
              .join("");
            const optsEmp = [
              `<option value="">Non assignée</option>`,
              ...state.employes.map(
                (emp) =>
                  `<option value="${emp.id}" ${emp.id === t.employe_id ? "selected" : ""}>${escapeHtml(emp.nom)}</option>`
              ),
            ].join("");
            return `
            <tr>
              <td>
                <div class="ui-cell-title">${escapeHtml(t.titre)}</div>
                <div class="ui-cell-sub">${escapeHtml(t.description)}</div>
              </td>
              <td>${escapeHtml(t.campagne_nom || "Campagne #" + t.campagne_id)}</td>
              <td class="ui-tabular">${escapeHtml(t.dateLimite)}</td>
              <td>
                <select class="ui-select ui-select--inline" data-assign-tache="${t.id}">${optsEmp}</select>
              </td>
              <td>
                <select class="ui-select ui-select--inline" data-tache-statut="${t.id}">${optsStatut}</select>
              </td>
              <td>
                <div class="ui-actions">
                  <button type="button" class="ui-btn ui-btn--icon" data-edit-tache="${t.id}" title="Modifier">${ICONS.edit}</button>
                  <button type="button" class="ui-btn ui-btn--icon ui-btn--danger" data-del-tache="${t.id}" title="Supprimer">${ICONS.trash}</button>
                </div>
              </td>
            </tr>`;
          })
          .join("")
      : `<tr><td colspan="6" class="ui-empty">Aucune tâche trouvée.</td></tr>`;

    tbody.querySelectorAll("[data-tache-statut]").forEach((sel) =>
      sel.addEventListener("change", async () => {
        try {
          await api.changeTacheStatut(Number(sel.dataset.tacheStatut), sel.value);
          showToast("Statut de tâche mis à jour.", "positive");
          await refreshTaches();
        } catch (err) {
          showToast(err.message, "error");
        }
      })
    );

    tbody.querySelectorAll("[data-assign-tache]").forEach((sel) =>
      sel.addEventListener("change", async () => {
        if (!sel.value) return;
        try {
          await api.assignTache(Number(sel.dataset.assignTache), Number(sel.value));
          showToast("Tâche assignée via tache.assigner().", "positive");
          await refreshTaches();
        } catch (err) {
          showToast(err.message, "error");
        }
      })
    );

    tbody.querySelectorAll("[data-edit-tache]").forEach((btn) =>
      btn.addEventListener("click", () => {
        const t = state.taches.find((x) => x.id === Number(btn.dataset.editTache));
        if (!t) return;
        document.getElementById("tacheModalTitle").textContent = "Modifier la tâche";
        document.getElementById("tacheId").value = t.id;
        document.getElementById("tacheCampagne").value = t.campagne_id;
        document.getElementById("tacheCampagne").disabled = true;
        document.getElementById("tacheTitre").value = t.titre;
        document.getElementById("tacheDesc").value = t.description;
        document.getElementById("tacheLimite").value = t.dateLimite;
        document.getElementById("tacheStatut").value = t.statut;
        document.getElementById("tacheEmploye").value = t.employe_id || "";
        openModal("tacheModal");
      })
    );

    tbody.querySelectorAll("[data-del-tache]").forEach((btn) =>
      btn.addEventListener("click", async () => {
        if (!confirm("Supprimer cette tâche ?")) return;
        try {
          await api.deleteTache(Number(btn.dataset.delTache));
          showToast("Tâche supprimée.", "positive");
          await refreshTaches();
        } catch (err) {
          showToast(err.message, "error");
        }
      })
    );
  }

  async function refreshTaches() {
    const [taches, campagnes, employes] = await Promise.all([
      api.getTaches(),
      api.getCampagnes(),
      api.getEmployes(),
    ]);
    state.taches = taches;
    state.campagnes = campagnes;
    state.employes = employes;
    fillSelect("tacheCampagne", campagnes, { valueKey: "id", labelKey: "nom" });
    fillSelect("tacheEmploye", employes, { valueKey: "id", labelKey: "nom", emptyLabel: "Non assignée" });
    renderTaches();
  }

  async function initTaches() {
    fillSelect("tacheStatut", state.options.statuts_tache);
    const renderFilter = () => {
      renderSegmentedFilter("tacheStatutFilter", state.options.statuts_tache, state.filters.tacheStatut, (v) => {
        state.filters.tacheStatut = v;
        renderFilter();
        renderTaches();
      });
    };
    renderFilter();

    document.getElementById("tacheSearch").addEventListener("input", renderTaches);
    document.getElementById("btnNouvelleTache").addEventListener("click", () => {
      document.getElementById("tacheForm").reset();
      document.getElementById("tacheId").value = "";
      document.getElementById("tacheCampagne").disabled = false;
      document.getElementById("tacheLimite").value = todayIso();
      document.getElementById("tacheStatut").value = "À faire";
      document.getElementById("tacheModalTitle").textContent = "Nouvelle tâche";
      openModal("tacheModal");
    });

    document.getElementById("tacheForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const id = document.getElementById("tacheId").value;
      const payload = {
        campagne_id: Number(document.getElementById("tacheCampagne").value),
        titre: document.getElementById("tacheTitre").value,
        description: document.getElementById("tacheDesc").value,
        dateLimite: document.getElementById("tacheLimite").value,
        statut: document.getElementById("tacheStatut").value,
        employe_id: document.getElementById("tacheEmploye").value || null,
      };
      try {
        if (id) {
          await api.updateTache(Number(id), payload);
          showToast("Tâche mise à jour.", "positive");
        } else {
          await api.createTache(payload);
          showToast("Tâche ajoutée à la campagne.", "positive");
        }
        closeModal("tacheModal");
        await refreshTaches();
      } catch (err) {
        showToast(err.message, "error");
      }
    });

    await refreshTaches();
  }

  // --- Vue : Rapports ---
  function renderRapports() {
    const q = (document.getElementById("rapportSearch")?.value || "").toLowerCase().trim();
    const filtre = state.filters.rapportEval;
    const liste = state.rapports.filter((r) => {
      const okEval = filtre === "Tous" || r.evaluation === filtre;
      const okText = !q || (r.campagne_nom || "").toLowerCase().includes(q);
      return okEval && okText;
    });

    const totalImp = state.rapports.reduce((a, r) => a + r.impressions, 0);
    const totalClics = state.rapports.reduce((a, r) => a + r.clics, 0);
    const totalConv = state.rapports.reduce((a, r) => a + r.conversions, 0);
    const totalDep = state.rapports.reduce((a, r) => a + Number(r.depenses), 0);
    const ctr = totalImp > 0 ? ((totalClics / totalImp) * 100).toFixed(2) : "0.00";
    const convRate = totalClics > 0 ? ((totalConv / totalClics) * 100).toFixed(2) : "0.00";

    document.getElementById("rapportsKpis").innerHTML = `
      <article class="ui-surface ui-kpi">
        <div class="ui-kpi__top"><span class="ui-eyebrow">Impressions</span>${ICONS.eye}</div>
        <div class="ui-kpi__value ui-tabular">${formatNumber(totalImp)}</div>
        <div class="ui-kpi__meta">${formatNumber(state.rapports.length)} rapport(s) généré(s)</div>
      </article>
      <article class="ui-surface ui-kpi">
        <div class="ui-kpi__top"><span class="ui-eyebrow">Clics &amp; CTR</span>${ICONS.rocket}</div>
        <div class="ui-kpi__value ui-tabular">${formatNumber(totalClics)}</div>
        <div class="ui-kpi__meta">CTR cumulé : ${ctr} %</div>
      </article>
      <article class="ui-surface ui-kpi">
        <div class="ui-kpi__top"><span class="ui-eyebrow">Conversions</span>${ICONS.trending}</div>
        <div class="ui-kpi__value ui-tabular">${formatNumber(totalConv)}</div>
        <div class="ui-kpi__meta">Taux moyen : ${convRate} %</div>
      </article>
      <article class="ui-surface ui-kpi">
        <div class="ui-kpi__top"><span class="ui-eyebrow">Dépenses cumulées</span>${ICONS.wallet}</div>
        <div class="ui-kpi__value ui-tabular">${formatMoney(totalDep)}</div>
        <div class="ui-kpi__meta">Investissement média mesuré</div>
      </article>
    `;

    const tbody = document.getElementById("rapportsBody");
    tbody.innerHTML = liste.length
      ? liste
          .map(
            (r) => `
          <tr>
            <td>
              <div class="ui-cell-title">${escapeHtml(r.campagne_nom || "Campagne #" + r.campagne_id)}</div>
              <div class="ui-cell-sub">Budget : ${formatMoney(r.budget)}</div>
            </td>
            <td class="ui-tabular">${escapeHtml(r.dateRapport)}</td>
            <td class="ui-tabular">${formatNumber(r.impressions)}</td>
            <td class="ui-tabular">${formatNumber(r.clics)}</td>
            <td class="ui-tabular">${formatNumber(r.conversions)}</td>
            <td class="ui-tabular"><strong>${escapeHtml(r.taux_conversion)} %</strong></td>
            <td class="ui-tabular">
              <div>${formatMoney(r.depenses)}</div>
              <div class="ui-cell-sub">CPA : ${formatMoney(r.cout_par_conversion)}</div>
            </td>
            <td><span class="${badgeClass(r.evaluation)}">${escapeHtml(r.evaluation)}</span></td>
            <td>
              <button type="button" class="ui-btn ui-btn--icon ui-btn--danger" data-del-rapport="${r.id}" title="Supprimer">${ICONS.trash}</button>
            </td>
          </tr>`
          )
          .join("")
      : `<tr><td colspan="9" class="ui-empty">Aucun rapport disponible.</td></tr>`;

    tbody.querySelectorAll("[data-del-rapport]").forEach((btn) =>
      btn.addEventListener("click", async () => {
        if (!confirm("Supprimer ce rapport de performance ?")) return;
        try {
          await api.deleteRapport(Number(btn.dataset.delRapport));
          showToast("Rapport supprimé.", "positive");
          await refreshRapports();
        } catch (err) {
          showToast(err.message, "error");
        }
      })
    );
  }

  async function refreshRapports() {
    const [rapports, campagnes] = await Promise.all([api.getRapports(), api.getCampagnes()]);
    state.rapports = rapports;
    state.campagnes = campagnes;
    fillSelect("rapportCampagne", campagnes, { valueKey: "id", labelKey: "nom" });
    renderRapports();
  }

  async function initRapports() {
    const evals = ["Excellente", "Bonne", "Moyenne", "Faible"];
    const renderFilter = () => {
      renderSegmentedFilter("rapportEvalFilter", evals, state.filters.rapportEval, (v) => {
        state.filters.rapportEval = v;
        renderFilter();
        renderRapports();
      });
    };
    renderFilter();

    document.getElementById("rapportSearch").addEventListener("input", renderRapports);
    document.getElementById("btnNouveauRapport").addEventListener("click", () => {
      document.getElementById("rapportForm").reset();
      document.getElementById("rapportDate").value = todayIso();
      openModal("rapportModal");
    });

    document.getElementById("rapportForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        await api.createRapport({
          campagne_id: Number(document.getElementById("rapportCampagne").value),
          dateRapport: document.getElementById("rapportDate").value,
          impressions: Number(document.getElementById("rapportImpressions").value),
          clics: Number(document.getElementById("rapportClics").value),
          conversions: Number(document.getElementById("rapportConversions").value),
          depenses: document.getElementById("rapportDepenses").value,
        });
        closeModal("rapportModal");
        showToast("Rapport généré et performance évaluée !", "positive");
        await refreshRapports();
      } catch (err) {
        showToast(err.message, "error");
      }
    });

    await refreshRapports();
  }

  // --- Initialisation globale ---
  document.addEventListener("DOMContentLoaded", async () => {
    setupCommonEvents();
    const page = document.body.dataset.page;
    try {
      state.options = await api.getOptions();
      if (page === "dashboard") await initDashboard();
      else if (page === "clients") await initClients();
      else if (page === "demandes") await initDemandes();
      else if (page === "campagnes") await initCampagnes();
      else if (page === "employes") await initEmployes();
      else if (page === "taches") await initTaches();
      else if (page === "rapports") await initRapports();
    } catch (err) {
      showToast(`Erreur de chargement : ${err.message}`, "error");
    }
  });
})();
