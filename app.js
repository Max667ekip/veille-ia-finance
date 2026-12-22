(() => {
  "use strict";

  const state = {
    view: "articles",
    articles: [],
    media: [],
    category: "Tout",
    lang: "Toutes",
    query: "",
  };

  const els = {
    lastUpdated: document.getElementById("last-updated"),
    countLabel: document.getElementById("count-label"),
    articleCount: document.getElementById("article-count"),
    articlesTabCount: document.getElementById("articles-tab-count"),
    mediaTabCount: document.getElementById("media-tab-count"),
    langFilter: document.getElementById("lang-filter"),
    statusBanner: document.getElementById("status-banner"),
    articlesGrid: document.getElementById("articles-grid"),
    emptyState: document.getElementById("empty-state"),
    searchInput: document.getElementById("search-input"),
    searchClear: document.getElementById("search-clear"),
    resetFilters: document.getElementById("reset-filters"),
    viewButtons: Array.from(document.querySelectorAll(".view-btn")),
    categoryButtons: Array.from(document.querySelectorAll(".tab-btn")),
    langButtons: Array.from(document.querySelectorAll(".lang-btn")),
  };

  const parisFullFormatter = new Intl.DateTimeFormat("fr-FR", {
    timeZone: "Europe/Paris",
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });

  const parisShortFormatter = new Intl.DateTimeFormat("fr-FR", {
    timeZone: "Europe/Paris",
    day: "2-digit",
    month: "short",
  });

  function normalizeForSearch(value) {
    return String(value || "")
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLowerCase();
  }

  function isSafeHttpUrl(url) {
    try {
      const parsed = new URL(url);
      return parsed.protocol === "http:" || parsed.protocol === "https:";
    } catch {
      return false;
    }
  }

  function formatRelativeDate(isoString) {
    const date = new Date(isoString);
    if (Number.isNaN(date.getTime())) {
      return { label: "Date inconnue", title: "" };
    }

    const diffMs = Date.now() - date.getTime();
    const diffMin = Math.floor(diffMs / 60000);
    const title = parisFullFormatter.format(date);

    if (diffMin < 1) {
      return { label: "À l'instant", title };
    }
    if (diffMin < 60) {
      return { label: `Il y a ${diffMin} min`, title };
    }

    const diffHours = Math.floor(diffMin / 60);
    if (diffHours < 24) {
      return { label: `Il y a ${diffHours}h`, title };
    }

    const diffDays = Math.floor(diffHours / 24);
    if (diffDays <= 7) {
      return { label: `Il y a ${diffDays}j`, title };
    }

    return { label: parisShortFormatter.format(date), title };
  }

  function getCategoryClass(category) {
    if (category === "IA") return "badge-ia";
    if (category === "Bourse & ETF") return "badge-bourse";
    return "badge-macro";
  }

  function createArticleCard(article) {
    const safeUrl = isSafeHttpUrl(article.link) ? article.link : "#";
    const card = document.createElement("a");
    card.className = "article-card";
    card.href = safeUrl;
    card.target = "_blank";
    card.rel = "noopener noreferrer";

    const badgesRow = document.createElement("div");
    badgesRow.className = "card-badges";

    const badgeGroup = document.createElement("div");
    badgeGroup.className = "badge-group";

    const catBadge = document.createElement("span");
    catBadge.className = `badge ${getCategoryClass(article.category)}`;
    catBadge.textContent = article.category;

    const langBadge = document.createElement("span");
    langBadge.className = "badge badge-lang";
    langBadge.textContent = article.lang;

    badgeGroup.append(catBadge, langBadge);

    const timeEl = document.createElement("time");
    timeEl.className = "card-time";
    timeEl.dateTime = article.published_at || "";
    const rel = formatRelativeDate(article.published_at);
    timeEl.textContent = rel.label;
    if (rel.title) {
      timeEl.title = rel.title;
    }

    badgesRow.append(badgeGroup, timeEl);

    const titleEl = document.createElement("h2");
    titleEl.className = "card-title";
    titleEl.textContent = article.title;

    card.append(badgesRow, titleEl);

    if (article.summary) {
      const summaryEl = document.createElement("p");
      summaryEl.className = "card-summary";
      summaryEl.textContent = article.summary;
      card.append(summaryEl);
    }

    const footer = document.createElement("div");
    footer.className = "card-footer";

    const sourceEl = document.createElement("span");
    sourceEl.className = "card-source";
    sourceEl.textContent = article.source;

    const hintEl = document.createElement("span");
    hintEl.className = "card-link-hint";
    hintEl.textContent = "Lire →";

    footer.append(sourceEl, hintEl);
    card.append(footer);

    return card;
  }

  function createMediaCard(item) {
    const safeUrl = isSafeHttpUrl(item.link) ? item.link : "#";
    const card = document.createElement("a");
    card.className = "article-card media-card";
    card.href = safeUrl;
    card.target = "_blank";
    card.rel = "noopener noreferrer";

    const thumbWrap = document.createElement("div");
    thumbWrap.className = "media-thumb-wrap";

    if (isSafeHttpUrl(item.thumbnail)) {
      const img = document.createElement("img");
      img.className = "media-thumb";
      img.src = item.thumbnail;
      img.alt = item.title || "Miniature vidéo";
      img.loading = "lazy";
      img.decoding = "async";
      thumbWrap.append(img);
    }

    const playBadge = document.createElement("span");
    playBadge.className = "play-badge";
    playBadge.setAttribute("aria-hidden", "true");
    playBadge.textContent = "▶";
    thumbWrap.append(playBadge);

    const body = document.createElement("div");
    body.className = "media-body";

    const badgesRow = document.createElement("div");
    badgesRow.className = "card-badges";

    const catBadge = document.createElement("span");
    catBadge.className = `badge ${getCategoryClass(item.category)}`;
    catBadge.textContent = item.category;

    const timeEl = document.createElement("time");
    timeEl.className = "card-time";
    timeEl.dateTime = item.published_at || "";
    const rel = formatRelativeDate(item.published_at);
    timeEl.textContent = rel.label;
    if (rel.title) {
      timeEl.title = rel.title;
    }

    badgesRow.append(catBadge, timeEl);

    const titleEl = document.createElement("h2");
    titleEl.className = "card-title";
    titleEl.textContent = item.title;

    const footer = document.createElement("div");
    footer.className = "card-footer";

    const channelEl = document.createElement("span");
    channelEl.className = "card-source";
    channelEl.textContent = item.channel;

    const hintEl = document.createElement("span");
    hintEl.className = "card-link-hint";
    hintEl.textContent = "Regarder →";

    footer.append(channelEl, hintEl);
    body.append(badgesRow, titleEl, footer);
    card.append(thumbWrap, body);

    return card;
  }

  function getFilteredItems() {
    const query = normalizeForSearch(state.query.trim());

    if (state.view === "media") {
      return state.media.filter((item) => {
        if (state.category !== "Tout" && item.category !== state.category) {
          return false;
        }
        if (query) {
          const haystack = normalizeForSearch(
            `${item.title} ${item.channel} ${item.category}`
          );
          if (!haystack.includes(query)) {
            return false;
          }
        }
        return true;
      });
    }

    return state.articles.filter((article) => {
      if (state.category !== "Tout" && article.category !== state.category) {
        return false;
      }
      if (state.lang !== "Toutes" && article.lang !== state.lang) {
        return false;
      }
      if (query) {
        const haystack = normalizeForSearch(
          `${article.title} ${article.summary} ${article.source}`
        );
        if (!haystack.includes(query)) {
          return false;
        }
      }
      return true;
    });
  }

  function render() {
    const filtered = getFilteredItems();
    els.articleCount.textContent = String(filtered.length);
    els.articlesGrid.replaceChildren();

    if (filtered.length === 0) {
      els.articlesGrid.hidden = true;
      els.emptyState.hidden = false;
      return;
    }

    const fragment = document.createDocumentFragment();
    const builder = state.view === "media" ? createMediaCard : createArticleCard;
    for (const item of filtered) {
      fragment.append(builder(item));
    }
    els.articlesGrid.append(fragment);
    els.emptyState.hidden = true;
    els.articlesGrid.hidden = false;
  }

  function setView(view) {
    state.view = view === "media" ? "media" : "articles";
    for (const btn of els.viewButtons) {
      const isActive = btn.dataset.view === state.view;
      btn.classList.toggle("active", isActive);
      btn.setAttribute("aria-selected", String(isActive));
    }
    els.langFilter.hidden = state.view === "media";
    els.countLabel.textContent =
      state.view === "media" ? "Vidéos & Podcasts" : "Articles affichés";
    render();
  }

  function setCategory(category) {
    state.category = category;
    for (const btn of els.categoryButtons) {
      const isActive = btn.dataset.category === category;
      btn.classList.toggle("active", isActive);
      btn.setAttribute("aria-selected", String(isActive));
    }
    render();
  }

  function setLang(lang) {
    state.lang = lang;
    for (const btn of els.langButtons) {
      const isActive = btn.dataset.lang === lang;
      btn.classList.toggle("active", isActive);
      btn.setAttribute("aria-pressed", String(isActive));
    }
    render();
  }

  function resetAllFilters() {
    state.query = "";
    els.searchInput.value = "";
    els.searchClear.hidden = true;
    setCategory("Tout");
    setLang("Toutes");
  }

  function bindEvents() {
    for (const btn of els.viewButtons) {
      btn.addEventListener("click", () => {
        setView(btn.dataset.view || "articles");
      });
    }

    for (const btn of els.categoryButtons) {
      btn.addEventListener("click", () => {
        setCategory(btn.dataset.category || "Tout");
      });
    }

    for (const btn of els.langButtons) {
      btn.addEventListener("click", () => {
        setLang(btn.dataset.lang || "Toutes");
      });
    }

    els.searchInput.addEventListener("input", () => {
      state.query = els.searchInput.value;
      els.searchClear.hidden = state.query.length === 0;
      render();
    });

    els.searchClear.addEventListener("click", () => {
      state.query = "";
      els.searchInput.value = "";
      els.searchClear.hidden = true;
      els.searchInput.focus();
      render();
    });

    els.resetFilters.addEventListener("click", resetAllFilters);
  }

  async function loadData() {
    try {
      const response = await fetch("data.json?t=" + Date.now(), {
        cache: "no-store",
      });
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
      }
      const data = await response.json();

      if (data.last_updated) {
        const updatedDate = new Date(data.last_updated);
        if (!Number.isNaN(updatedDate.getTime())) {
          els.lastUpdated.textContent = parisFullFormatter.format(updatedDate);
        } else {
          els.lastUpdated.textContent = "Inconnue";
        }
      } else {
        els.lastUpdated.textContent = "Inconnue";
      }

      state.articles = Array.isArray(data.articles) ? data.articles : [];
      state.media = Array.isArray(data.media) ? data.media : [];
      if (els.articlesTabCount) {
        els.articlesTabCount.textContent = String(state.articles.length);
      }
      if (els.mediaTabCount) {
        els.mediaTabCount.textContent = String(state.media.length);
      }
      els.statusBanner.hidden = true;
      render();
    } catch (error) {
      els.lastUpdated.textContent = "Indisponible";
      els.articleCount.textContent = "0";
      els.statusBanner.hidden = false;
      els.statusBanner.classList.add("error");
      els.statusBanner.textContent =
        "Impossible de charger data.json. Vérifiez que le fichier est bien présent et que la page est servie via HTTP.";
      console.error("Erreur lors du chargement de data.json :", error);
    }
  }

  bindEvents();
  loadData();
})();
