(() => {
  const PAGE_SIZE = 24;

  const state = {
    source: "all",
    category: "all",
    search: "",
    sort: "relevance",
    offset: 0,
    items: [],
    total: 0,
    hasMore: false,
    loading: false,
  };

  const els = {
    heroSection: document.getElementById("hero-section"),
    newsGrid: document.getElementById("news-grid"),
    emptyState: document.getElementById("empty-state"),
    resultsCount: document.getElementById("results-count"),
    feedHeading: document.getElementById("feed-heading"),
    loadMoreBtn: document.getElementById("load-more-btn"),
    searchInput: document.getElementById("search-input"),
    refreshBtn: document.getElementById("refresh-btn"),
    themeToggle: document.getElementById("theme-toggle"),
    categoryPills: document.getElementById("category-pills"),
    sourcePills: document.getElementById("source-pills"),
    sortBtns: document.querySelectorAll(".seg-btn"),
    lastUpdatedText: document.getElementById("last-updated-text"),
    nextRunText: document.getElementById("next-run-text"),
    statusToggle: document.getElementById("status-toggle"),
    closeStatusBtn: document.getElementById("close-status-btn"),
    scraperPanel: document.getElementById("scraper-panel"),
    sourcesHealth: document.getElementById("sources-health"),
    runsHistory: document.getElementById("runs-history"),
    resetFiltersBtn: document.getElementById("reset-filters-btn"),
    toast: document.getElementById("toast"),
  };

  function escapeHtml(text) {
    const div = document.createElement("div");
    div.textContent = text || "";
    return div.innerHTML;
  }

  function formatRelativeTime(isoString) {
    if (!isoString) return "recente";
    const date = new Date(isoString);
    if (Number.isNaN(date.getTime())) return "recente";

    const diffSec = Math.floor((Date.now() - date.getTime()) / 1000);
    if (diffSec < 60) return "agora há pouco";
    const diffMin = Math.floor(diffSec / 60);
    if (diffMin < 60) return `há ${diffMin} min`;
    const diffHours = Math.floor(diffMin / 60);
    if (diffHours < 24) return `há ${diffHours}h`;
    const diffDays = Math.floor(diffHours / 24);
    if (diffDays === 1) return "ontem";
    if (diffDays < 7) return `há ${diffDays} dias`;

    return date.toLocaleDateString("pt-BR", {
      day: "2-digit",
      month: "short",
    });
  }

  function formatDateTime(isoString) {
    if (!isoString) return "—";
    const date = new Date(isoString);
    if (Number.isNaN(date.getTime())) return "—";
    return date.toLocaleString("pt-BR", {
      day: "2-digit",
      month: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
    });
  }

  function showToast(message, durationMs = 4000) {
    els.toast.textContent = message;
    els.toast.classList.remove("hidden");
    clearTimeout(showToast._timer);
    showToast._timer = setTimeout(() => {
      els.toast.classList.add("hidden");
    }, durationMs);
  }

  function buildMediaMarkup(item, isHero = false) {
    if (item.image_url) {
      return `<img src="${escapeHtml(item.image_url)}" alt="${escapeHtml(item.title)}" loading="${isHero ? "eager" : "lazy"}" onerror="this.parentElement.innerHTML='<div class=\\'media-fallback\\'><span class=\\'media-fallback-label\\'>${escapeHtml(item.source_name)}</span></div>'" />`;
    }
    return `<div class="media-fallback"><span class="media-fallback-label">${escapeHtml(item.source_name)}</span></div>`;
  }

  function renderHero(item) {
    if (!item) {
      els.heroSection.classList.add("hidden");
      els.heroSection.innerHTML = "";
      return;
    }

    const relTime = formatRelativeTime(item.published_at || item.scraped_at);
    els.heroSection.classList.remove("hidden");
    els.heroSection.innerHTML = `
      <a class="hero-card" href="${escapeHtml(item.url)}" target="_blank" rel="noopener noreferrer">
        <div class="hero-media">
          ${buildMediaMarkup(item, true)}
        </div>
        <div class="hero-content">
          <div>
            <div class="hero-eyebrow">
              <span class="badge-featured">Destaque do mercado</span>
              <span class="badge-category">${escapeHtml(item.category)}</span>
            </div>
            <h1 class="hero-title" style="margin-top: 14px;">${escapeHtml(item.title)}</h1>
            <p class="hero-summary" style="margin-top: 12px;">${escapeHtml(item.summary)}</p>
          </div>
          <div class="card-footer-meta">
            <span class="source-meta">
              <span class="source-dot" style="background-color: ${escapeHtml(item.source_accent || "#334155")};"></span>
              ${escapeHtml(item.source_name)} · ${escapeHtml(relTime)}
            </span>
            <span class="read-cue">Ler matéria →</span>
          </div>
        </div>
      </a>
    `;
  }

  function buildCardHtml(item) {
    const relTime = formatRelativeTime(item.published_at || item.scraped_at);
    return `
      <a class="card" href="${escapeHtml(item.url)}" target="_blank" rel="noopener noreferrer">
        <div class="card-media">
          ${buildMediaMarkup(item, false)}
        </div>
        <div class="card-body">
          <div class="card-top-meta">
            <span class="badge-category">${escapeHtml(item.category)}</span>
            <span class="relevance-tag" title="Índice de relevância no mercado de IA">Score ${Math.round(item.relevance_score)}</span>
          </div>
          <h3 class="card-title">${escapeHtml(item.title)}</h3>
          <p class="card-summary">${escapeHtml(item.summary)}</p>
          <div class="card-footer-meta">
            <span class="source-meta">
              <span class="source-dot" style="background-color: ${escapeHtml(item.source_accent || "#334155")};"></span>
              ${escapeHtml(item.source_name)}
            </span>
            <span>${escapeHtml(relTime)}</span>
          </div>
        </div>
      </a>
    `;
  }

  function renderFeed() {
    const isDefaultView =
      state.source === "all" &&
      state.category === "all" &&
      !state.search.trim() &&
      state.sort === "relevance";

    if (state.items.length === 0) {
      renderHero(null);
      els.newsGrid.innerHTML = "";
      els.emptyState.classList.remove("hidden");
      els.loadMoreBtn.classList.add("hidden");
      els.resultsCount.textContent = "0 notícias";
      return;
    }

    els.emptyState.classList.add("hidden");

    let feedItems = state.items;
    if (isDefaultView && state.items.length > 0) {
      renderHero(state.items[0]);
      feedItems = state.items.slice(1);
      els.feedHeading.textContent = "Mais notícias relevantes";
    } else {
      renderHero(null);
      els.feedHeading.textContent = state.search.trim()
        ? `Resultados para "${state.search.trim()}"`
        : state.category !== "all"
          ? state.category
          : "Feed de notícias";
    }

    els.newsGrid.innerHTML = feedItems.map(buildCardHtml).join("");
    els.resultsCount.textContent = `${state.total} ${state.total === 1 ? "notícia" : "notícias"}`;
    els.loadMoreBtn.classList.toggle("hidden", !state.hasMore);
  }

  async function fetchNews(append = false) {
    if (state.loading) return;
    state.loading = true;

    const offset = append ? state.offset : 0;
    const params = new URLSearchParams({
      source: state.source,
      category: state.category,
      search: state.search,
      sort: state.sort,
      limit: String(PAGE_SIZE),
      offset: String(offset),
    });

    try {
      const res = await fetch(`/api/news?${params.toString()}`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();

      state.items = append ? state.items.concat(data.items) : data.items;
      state.total = data.total;
      state.hasMore = data.has_more;
      state.offset = state.items.length;
      renderFeed();
    } catch (err) {
      showToast("Não foi possível carregar as notícias agora. Tente novamente.");
      console.error(err);
    } finally {
      state.loading = false;
    }
  }

  async function fetchStats() {
    try {
      const res = await fetch("/api/stats");
      if (!res.ok) return;
      const stats = await res.json();

      const countAllEl = document.getElementById("count-all");
      if (countAllEl) countAllEl.textContent = stats.total_articles;

      const countMap = {};
      for (const row of stats.by_source || []) {
        countMap[row.source_slug] = row.count;
      }
      for (const src of stats.configured_sources || []) {
        const el = document.getElementById(`count-${src.slug}`);
        if (el) el.textContent = countMap[src.slug] || 0;
      }

      if (stats.last_run) {
        const rel = formatRelativeTime(stats.last_run.finished_at || stats.last_run.started_at);
        els.lastUpdatedText.textContent = `Última coleta ${rel} (${stats.total_articles} notícias no radar)`;
      } else {
        els.lastUpdatedText.textContent = "Aguardando primeira coleta";
      }

      if (stats.next_run) {
        els.nextRunText.textContent = `Próxima coleta: ${formatDateTime(stats.next_run)}`;
      }

      renderScraperPanel(stats);
    } catch (err) {
      console.error(err);
    }
  }

  function renderScraperPanel(stats) {
    const lastDetails = (stats.last_run && stats.last_run.details) || {};
    const countMap = {};
    for (const row of stats.by_source || []) {
      countMap[row.source_slug] = row.count;
    }

    els.sourcesHealth.innerHTML = (stats.configured_sources || [])
      .map((src) => {
        const d = lastDetails[src.slug];
        const statusOk = !d || d.status === "ok" || (countMap[src.slug] || 0) > 0;
        const methods = d && d.methods && d.methods.length ? d.methods.join(" · ") : "aguardando";
        return `
          <div class="health-item">
            <div class="health-top">
              <span class="source-meta">
                <span class="source-dot" style="background-color: ${escapeHtml(src.accent)};"></span>
                ${escapeHtml(src.name)}
              </span>
              <span class="${statusOk ? "status-ok" : "status-warn"}">${statusOk ? "Ativo" : "Parcial"}</span>
            </div>
            <span class="meta-text">${countMap[src.slug] || 0} notícias no feed · ${escapeHtml(methods)}</span>
          </div>
        `;
      })
      .join("");

    const runs = stats.recent_runs || [];
    if (runs.length === 0) {
      els.runsHistory.innerHTML = `<span class="meta-text">Nenhuma execução registrada ainda.</span>`;
      return;
    }

    els.runsHistory.innerHTML = runs
      .map(
        (run) => `
        <div class="run-row">
          <span><strong>${formatDateTime(run.finished_at || run.started_at)}</strong> · origem: ${escapeHtml(run.trigger)}</span>
          <span>${run.total_fetched} coletadas (${run.total_inserted} novas, ${run.total_updated} atualizadas)</span>
        </div>
      `
      )
      .join("");
  }

  async function triggerManualScrape() {
    const icon = els.refreshBtn.querySelector(".icon-refresh");
    const label = els.refreshBtn.querySelector(".btn-label");
    els.refreshBtn.disabled = true;
    icon.classList.add("spinning");
    label.textContent = "Coletando…";

    try {
      const res = await fetch("/api/scrape", { method: "POST" });
      const data = await res.json();
      if (res.status === 409) {
        showToast("Uma coleta já está em andamento. Aguarde alguns segundos.");
      } else if (res.ok) {
        showToast(
          `Coleta concluída: ${data.total_fetched} notícias analisadas (${data.total_inserted} novas).`
        );
        await Promise.all([fetchNews(false), fetchStats()]);
      } else {
        showToast("Erro ao executar a coleta. Verifique os logs.");
      }
    } catch (err) {
      showToast("Falha de conexão ao tentar atualizar o feed.");
      console.error(err);
    } finally {
      els.refreshBtn.disabled = false;
      icon.classList.remove("spinning");
      label.textContent = "Atualizar";
    }
  }

  function initTheme() {
    const saved = localStorage.getItem("radar-ia-theme");
    if (saved === "dark") {
      document.documentElement.setAttribute("data-theme", "dark");
    }
    els.themeToggle.addEventListener("click", () => {
      const isDark = document.documentElement.getAttribute("data-theme") === "dark";
      const next = isDark ? "light" : "dark";
      if (next === "dark") {
        document.documentElement.setAttribute("data-theme", "dark");
      } else {
        document.documentElement.removeAttribute("data-theme");
      }
      localStorage.setItem("radar-ia-theme", next);
    });
  }

  function bindEvents() {
    els.categoryPills.addEventListener("click", (e) => {
      const btn = e.target.closest("button[data-category]");
      if (!btn) return;
      els.categoryPills.querySelectorAll(".pill").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      state.category = btn.dataset.category;
      fetchNews(false);
    });

    els.sourcePills.addEventListener("click", (e) => {
      const btn = e.target.closest("button[data-source]");
      if (!btn) return;
      els.sourcePills.querySelectorAll(".source-chip").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      state.source = btn.dataset.source;
      fetchNews(false);
    });

    els.sortBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        els.sortBtns.forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        state.sort = btn.dataset.sort;
        fetchNews(false);
      });
    });

    let searchTimer = null;
    els.searchInput.addEventListener("input", () => {
      clearTimeout(searchTimer);
      searchTimer = setTimeout(() => {
        state.search = els.searchInput.value;
        fetchNews(false);
      }, 240);
    });

    els.loadMoreBtn.addEventListener("click", () => fetchNews(true));
    els.refreshBtn.addEventListener("click", triggerManualScrape);

    els.statusToggle.addEventListener("click", () => {
      els.scraperPanel.classList.toggle("hidden");
      if (!els.scraperPanel.classList.contains("hidden")) {
        els.scraperPanel.scrollIntoView({ behavior: "smooth", block: "nearest" });
      }
    });

    els.closeStatusBtn.addEventListener("click", () => {
      els.scraperPanel.classList.add("hidden");
    });

    els.resetFiltersBtn.addEventListener("click", () => {
      state.source = "all";
      state.category = "all";
      state.search = "";
      state.sort = "relevance";
      els.searchInput.value = "";
      els.categoryPills.querySelectorAll(".pill").forEach((b) => b.classList.toggle("active", b.dataset.category === "all"));
      els.sourcePills.querySelectorAll(".source-chip").forEach((b) => b.classList.toggle("active", b.dataset.source === "all"));
      els.sortBtns.forEach((b) => b.classList.toggle("active", b.dataset.sort === "relevance"));
      fetchNews(false);
    });
  }

  initTheme();
  bindEvents();
  Promise.all([fetchNews(false), fetchStats()]);
})();
