(() => {
  const state = {
    meta: null,
    user: null,
    properties: [],
    myProperties: [],
    view: "catalog", // "catalog" | "dashboard"
    selectedPortal: "",
    visibleCount: 24,
    pageSize: 24,
    selectedFiles: [],
    selectedCoverIndex: 0,
    editingProperty: null,
    galleryPhotos: [],
    galleryIndex: 0,
  };

  // DOM helpers
  const $ = (id) => document.getElementById(id);

  function showToast(message, isError = false) {
    const container = $("toastContainer");
    const toast = document.createElement("div");
    toast.className = `toast${isError ? " error" : ""}`;
    toast.textContent = message;
    container.appendChild(toast);
    setTimeout(() => toast.remove(), 4200);
  }

  function formatBRL(value) {
    const num = Number(value || 0);
    return new Intl.NumberFormat("pt-BR", {
      style: "currency",
      currency: "BRL",
      maximumFractionDigits: 0,
    }).format(num);
  }

  function formatPhoneDisplay(digits) {
    if (!digits) return "Não informado";
    const clean = String(digits).replace(/\D/g, "");
    const local = clean.startsWith("55") && clean.length >= 12 ? clean.slice(2) : clean;
    if (local.length === 11) {
      return `(${local.slice(0, 2)}) ${local.slice(2, 7)}-${local.slice(7)}`;
    }
    if (local.length === 10) {
      return `(${local.slice(0, 2)}) ${local.slice(2, 6)}-${local.slice(6)}`;
    }
    return digits;
  }

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  async function apiFetch(url, options = {}) {
    const res = await fetch(url, {
      credentials: "same-origin",
      ...options,
    });
    const contentType = res.headers.get("content-type") || "";
    const data = contentType.includes("application/json") ? await res.json() : null;
    if (!res.ok) {
      const detail = data?.detail || `Erro na requisição (${res.status})`;
      throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
    }
    return data;
  }

  // Modals
  function openModal(id) {
    $(id).classList.remove("hidden");
    document.body.style.overflow = "hidden";
  }

  function closeModal(id) {
    $(id).classList.add("hidden");
    const anyOpen = document.querySelector(".modal-backdrop:not(.hidden)");
    if (!anyOpen) {
      document.body.style.overflow = "";
    }
  }

  // Views
  function setView(view) {
    state.view = view;
    if (view === "dashboard") {
      $("catalogView").classList.add("hidden");
      $("dashboardView").classList.remove("hidden");
      loadMyProperties();
    } else {
      $("dashboardView").classList.add("hidden");
      $("catalogView").classList.remove("hidden");
      loadProperties();
    }
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  // Render Navbar Auth State
  function renderNavbar() {
    const container = $("navActions");
    if (!state.user) {
      container.innerHTML = `
        <button type="button" class="btn btn-primary" id="openAuthBtn">
          Anunciar Imóvel
        </button>
      `;
      $("openAuthBtn").addEventListener("click", () => openModal("authModal"));
      return;
    }

    container.innerHTML = `
      <span class="user-pill" title="${escapeHtml(state.user.email)}">
        👤 ${escapeHtml(state.user.name.split(" ")[0])}
      </span>
      <button type="button" class="btn btn-outline btn-sm" id="navDashboardBtn">Meus Imóveis</button>
      <button type="button" class="btn btn-primary btn-sm" id="navNewPropBtn">+ Cadastrar</button>
      <button type="button" class="btn btn-ghost btn-sm" id="logoutBtn">Sair</button>
    `;

    $("navDashboardBtn").addEventListener("click", () => setView("dashboard"));
    $("navNewPropBtn").addEventListener("click", () => openPropertyForm(null));
    $("logoutBtn").addEventListener("click", handleLogout);
  }

  // Populate select options from /api/meta
  function populateMetaControls() {
    const { regions, property_types, amenities } = state.meta;
    const regionNames = Object.keys(regions);

    // Filter selects
    const filterRegion = $("filterRegion");
    filterRegion.innerHTML = `<option value="">Butantã e Rio Pequeno</option>` +
      regionNames.map((r) => `<option value="${escapeHtml(r)}">${escapeHtml(r)}</option>`).join("");

    const filterType = $("filterType");
    filterType.innerHTML = `<option value="">Todos os tipos</option>` +
      property_types.map((t) => `<option value="${escapeHtml(t)}">${escapeHtml(t)}</option>`).join("");

    updateNeighborhoodSelect($("filterRegion").value, $("filterNeighborhood"), true);

    // Form selects
    $("propType").innerHTML = property_types
      .map((t) => `<option value="${escapeHtml(t)}">${escapeHtml(t)}</option>`)
      .join("");

    $("propRegion").innerHTML = regionNames
      .map((r) => `<option value="${escapeHtml(r)}">${escapeHtml(r)}</option>`)
      .join("");

    updateNeighborhoodSelect($("propRegion").value, $("propNeighborhood"), false);

    // Amenities checkboxes
    $("amenitiesCheckboxes").innerHTML = amenities
      .map(
        (am) => `
        <label class="amenity-check">
          <input type="checkbox" name="amenities" value="${escapeHtml(am)}" />
          <span>${escapeHtml(am)}</span>
        </label>
      `
      )
      .join("");
  }

  function updateNeighborhoodSelect(regionValue, selectEl, includeAllOption) {
    const regions = state.meta.regions;
    let list = [];
    if (regionValue && regions[regionValue]) {
      list = regions[regionValue];
    } else {
      list = Object.values(regions).flat();
    }
    const prefix = includeAllOption ? `<option value="">Todos os bairros</option>` : "";
    selectEl.innerHTML = prefix + list.map((b) => `<option value="${escapeHtml(b)}">${escapeHtml(b)}</option>`).join("");
  }

  // Catalog loading & rendering
  async function loadProperties() {
    const params = new URLSearchParams();
    const search = $("filterSearch").value.trim();
    const transaction = $("filterTransaction").value;
    const region = $("filterRegion").value;
    const neighborhood = $("filterNeighborhood").value;
    const propType = $("filterType").value;
    const minPrice = $("filterMinPrice").value;
    const maxPrice = $("filterMaxPrice").value;
    const minBedrooms = $("filterBedrooms").value;
    const minParking = $("filterParking").value;
    const sourceType = $("filterSource").value;
    const sort = $("filterSort").value;

    if (search) params.set("search", search);
    if (transaction) params.set("transaction_type", transaction);
    if (region) params.set("region", region);
    if (neighborhood) params.set("neighborhood", neighborhood);
    if (propType) params.set("property_type", propType);
    if (minPrice) params.set("min_price", minPrice);
    if (maxPrice) params.set("max_price", maxPrice);
    if (minBedrooms) params.set("min_bedrooms", minBedrooms);
    if (minParking) params.set("min_parking", minParking);
    if (sourceType) params.set("source_type", sourceType);
    if (state.selectedPortal) params.set("source_portal", state.selectedPortal);
    if (sort) params.set("sort", sort);

    try {
      const data = await apiFetch(`/api/properties?${params.toString()}`);
      state.properties = data.items || [];
      state.visibleCount = state.pageSize;
      renderCatalog();
    } catch (err) {
      showToast(err.message, true);
    }
  }

  function renderCatalog() {
    const grid = $("propertiesGrid");
    const empty = $("emptyState");
    const loadMoreWrap = $("loadMoreWrapper");
    const loadMoreBtn = $("loadMoreBtn");
    const total = state.properties.length;
    const shownItems = state.properties.slice(0, state.visibleCount);

    $("statTotalCount").textContent = String(total);
    const portalNote = state.selectedPortal ? ` • Fonte: ${state.selectedPortal}` : "";
    $("resultsSubtitle").textContent =
      total === 1
        ? `1 imóvel encontrado nos bairros selecionados${portalNote}`
        : `Mostrando ${shownItems.length} de ${total} imóveis nos bairros selecionados${portalNote}`;

    if (total === 0) {
      grid.innerHTML = "";
      empty.classList.remove("hidden");
      loadMoreWrap.classList.add("hidden");
      return;
    }

    empty.classList.add("hidden");
    grid.innerHTML = shownItems.map(renderPropertyCard).join("");

    if (shownItems.length < total) {
      loadMoreWrap.classList.remove("hidden");
      loadMoreBtn.textContent = `Carregar mais imóveis (${total - shownItems.length} restantes)`;
    } else {
      loadMoreWrap.classList.add("hidden");
    }

    grid.querySelectorAll("[data-open-detail]").forEach((el) => {
      el.addEventListener("click", () => {
        const id = Number(el.dataset.openDetail);
        openPropertyDetail(id);
      });
    });
  }

  function renderPropertyCard(prop) {
    const isAluguel = prop.transaction_type === "aluguel";
    const badgeClass = isAluguel ? "badge-aluguel" : "badge-venda";
    const badgeLabel = isAluguel ? "Aluguel" : "Venda";
    const priceSuffix = isAluguel ? "<small>/mês</small>" : "";
    const costsParts = [];
    if (prop.condo_fee > 0) costsParts.push(`Cond. ${formatBRL(prop.condo_fee)}`);
    if (prop.iptu > 0) costsParts.push(`IPTU ${formatBRL(prop.iptu)}`);
    const extraTotal = Number(prop.monthly_extra_costs || 0);
    const totalMonthly = Number(prop.total_monthly_cost || 0);
    const totalMonthlyBadge =
      isAluguel && extraTotal > 0
        ? `<span class="card-total-monthly">Total est.: ${formatBRL(totalMonthly)}/mês</span>`
        : !isAluguel && extraTotal > 0
        ? `<span class="card-total-monthly">Custos mensais: ${formatBRL(extraTotal)}/mês</span>`
        : "";

    const photoHtml = prop.cover_photo
      ? `<img src="${escapeHtml(prop.cover_photo)}" alt="${escapeHtml(prop.title)}" loading="lazy" referrerpolicy="no-referrer" onerror="this.onerror=null;this.outerHTML='<div class=&quot;card-placeholder&quot;>Foto indisponível</div>';" />`
      : `<div class="card-placeholder">Sem foto</div>`;

    const waBtn = prop.whatsapp_url
      ? `<a class="btn btn-whatsapp btn-sm" href="${escapeHtml(prop.whatsapp_url)}" target="_blank" rel="noopener noreferrer">
           WhatsApp
         </a>`
      : `<button type="button" class="btn btn-outline btn-sm" disabled>Sem WhatsApp</button>`;

    return `
      <article class="property-card">
        <div class="card-media" data-open-detail="${prop.id}">
          ${photoHtml}
          <div class="card-badges">
            <span class="badge ${badgeClass}">${badgeLabel}</span>
            <span class="badge badge-type">${escapeHtml(prop.property_type)}</span>
            ${prop.source_type === "portal" && prop.source_portal ? `<span class="badge badge-portal">🌐 ${escapeHtml(prop.source_portal)}</span>` : ""}
          </div>
          ${prop.photos.length > 0 ? `<span class="photo-count-badge">📷 ${prop.photos.length}</span>` : ""}
        </div>

        <div class="card-body">
          <div class="card-price-row">
            <div class="card-price">${formatBRL(prop.price)}${priceSuffix}</div>
          </div>
          ${
            costsParts.length
              ? `<div class="card-costs">
                   <span>${costsParts.join(" • ")}</span>
                   ${totalMonthlyBadge}
                 </div>`
              : ""
          }

          <h3 class="card-title" data-open-detail="${prop.id}">${escapeHtml(prop.title)}</h3>

          <div class="card-location">
            📍 ${escapeHtml(prop.neighborhood)} • ${escapeHtml(prop.region)}, SP
          </div>

          <div class="card-specs">
            ${prop.area_sqm ? `<span>📐 ${prop.area_sqm} m²</span>` : ""}
            <span>🛏️ ${prop.bedrooms} qto${prop.bedrooms === 1 ? "" : "s"}</span>
            <span>🚿 ${prop.bathrooms} banh.</span>
            <span>🚗 ${prop.parking_spaces} vaga${prop.parking_spaces === 1 ? "" : "s"}</span>
          </div>

          <div class="card-actions">
            <button type="button" class="btn btn-outline btn-sm" data-open-detail="${prop.id}">Ver detalhes</button>
            ${waBtn}
          </div>
        </div>
      </article>
    `;
  }

  // Detail Modal & Gallery
  async function openPropertyDetail(propertyId) {
    try {
      const prop = await apiFetch(`/api/properties/${propertyId}`);
      state.galleryPhotos = prop.photos || [];
      state.galleryIndex = 0;
      renderPropertyDetail(prop);
      openModal("detailModal");
    } catch (err) {
      showToast(err.message, true);
    }
  }

  function renderPropertyDetail(prop) {
    const isAluguel = prop.transaction_type === "aluguel";
    const badgeClass = isAluguel ? "badge-aluguel" : "badge-venda";
    const badgeLabel = isAluguel ? "Aluguel" : "Venda";
    const priceSuffix = isAluguel ? " /mês" : "";

    const hasPhotos = state.galleryPhotos.length > 0;
    const mainPhotoHtml = hasPhotos
      ? `<img id="galleryMainImg" src="${escapeHtml(state.galleryPhotos[0].file_url)}" alt="${escapeHtml(prop.title)}" referrerpolicy="no-referrer" onerror="this.onerror=null;this.src='/static/seed_images/sobrado-bonfiglioli.jpg';" />`
      : `<div class="card-placeholder">Sem fotos cadastradas</div>`;

    const navBtns = state.galleryPhotos.length > 1
      ? `<button type="button" class="gallery-nav gallery-prev" id="galleryPrevBtn" aria-label="Foto anterior">‹</button>
         <button type="button" class="gallery-nav gallery-next" id="galleryNextBtn" aria-label="Próxima foto">›</button>`
      : "";

    const thumbsHtml = state.galleryPhotos.length > 1
      ? `<div class="gallery-thumbs">
          ${state.galleryPhotos
            .map(
              (p, idx) => `
              <button type="button" class="gallery-thumb ${idx === 0 ? "active" : ""}" data-thumb-idx="${idx}">
                <img src="${escapeHtml(p.file_url)}" alt="Miniatura ${idx + 1}" referrerpolicy="no-referrer" />
              </button>
            `
            )
            .join("")}
         </div>`
      : "";

    const amenitiesHtml = prop.amenities?.length
      ? `<div class="amenities-pills">${prop.amenities
          .map((a) => `<span class="amenity-pill">✓ ${escapeHtml(a)}</span>`)
          .join("")}</div>`
      : "";

    $("detailModalBody").innerHTML = `
      <div class="detail-gallery">
        <div class="gallery-main">
          ${mainPhotoHtml}
          ${navBtns}
        </div>
        ${thumbsHtml}
      </div>

      <div class="detail-grid">
        <div>
          <div style="display:flex; gap:8px; flex-wrap:wrap; margin-bottom:10px;">
            <span class="badge ${badgeClass}">${badgeLabel}</span>
            <span class="badge badge-type">${escapeHtml(prop.property_type)}</span>
            <span class="badge badge-status-${escapeHtml(prop.status)}">${escapeHtml(prop.status)}</span>
            ${prop.source_type === "portal" && prop.source_portal ? `<span class="badge badge-portal">🌐 Portal: ${escapeHtml(prop.source_portal)}</span>` : ""}
          </div>

          <h2 id="detailTitle" style="font-size:1.55rem; color:var(--forest-dark); margin-bottom:6px;">
            ${escapeHtml(prop.title)}
          </h2>
          <p class="muted" style="margin:0 0 8px;">
            📍 ${escapeHtml(prop.neighborhood)} — Região do ${escapeHtml(prop.region)}, São Paulo
            ${prop.address_hint ? ` • ${escapeHtml(prop.address_hint)}` : ""}
          </p>

          <div class="detail-specs-grid">
            <div class="spec-box"><strong>${prop.area_sqm || "—"} m²</strong><span>Área</span></div>
            <div class="spec-box"><strong>${prop.bedrooms}</strong><span>Quartos</span></div>
            <div class="spec-box"><strong>${prop.suites}</strong><span>Suítes</span></div>
            <div class="spec-box"><strong>${prop.bathrooms}</strong><span>Banheiros</span></div>
            <div class="spec-box"><strong>${prop.parking_spaces}</strong><span>Vagas</span></div>
          </div>

          ${amenitiesHtml}

          <h4 style="margin-bottom:8px;">Sobre este imóvel</h4>
          <p style="white-space:pre-line; margin:0; color:var(--text);">
            ${escapeHtml(prop.description || "Sem descrição adicional.")}
          </p>
        </div>

        <aside class="contact-card">
          <span class="muted" style="font-size:0.82rem; font-weight:700; text-transform:uppercase;">
            Valor de ${badgeLabel}
          </span>
          <div class="contact-price">${formatBRL(prop.price)}${priceSuffix}</div>
          <div class="contact-costs">
            <span>Condomínio mensal: <strong>${prop.condo_fee > 0 ? formatBRL(prop.condo_fee) : "Não informado"}</strong></span>
            <span>IPTU mensal: <strong>${prop.iptu > 0 ? formatBRL(prop.iptu) : "Não informado"}</strong></span>
            ${
              Number(prop.monthly_extra_costs || 0) > 0
                ? `<div class="cost-total-row">
                     <span>${isAluguel ? "Total mensal estimado" : "Custos mensais (Cond. + IPTU)"}</span>
                     <strong>${formatBRL(isAluguel ? prop.total_monthly_cost : prop.monthly_extra_costs)}/mês</strong>
                   </div>`
                : ""
            }
          </div>

          <div>
            <small class="muted">Anunciado por</small>
            <div style="font-weight:700;">${escapeHtml(prop.owner_name)}</div>
            <small class="muted">WhatsApp: ${escapeHtml(formatPhoneDisplay(prop.effective_whatsapp))}</small>
          </div>

          ${
            prop.whatsapp_url
              ? `<a href="${escapeHtml(prop.whatsapp_url)}" target="_blank" rel="noopener noreferrer" class="btn btn-whatsapp btn-full">
                   💬 Entrar em contato via WhatsApp
                 </a>`
              : `<button type="button" class="btn btn-outline btn-full" disabled>WhatsApp indisponível</button>`
          }
          ${
            prop.external_url
              ? `<a href="${escapeHtml(prop.external_url)}" target="_blank" rel="noopener noreferrer" class="btn btn-outline btn-full">
                   🌐 Ver oferta original em ${escapeHtml(prop.source_portal || "portal")} ↗
                 </a>`
              : ""
          }
          <small class="muted" style="text-align:center;">
            A mensagem já vai preenchida com os dados deste imóvel.
          </small>
        </aside>
      </div>
    `;

    if (state.galleryPhotos.length > 1) {
      $("galleryPrevBtn").addEventListener("click", () => setGalleryIndex(state.galleryIndex - 1));
      $("galleryNextBtn").addEventListener("click", () => setGalleryIndex(state.galleryIndex + 1));
      $("detailModalBody").querySelectorAll("[data-thumb-idx]").forEach((btn) => {
        btn.addEventListener("click", () => setGalleryIndex(Number(btn.dataset.thumbIdx)));
      });
    }
  }

  function setGalleryIndex(idx) {
    const len = state.galleryPhotos.length;
    if (!len) return;
    state.galleryIndex = (idx + len) % len;
    const mainImg = $("galleryMainImg");
    if (mainImg) {
      mainImg.src = state.galleryPhotos[state.galleryIndex].file_url;
    }
    $("detailModalBody").querySelectorAll(".gallery-thumb").forEach((el, i) => {
      el.classList.toggle("active", i === state.galleryIndex);
    });
  }

  // Auth
  async function loadCurrentUser() {
    try {
      const data = await apiFetch("/api/auth/me");
      state.user = data.user;
      renderNavbar();
    } catch {
      state.user = null;
      renderNavbar();
    }
  }

  async function handleLogin(e) {
    e.preventDefault();
    try {
      const data = await apiFetch("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          email: $("loginEmail").value.trim(),
          password: $("loginPassword").value,
        }),
      });
      state.user = data.user;
      renderNavbar();
      closeModal("authModal");
      showToast(`Bem-vindo(a), ${state.user.name}!`);
      setView("dashboard");
    } catch (err) {
      showToast(err.message, true);
    }
  }

  async function handleRegister(e) {
    e.preventDefault();
    try {
      const data = await apiFetch("/api/auth/register", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: $("regName").value.trim(),
          email: $("regEmail").value.trim(),
          whatsapp: $("regWhatsapp").value.trim(),
          password: $("regPassword").value,
        }),
      });
      state.user = data.user;
      renderNavbar();
      closeModal("authModal");
      showToast("Conta criada com sucesso! Você já pode cadastrar seus imóveis.");
      setView("dashboard");
    } catch (err) {
      showToast(err.message, true);
    }
  }

  async function handleLogout() {
    await apiFetch("/api/auth/logout", { method: "POST" });
    state.user = null;
    renderNavbar();
    showToast("Você saiu da sua conta.");
    setView("catalog");
  }

  // Advertiser Dashboard
  async function loadMyProperties() {
    if (!state.user) {
      openModal("authModal");
      return;
    }
    $("dashboardUserInfo").textContent = `${state.user.name} • ${state.user.email} • WhatsApp ${formatPhoneDisplay(state.user.whatsapp)}`;

    try {
      const data = await apiFetch("/api/my-properties");
      state.myProperties = data.items || [];
      renderDashboard();
    } catch (err) {
      showToast(err.message, true);
    }
  }

  function renderDashboard() {
    const items = state.myProperties;
    const available = items.filter((p) => p.status === "disponivel").length;
    const closed = items.length - available;

    $("dashboardStats").innerHTML = `
      <div class="dash-stat-card"><strong>${items.length}</strong><span>Imóveis cadastrados</span></div>
      <div class="dash-stat-card"><strong>${available}</strong><span>Disponíveis na vitrine</span></div>
      <div class="dash-stat-card"><strong>${closed}</strong><span>Vendidos ou alugados</span></div>
    `;

    const list = $("myPropertiesList");
    if (!items.length) {
      list.innerHTML = `
        <div class="empty-state">
          <div class="empty-icon">🏠</div>
          <h3>Você ainda não cadastrou nenhum imóvel</h3>
          <p>Clique em "+ Cadastrar Novo Imóvel" para publicar sua primeira casa no Butantã ou Rio Pequeno.</p>
          <button type="button" class="btn btn-primary" id="dashEmptyNewBtn">+ Cadastrar Primeiro Imóvel</button>
        </div>
      `;
      $("dashEmptyNewBtn").addEventListener("click", () => openPropertyForm(null));
      return;
    }

    list.innerHTML = items
      .map((prop) => {
        const thumb = prop.cover_photo
          ? `<img src="${escapeHtml(prop.cover_photo)}" alt="${escapeHtml(prop.title)}" referrerpolicy="no-referrer" />`
          : `<div class="card-placeholder">Sem foto</div>`;
        const isAluguel = prop.transaction_type === "aluguel";
        return `
          <div class="my-prop-row">
            <div class="my-prop-thumb">${thumb}</div>
            <div class="my-prop-info">
              <div style="display:flex; gap:6px; flex-wrap:wrap;">
                <span class="badge ${isAluguel ? "badge-aluguel" : "badge-venda"}">${isAluguel ? "Aluguel" : "Venda"}</span>
                <span class="badge badge-type">${escapeHtml(prop.property_type)}</span>
                <span class="badge badge-status-${escapeHtml(prop.status)}">${escapeHtml(prop.status)}</span>
              </div>
              <h4>${escapeHtml(prop.title)}</h4>
              <div class="muted" style="font-size:0.86rem;">
                📍 ${escapeHtml(prop.neighborhood)} (${escapeHtml(prop.region)}) •
                <strong>${formatBRL(prop.price)}${isAluguel ? "/mês" : ""}</strong> •
                📷 ${prop.photos.length} foto${prop.photos.length === 1 ? "" : "s"}
              </div>
            </div>
            <div class="my-prop-controls">
              <select class="status-select" data-status-id="${prop.id}" aria-label="Status do imóvel">
                <option value="disponivel" ${prop.status === "disponivel" ? "selected" : ""}>Disponível</option>
                <option value="vendido" ${prop.status === "vendido" ? "selected" : ""}>Vendido</option>
                <option value="alugado" ${prop.status === "alugado" ? "selected" : ""}>Alugado</option>
              </select>
              <div class="my-prop-buttons">
                <button type="button" class="btn btn-outline btn-sm" data-view-id="${prop.id}">Ver</button>
                <button type="button" class="btn btn-outline btn-sm" data-edit-id="${prop.id}">Editar</button>
                <button type="button" class="btn btn-danger-outline btn-sm" data-delete-id="${prop.id}">Excluir</button>
              </div>
            </div>
          </div>
        `;
      })
      .join("");

    list.querySelectorAll("[data-status-id]").forEach((sel) => {
      sel.addEventListener("change", async () => {
        try {
          await apiFetch(`/api/properties/${sel.dataset.statusId}/status`, {
            method: "PATCH",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ status: sel.value }),
          });
          showToast("Status atualizado com sucesso!");
          loadMyProperties();
        } catch (err) {
          showToast(err.message, true);
        }
      });
    });

    list.querySelectorAll("[data-view-id]").forEach((btn) => {
      btn.addEventListener("click", () => openPropertyDetail(Number(btn.dataset.viewId)));
    });

    list.querySelectorAll("[data-edit-id]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const prop = state.myProperties.find((p) => p.id === Number(btn.dataset.editId));
        if (prop) openPropertyForm(prop);
      });
    });

    list.querySelectorAll("[data-delete-id]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        if (!window.confirm("Tem certeza que deseja excluir este imóvel e todas as suas fotos?")) return;
        try {
          await apiFetch(`/api/properties/${btn.dataset.deleteId}`, { method: "DELETE" });
          showToast("Imóvel excluído.");
          loadMyProperties();
        } catch (err) {
          showToast(err.message, true);
        }
      });
    });
  }

  // Create / Edit Property Modal
  function openPropertyForm(prop) {
    if (!state.user) {
      openModal("authModal");
      return;
    }

    state.editingProperty = prop || null;
    state.selectedFiles = [];
    state.selectedCoverIndex = 0;
    $("propPhotosInput").value = "";
    renderNewPhotosPreview();

    const isEdit = Boolean(prop);
    $("propertyFormTitle").textContent = isEdit ? "Editar Imóvel" : "Cadastrar Novo Imóvel";
    $("savePropertyBtn").textContent = isEdit ? "Salvar Alterações" : "Publicar Imóvel";
    $("photosInputLabel").textContent = isEdit
      ? "Adicionar novas fotos (JPG, PNG ou WEBP)"
      : "Fotos do imóvel (JPG, PNG ou WEBP — até 12 fotos)";

    $("propId").value = isEdit ? String(prop.id) : "";
    $("propTitle").value = isEdit ? prop.title : "";
    $("propTransaction").value = isEdit ? prop.transaction_type : "venda";
    $("propType").value = isEdit ? prop.property_type : state.meta.property_types[0];

    const regionVal = isEdit ? prop.region : Object.keys(state.meta.regions)[0];
    $("propRegion").value = regionVal;
    updateNeighborhoodSelect(regionVal, $("propNeighborhood"), false);
    if (isEdit) {
      $("propNeighborhood").value = prop.neighborhood;
    }

    $("propAddressHint").value = isEdit ? prop.address_hint : "";
    $("propPrice").value = isEdit ? prop.price : "";
    $("propIptu").value = isEdit ? prop.iptu : 0;
    $("propCondo").value = isEdit ? prop.condo_fee : 0;
    $("propArea").value = isEdit ? prop.area_sqm : 150;
    $("propBedrooms").value = isEdit ? prop.bedrooms : 3;
    $("propSuites").value = isEdit ? prop.suites : 1;
    $("propBathrooms").value = isEdit ? prop.bathrooms : 2;
    $("propParking").value = isEdit ? prop.parking_spaces : 2;
    $("propWhatsapp").value = isEdit ? formatPhoneDisplay(prop.contact_whatsapp) : formatPhoneDisplay(state.user.whatsapp);
    $("propDescription").value = isEdit ? prop.description : "";

    const selectedAmenities = new Set(isEdit ? prop.amenities || [] : []);
    $("amenitiesCheckboxes").querySelectorAll('input[name="amenities"]').forEach((cb) => {
      cb.checked = selectedAmenities.has(cb.value);
    });

    if (isEdit) {
      $("existingPhotosSection").classList.remove("hidden");
      renderExistingPhotos(prop);
    } else {
      $("existingPhotosSection").classList.add("hidden");
    }

    openModal("propertyFormModal");
  }

  function renderExistingPhotos(prop) {
    const grid = $("existingPhotosGrid");
    if (!prop.photos?.length) {
      grid.innerHTML = `<p class="muted" style="margin:0;">Nenhuma foto cadastrada ainda.</p>`;
      return;
    }

    grid.innerHTML = prop.photos
      .map(
        (photo) => `
        <div class="preview-item ${photo.is_cover ? "is-cover" : ""}">
          <img src="${escapeHtml(photo.file_url)}" alt="Foto do imóvel" />
          <div class="preview-actions">
            <button type="button" class="preview-btn ${photo.is_cover ? "cover-active" : ""}" data-set-cover="${photo.id}">
              ${photo.is_cover ? "★ Capa" : "Capa"}
            </button>
            <button type="button" class="preview-btn remove-btn" data-remove-existing="${photo.id}">Excluir</button>
          </div>
        </div>
      `
      )
      .join("");

    grid.querySelectorAll("[data-set-cover]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          const updated = await apiFetch(
            `/api/properties/${prop.id}/photos/${btn.dataset.setCover}/cover`,
            { method: "PATCH" }
          );
          state.editingProperty = updated;
          renderExistingPhotos(updated);
          showToast("Foto de capa atualizada!");
        } catch (err) {
          showToast(err.message, true);
        }
      });
    });

    grid.querySelectorAll("[data-remove-existing]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          const updated = await apiFetch(
            `/api/properties/${prop.id}/photos/${btn.dataset.removeExisting}`,
            { method: "DELETE" }
          );
          state.editingProperty = updated;
          renderExistingPhotos(updated);
          showToast("Foto removida.");
        } catch (err) {
          showToast(err.message, true);
        }
      });
    });
  }

  function addSelectedFiles(fileList) {
    const incoming = Array.from(fileList || []).filter((f) => f.type.startsWith("image/"));
    if (!incoming.length) return;
    state.selectedFiles = [...state.selectedFiles, ...incoming].slice(0, state.meta.max_photos_per_property);
    if (state.selectedCoverIndex >= state.selectedFiles.length) {
      state.selectedCoverIndex = 0;
    }
    renderNewPhotosPreview();
  }

  function renderNewPhotosPreview() {
    const grid = $("newPhotosPreview");
    if (!state.selectedFiles.length) {
      grid.innerHTML = "";
      return;
    }
    const isCreate = !state.editingProperty;
    grid.innerHTML = state.selectedFiles
      .map((file, idx) => {
        const url = URL.createObjectURL(file);
        const isCover = isCreate && idx === state.selectedCoverIndex;
        return `
          <div class="preview-item ${isCover ? "is-cover" : ""}">
            <img src="${url}" alt="${escapeHtml(file.name)}" />
            <div class="preview-actions">
              ${
                isCreate
                  ? `<button type="button" class="preview-btn ${isCover ? "cover-active" : ""}" data-new-cover="${idx}">
                       ${isCover ? "★ Capa" : "Capa"}
                     </button>`
                  : `<span class="preview-btn">Nova</span>`
              }
              <button type="button" class="preview-btn remove-btn" data-remove-new="${idx}">Remover</button>
            </div>
          </div>
        `;
      })
      .join("");

    grid.querySelectorAll("[data-new-cover]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.selectedCoverIndex = Number(btn.dataset.newCover);
        renderNewPhotosPreview();
      });
    });

    grid.querySelectorAll("[data-remove-new]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const idx = Number(btn.dataset.removeNew);
        state.selectedFiles.splice(idx, 1);
        if (state.selectedCoverIndex >= state.selectedFiles.length) {
          state.selectedCoverIndex = 0;
        }
        renderNewPhotosPreview();
      });
    });
  }

  async function handleSaveProperty(e) {
    e.preventDefault();
    const saveBtn = $("savePropertyBtn");
    saveBtn.disabled = true;

    const amenities = Array.from(
      $("amenitiesCheckboxes").querySelectorAll('input[name="amenities"]:checked')
    ).map((cb) => cb.value);

    const isEdit = Boolean(state.editingProperty);

    try {
      if (!isEdit) {
        const formData = new FormData();
        formData.append("title", $("propTitle").value.trim());
        formData.append("transaction_type", $("propTransaction").value);
        formData.append("property_type", $("propType").value);
        formData.append("region", $("propRegion").value);
        formData.append("neighborhood", $("propNeighborhood").value);
        formData.append("address_hint", $("propAddressHint").value.trim());
        formData.append("price", $("propPrice").value);
        formData.append("iptu", $("propIptu").value || "0");
        formData.append("condo_fee", $("propCondo").value || "0");
        formData.append("area_sqm", $("propArea").value || "0");
        formData.append("bedrooms", $("propBedrooms").value || "0");
        formData.append("suites", $("propSuites").value || "0");
        formData.append("bathrooms", $("propBathrooms").value || "0");
        formData.append("parking_spaces", $("propParking").value || "0");
        formData.append("amenities", JSON.stringify(amenities));
        formData.append("description", $("propDescription").value.trim());
        formData.append("contact_whatsapp", $("propWhatsapp").value.trim());
        formData.append("cover_index", String(state.selectedCoverIndex));

        state.selectedFiles.forEach((file) => formData.append("photos", file));

        await apiFetch("/api/properties", {
          method: "POST",
          body: formData,
        });
        showToast("Imóvel cadastrado e publicado com sucesso!");
      } else {
        const propId = state.editingProperty.id;
        await apiFetch(`/api/properties/${propId}`, {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            title: $("propTitle").value.trim(),
            transaction_type: $("propTransaction").value,
            property_type: $("propType").value,
            region: $("propRegion").value,
            neighborhood: $("propNeighborhood").value,
            address_hint: $("propAddressHint").value.trim(),
            price: Number($("propPrice").value),
            iptu: Number($("propIptu").value || 0),
            condo_fee: Number($("propCondo").value || 0),
            area_sqm: Number($("propArea").value || 0),
            bedrooms: Number($("propBedrooms").value || 0),
            suites: Number($("propSuites").value || 0),
            bathrooms: Number($("propBathrooms").value || 0),
            parking_spaces: Number($("propParking").value || 0),
            amenities,
            description: $("propDescription").value.trim(),
            contact_whatsapp: $("propWhatsapp").value.trim(),
          }),
        });

        if (state.selectedFiles.length > 0) {
          const photoForm = new FormData();
          state.selectedFiles.forEach((file) => photoForm.append("photos", file));
          await apiFetch(`/api/properties/${propId}/photos`, {
            method: "POST",
            body: photoForm,
          });
        }
        showToast("Imóvel atualizado com sucesso!");
      }

      closeModal("propertyFormModal");
      if (state.view === "dashboard") {
        await loadMyProperties();
      } else {
        await loadProperties();
      }
    } catch (err) {
      showToast(err.message, true);
    } finally {
      saveBtn.disabled = false;
    }
  }

  // Reset filters
  function resetFilters() {
    state.selectedPortal = "";
    $("filterForm").reset();
    updateNeighborhoodSelect("", $("filterNeighborhood"), true);
    document.querySelectorAll(".chip-tab").forEach((t) => {
      t.classList.toggle("active", t.dataset.transaction === "");
    });
    document.querySelectorAll(".nav-link").forEach((l) => l.classList.remove("active"));
    $("navExploreBtn").classList.add("active");
    document.querySelectorAll(".portal-pill").forEach((p) => p.classList.remove("active"));
    loadProperties();
  }

  // Event bindings
  function bindEvents() {
    // Modal close buttons & backdrop click
    document.querySelectorAll("[data-close-modal]").forEach((btn) => {
      btn.addEventListener("click", () => closeModal(btn.dataset.closeModal));
    });
    document.querySelectorAll(".modal-backdrop").forEach((backdrop) => {
      backdrop.addEventListener("click", (e) => {
        if (e.target === backdrop) closeModal(backdrop.id);
      });
    });

    // Navbar quick navigation
    $("brandHomeBtn").addEventListener("click", (e) => {
      e.preventDefault();
      setView("catalog");
      resetFilters();
    });
    $("navExploreBtn").addEventListener("click", () => {
      setView("catalog");
      resetFilters();
    });
    document.querySelectorAll("[data-quick-region]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const region = btn.dataset.quickRegion;
        setView("catalog");
        $("filterRegion").value = region;
        updateNeighborhoodSelect(region, $("filterNeighborhood"), true);
        document.querySelectorAll(".nav-link").forEach((l) => l.classList.remove("active"));
        btn.classList.add("active");
        loadProperties();
      });
    });

    // Hero quick transaction tabs
    document.querySelectorAll(".chip-tab").forEach((tab) => {
      tab.addEventListener("click", () => {
        document.querySelectorAll(".chip-tab").forEach((t) => t.classList.remove("active"));
        tab.classList.add("active");
        $("filterTransaction").value = tab.dataset.transaction;
        loadProperties();
      });
    });

    // Filters
    $("filterRegion").addEventListener("change", () => {
      updateNeighborhoodSelect($("filterRegion").value, $("filterNeighborhood"), true);
      loadProperties();
    });
    $("filterTransaction").addEventListener("change", () => {
      const val = $("filterTransaction").value;
      document.querySelectorAll(".chip-tab").forEach((t) => {
        t.classList.toggle("active", t.dataset.transaction === val);
      });
      loadProperties();
    });
    ["filterNeighborhood", "filterType", "filterBedrooms", "filterParking", "filterSource", "filterSort"].forEach((id) => {
      $(id).addEventListener("change", loadProperties);
    });
    $("runScraperBtn").addEventListener("click", handleManualScrape);
    $("filterForm").addEventListener("submit", (e) => {
      e.preventDefault();
      loadProperties();
    });
    $("clearFiltersBtn").addEventListener("click", resetFilters);
    $("emptyResetBtn").addEventListener("click", resetFilters);
    $("loadMoreBtn").addEventListener("click", () => {
      state.visibleCount += state.pageSize;
      renderCatalog();
    });

    // Dashboard buttons
    $("backToCatalogBtn").addEventListener("click", () => setView("catalog"));
    $("newPropertyBtn").addEventListener("click", () => openPropertyForm(null));

    // Auth tabs & forms
    document.querySelectorAll(".auth-tab").forEach((tab) => {
      tab.addEventListener("click", () => {
        document.querySelectorAll(".auth-tab").forEach((t) => t.classList.remove("active"));
        tab.classList.add("active");
        const isLogin = tab.dataset.authTab === "login";
        $("loginForm").classList.toggle("hidden", !isLogin);
        $("registerForm").classList.toggle("hidden", isLogin);
      });
    });
    $("loginForm").addEventListener("submit", handleLogin);
    $("registerForm").addEventListener("submit", handleRegister);
    $("fillDemoBtn").addEventListener("click", () => {
      $("loginEmail").value = document.body.dataset.demoEmail || "";
      $("loginPassword").value = document.body.dataset.demoPassword || "";
    });

    // Property Form
    $("propRegion").addEventListener("change", () => {
      updateNeighborhoodSelect($("propRegion").value, $("propNeighborhood"), false);
    });
    $("propertyForm").addEventListener("submit", handleSaveProperty);

    const dropzone = $("uploadDropzone");
    const fileInput = $("propPhotosInput");
    fileInput.addEventListener("change", () => addSelectedFiles(fileInput.files));
    dropzone.addEventListener("dragover", (e) => {
      e.preventDefault();
      dropzone.classList.add("dragover");
    });
    dropzone.addEventListener("dragleave", () => dropzone.classList.remove("dragover"));
    dropzone.addEventListener("drop", (e) => {
      e.preventDefault();
      dropzone.classList.remove("dragover");
      addSelectedFiles(e.dataTransfer.files);
    });
  }

  function formatDateTimeBR(isoStr) {
    if (!isoStr) return "—";
    try {
      return new Intl.DateTimeFormat("pt-BR", {
        day: "2-digit",
        month: "2-digit",
        hour: "2-digit",
        minute: "2-digit",
      }).format(new Date(isoStr));
    } catch {
      return isoStr;
    }
  }

  async function loadScraperStatus() {
    try {
      const data = await apiFetch("/api/scraper/status");
      const metaEl = $("scraperMetaText");
      const pillsEl = $("scraperPortalsPills");
      const latest = data.latest_run;

      const nextText = data.next_run_at ? `Próxima coleta: ${formatDateTimeBR(data.next_run_at)}` : "Agendador ativo (2h/2h)";
      if (!latest) {
        metaEl.textContent = `Aguardando primeira coleta • ${nextText}`;
        pillsEl.innerHTML = `<span class="portal-pill">Clique em "Atualizar ofertas agora" para buscar nos portais</span>`;
        return;
      }

      metaEl.textContent = `Última coleta: ${formatDateTimeBR(latest.finished_at)} (${latest.total_saved} oferta(s)) • ${nextText}`;
      pillsEl.innerHTML = (latest.portal_summary || [])
        .map((p) => {
          const label =
            p.status === "ok"
              ? `${p.portal}: ${p.found}`
              : p.status === "blocked"
              ? `${p.portal}: anti-bot`
              : p.status === "empty"
              ? `${p.portal}: 0`
              : `${p.portal}: indisponível`;
          const activeClass = state.selectedPortal === p.portal ? " active" : "";
          return `<button type="button" class="portal-pill ${escapeHtml(p.status)}${activeClass}" data-filter-portal="${escapeHtml(p.portal)}" title="Clique para filtrar por ${escapeHtml(p.portal)} — ${escapeHtml(p.note || "")}">${escapeHtml(label)}</button>`;
        })
        .join("");

      pillsEl.querySelectorAll("[data-filter-portal]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const portal = btn.dataset.filterPortal;
          state.selectedPortal = state.selectedPortal === portal ? "" : portal;
          pillsEl.querySelectorAll(".portal-pill").forEach((el) => {
            el.classList.toggle("active", el.dataset.filterPortal === state.selectedPortal);
          });
          loadProperties();
        });
      });
    } catch {
      // ignora silenciosamente se indisponível
    }
  }

  async function handleManualScrape() {
    const btn = $("runScraperBtn");
    btn.disabled = true;
    btn.textContent = "Coletando portais...";
    try {
      const data = await apiFetch("/api/scraper/run", { method: "POST" });
      const saved = data?.run?.total_saved ?? 0;
      showToast(
        saved > 0
          ? `Coleta concluída! ${saved} oferta(s) de portais atualizada(s).`
          : "Coleta concluída! Confira o status de cada portal na barra de monitoramento."
      );
      await Promise.all([loadScraperStatus(), loadProperties()]);
    } catch (err) {
      showToast(err.message, true);
    } finally {
      btn.disabled = false;
      btn.textContent = "↻ Atualizar ofertas agora";
    }
  }

  async function init() {
    try {
      state.meta = await apiFetch("/api/meta");
      populateMetaControls();
      bindEvents();
      await Promise.all([loadCurrentUser(), loadProperties(), loadScraperStatus()]);
    } catch (err) {
      showToast(`Falha ao inicializar: ${err.message}`, true);
    }
  }

  document.addEventListener("DOMContentLoaded", init);
})();
