(() => {
  "use strict";

  const state = {
    pages: [],
    pageId: "Homem/Principal",
    year: "todos",
    query: "",
    page: 1,
    pageCount: 1,
    total: 0,
    catalogCount: 0,
    hasCatalog: false,
    loading: false,
  };

  const $ = (selector) => document.querySelector(selector);
  const navigation = $("#page-navigation");
  const list = $("#anime-list");
  const searchInput = $("#search-input");
  const yearFilter = $("#year-filter");
  const resultsCount = $("#results-count");
  const pagination = $("#pagination");

  function element(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  async function requestJson(url, options = {}) {
    const response = await fetch(url, {
      headers: { "Content-Type": "application/json" },
      ...options,
    });
    const payload = await response.json().catch(() => ({}));
    if (!response.ok) {
      throw new Error(payload.error || "Não foi possível concluir a operação.");
    }
    return payload;
  }

  function showToast(message, type = "success") {
    const toast = $("#toast");
    toast.textContent = message;
    toast.className = "toast visible " + type;
    window.clearTimeout(showToast.timer);
    showToast.timer = window.setTimeout(() => {
      toast.className = "toast";
    }, 3000);
  }

  function icon(name) {
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("aria-hidden", "true");
    svg.setAttribute("focusable", "false");
    const shapes = {
      trash: [
        ["path", { d: "M3 6h18" }],
        ["path", { d: "M8 6V4h8v2" }],
        ["path", { d: "m19 6-1 14H6L5 6" }],
        ["path", { d: "M10 11v5M14 11v5" }],
      ],
      arrow: [
        ["path", { d: "m9 18 6-6-6-6" }],
      ],
    };
    for (const [tag, attrs] of (shapes[name] || shapes.arrow)) {
      const child = document.createElementNS("http://www.w3.org/2000/svg", tag);
      for (const [key, value] of Object.entries(attrs)) child.setAttribute(key, value);
      svg.appendChild(child);
    }
    return svg;
  }

  function renderNavigation() {
    navigation.replaceChildren();
    const groups = ["Homem", "Mulher", "Revisão", "Outros", "Decisão"];
    for (const groupName of groups) {
      const pages = state.pages.filter((page) => page.group === groupName);
      if (!pages.length) continue;
      const group = element("div", "nav-group");
      group.appendChild(element("div", "nav-group-title", groupName));
      for (const page of pages) {
        const button = element("button", "nav-item" + (page.parent_id ? " nav-subitem" : "") + (page.id === state.pageId ? " active" : ""));
        button.type = "button";
        button.setAttribute("aria-current", page.id === state.pageId ? "page" : "false");
        button.appendChild(element("span", "nav-item-name", page.name));
        button.appendChild(element("span", "nav-count", page.count));
        button.addEventListener("click", () => openPage(page.id));
        group.appendChild(button);
      }
      navigation.appendChild(group);
    }

    const mobileNavigation = $("#mobile-page-navigation");
    if (mobileNavigation) {
      mobileNavigation.replaceChildren();
      for (const page of state.pages) {
        const button = element(
          "button",
          "mobile-page-chip" + (page.id === state.pageId ? " active" : ""),
          page.label
        );
        button.type = "button";
        button.addEventListener("click", () => openPage(page.id));
        mobileNavigation.appendChild(button);
      }
    }
  }

  function currentDefinition() {
    return state.pages.find((page) => page.id === state.pageId);
  }

  function updateHeading(definition) {
    $("#breadcrumb").replaceChildren(
      document.createTextNode("Biblioteca "),
      element("span", "", "/"),
      document.createTextNode(" " + definition.label)
    );
    $("#catalog-count").textContent = state.catalogCount.toLocaleString("pt-BR");
  }

  function updateYearOptions(years) {
    const previous = state.year;
    yearFilter.replaceChildren();
    yearFilter.appendChild(new Option("Todos os anos", "todos"));
    for (const year of years) {
      yearFilter.appendChild(new Option(String(year), String(year)));
    }
    if ([...yearFilter.options].some((option) => option.value === previous)) {
      yearFilter.value = previous;
    } else {
      state.year = "todos";
      yearFilter.value = "todos";
    }
  }

  function addTagGroup(parent, label, values, className) {
    if (!Array.isArray(values) || values.length === 0) return;
    const group = element("div", "tag-group");
    group.appendChild(element("span", "tag-source", label));
    const tags = element("div", "tags");
    for (const value of values) {
      tags.appendChild(element("span", className || "tag", value));
    }
    group.appendChild(tags);
    parent.appendChild(group);
  }

  async function loadSynopsisPanel(anime, panel) {
    panel.dataset.loading = "true";
    panel.replaceChildren(element("p", "synopsis-loading", "Consultando sinopse…"));
    try {
      const data = await requestJson("/api/animes/" + encodeURIComponent(anime.mal_id) + "/sinopse");
      panel.replaceChildren();
      if (data.status === "pendente") {
        panel.appendChild(element("p", "synopsis-loading", "A busca automática no Eureka ainda está na fila ou em andamento."));
        const check = element("button", "synopsis-retry", "Verificar novamente");
        check.type = "button";
        check.addEventListener("click", () => loadSynopsisPanel(anime, panel));
        panel.appendChild(check);
        window.setTimeout(() => {
          if (panel.isConnected && !panel.hidden && panel.dataset.loaded !== "true") loadSynopsisPanel(anime, panel);
        }, 5000);
      } else if (data.status === "nao_encontrada") {
        panel.appendChild(element("p", "synopsis-error", "Não foi encontrada uma sinopse em português no Eureka Animes."));
        const addButton = element("button", "synopsis-retry", "Adicionar sinopse manualmente");
        addButton.type = "button";
        addButton.addEventListener("click", () => {
          const form = element("form", "manual-synopsis-form");
          const label = element("label", "manual-synopsis-label", "Sinopse traduzida");
          const textarea = element("textarea", "manual-synopsis-input");
          textarea.rows = 5;
          textarea.required = true;
          textarea.minLength = 30;
          textarea.placeholder = "Cole aqui a sinopse em português…";
          const save = element("button", "synopsis-retry", "Salvar sinopse");
          save.type = "submit";
          label.appendChild(textarea);
          form.append(label, save);
          form.addEventListener("submit", async (event) => {
            event.preventDefault();
            save.disabled = true;
            try {
              const saved = await requestJson("/api/animes/" + encodeURIComponent(anime.mal_id) + "/sinopse", { method: "POST", body: JSON.stringify({ texto: textarea.value }) });
              renderSynopsisText(saved, panel);
              panel.dataset.loaded = "true";
              showToast("Sinopse salva.");
            } catch (error) { showToast(error.message, "error"); save.disabled = false; }
          });
          addButton.remove();
          panel.appendChild(form);
        });
        panel.appendChild(addButton);
      } else {
        renderSynopsisText(data, panel);
        panel.dataset.loaded = "true";
      }
    } catch (error) {
      panel.replaceChildren(element("p", "synopsis-error", error.message));
      const retry = element("button", "synopsis-retry", "Verificar novamente");
      retry.type = "button";
      retry.addEventListener("click", () => loadSynopsisPanel(anime, panel));
      panel.appendChild(retry);
    } finally {
      panel.dataset.loading = "false";
    }
  }

  function renderSynopsisText(data, panel) {
    panel.replaceChildren();
    panel.appendChild(element("p", "synopsis-language", "Sinopse em português"));
    panel.appendChild(element("p", "synopsis-text", data.texto || ""));
    if (data.fonte_url) {
      const source = element("a", "synopsis-source", "Fonte: " + (data.fonte || "Eureka Animes"));
      source.href = data.fonte_url;
      source.target = "_blank";
      source.rel = "noopener noreferrer";
      panel.appendChild(source);
    } else {
      panel.appendChild(element("span", "synopsis-source", "Fonte: " + (data.fonte || "Cadastro manual")));
    }
  }

  function makeAnimeCard(anime) {
    const card = element("article", "anime-card");
    const top = element("div", "card-topline");
    const meta = element("div", "card-meta");
    if (anime.year_season) meta.appendChild(element("span", "meta-pill year-pill", anime.year_season));
    if (anime.type) meta.appendChild(element("span", "meta-pill", anime.type));
    if (anime.status) meta.appendChild(element("span", "meta-text", anime.status));
    top.appendChild(meta);

    const notFound = element(
      "button",
      "not-found-button" + (anime.in_not_found ? " selected" : ""),
      anime.in_not_found ? "Na lista ✓" : "Não encontrados"
    );
    notFound.type = "button";
    notFound.title = anime.in_not_found
      ? "Remover da lista de não encontrados"
      : "Adicionar à lista de não encontrados";
    notFound.addEventListener("click", async () => {
      notFound.disabled = true;
      const action = anime.in_not_found ? "remove" : "add";
      try {
        const result = await requestJson("/api/nao-encontrados", {
          method: "POST",
          body: JSON.stringify({ mal_id: anime.mal_id, page_id: (currentDefinition()?.parent_id || state.pageId), action }),
        });
        anime.in_not_found = result.in_not_found;
        notFound.textContent = anime.in_not_found ? "Na lista ✓" : "Não encontrados";
        notFound.classList.toggle("selected", anime.in_not_found);
        notFound.title = anime.in_not_found
          ? "Remover da lista de não encontrados"
          : "Adicionar à lista de não encontrados";
        showToast(
          anime.in_not_found
            ? "Anime adicionado à lista de não encontrados."
            : "Anime removido da lista de não encontrados."
        );
        await loadPageCounts();
        if (state.pageId.endsWith("::Nao_encontrados")) await loadAnimes();
      } catch (error) {
        showToast(error.message, "error");
      } finally {
        notFound.disabled = false;
      }
    });
    if (state.pageId !== "Decidir_depois") top.appendChild(notFound);

    const deferredButton = element("button", "deferred-button", state.pageId === "Decidir_depois" ? "Voltar à página" : "Decidir depois");
    deferredButton.type = "button";
    deferredButton.addEventListener("click", async () => {
      deferredButton.disabled = true;
      try {
        await requestJson("/api/decidir-depois", { method: "POST", body: JSON.stringify({ mal_id: anime.mal_id, page_id: state.pageId === "Decidir_depois" ? state.pageId : (currentDefinition()?.parent_id || state.pageId), action: state.pageId === "Decidir_depois" ? "remove" : "add" }) });
        card.classList.add("removing");
        state.total = Math.max(0, state.total - 1);
        state.pageCount = Math.max(1, Math.ceil(state.total / 40));
        if (state.page > state.pageCount) state.page = state.pageCount;
        resultsCount.textContent = state.total.toLocaleString("pt-BR") + (state.total === 1 ? " anime" : " animes");
        renderPagination();
        window.setTimeout(() => { card.remove(); if (!list.querySelector(".anime-card")) loadAnimes(); }, 180);
        await loadPageCounts(false);
        showToast(state.pageId === "Decidir_depois" ? "Anime devolvido à página de origem." : "Anime movido para Decidir depois.");
      } catch (error) { deferredButton.disabled = false; showToast(error.message, "error"); }
    });
    top.appendChild(deferredButton);

    const seenButton = element(
      "button",
      "seen-button" + (anime.synopsis_seen ? " selected" : ""),
      anime.synopsis_seen ? "Sinopse vista ✓" : "Já vi a sinopse"
    );
    seenButton.type = "button";
    seenButton.title = anime.synopsis_seen
      ? "Desmarcar como sinopse já vista"
      : "Marcar como sinopse já vista";
    seenButton.addEventListener("click", async () => {
      seenButton.disabled = true;
      try {
        const result = await requestJson("/api/sinopses-vistas", {
          method: "POST",
          body: JSON.stringify({ action: "toggle", mal_id: anime.mal_id }),
        });
        anime.synopsis_seen = result.synopsis_seen;
        showToast(anime.synopsis_seen ? "Sinopse marcada como vista." : "Marcação removida.");
        await loadAnimes();
      } catch (error) {
        showToast(error.message, "error");
        seenButton.disabled = false;
      }
    });
    top.appendChild(seenButton);

    const remove = element("button", "remove-button");
    remove.type = "button";
    remove.setAttribute("aria-label", "Remover anime desta página");
    remove.title = "Remover desta página";
    remove.appendChild(icon("trash"));
    remove.addEventListener("click", () => removeAnime(anime, card));
    if (state.pageId !== "Decidir_depois") top.appendChild(remove);
    card.appendChild(top);

    card.appendChild(element("h2", "anime-title", anime.title));
    if (anime.english_title && anime.english_title !== anime.title) {
      card.appendChild(element("p", "anime-english-title", anime.english_title));
    }

    const genreArea = element("div", "genre-area");
    addTagGroup(genreArea, "MAL", anime.genres_mal, "tag");
    addTagGroup(genreArea, "AniList", anime.genres_anilist, "tag anilist-tag");
    card.appendChild(genreArea);

    const synopsisToggle = element("button", "synopsis-toggle", "Sinopse");
    synopsisToggle.type = "button";
    synopsisToggle.setAttribute("aria-expanded", "false");
    const synopsisPanel = element("section", "synopsis-panel");
    synopsisPanel.hidden = true;
    synopsisToggle.addEventListener("click", async () => {
      const opening = synopsisPanel.hidden;
      synopsisPanel.hidden = !opening;
      synopsisToggle.setAttribute("aria-expanded", opening ? "true" : "false");
      if (!opening || synopsisPanel.dataset.loaded === "true" || synopsisPanel.dataset.loading === "true") return;
      await loadSynopsisPanel(anime, synopsisPanel);
    });
    card.append(synopsisToggle, synopsisPanel);
    if ((anime.themes && anime.themes.length) || (anime.demographics && anime.demographics.length)) {
      const extras = element("div", "extra-info");
      if (anime.themes?.length) {
        extras.appendChild(element("span", "extra-label", "Temas"));
        extras.appendChild(element("span", "extra-value", anime.themes.join(" · ")));
      }
      if (anime.demographics?.length) {
        extras.appendChild(element("span", "extra-label", "Demografia"));
        extras.appendChild(element("span", "extra-value", anime.demographics.join(" · ")));
      }
      card.appendChild(extras);
    }

    const footer = element("div", "card-footer");
    const originParts = [];
    if (anime.production_type) originParts.push(anime.production_type.replaceAll("_", " "));
    else if (anime.country) originParts.push(anime.country);
    if (anime.language) originParts.push(anime.language.toUpperCase());
    if (anime.episodes) originParts.push(anime.episodes + " episódios");
    if (anime.rating) originParts.push(anime.rating);
    if (originParts.length) footer.appendChild(element("span", "origin-info", originParts.join(" · ")));

    const links = element("div", "source-links");
    if (anime.mal_url) {
      const a = element("a", "", "MAL");
      a.href = anime.mal_url;
      a.target = "_blank";
      a.rel = "noopener noreferrer";
      links.appendChild(a);
    }
    if (anime.anilist_url) {
      const a = element("a", "", "AniList");
      a.href = anime.anilist_url;
      a.target = "_blank";
      a.rel = "noopener noreferrer";
      links.appendChild(a);
    }
    if (links.childElementCount) footer.appendChild(links);
    if (footer.childElementCount) card.appendChild(footer);

    return card;
  }

  function renderPagination() {
    pagination.replaceChildren();
    if (state.pageCount <= 1) return;
    const previous = element("button", "pagination-button", "Anterior");
    previous.type = "button";
    previous.disabled = state.page <= 1;
    previous.addEventListener("click", () => {
      state.page -= 1;
      loadAnimes();
      window.scrollTo({ top: 0, behavior: "smooth" });
    });
    const label = element("span", "pagination-label", "Página " + state.page + " de " + state.pageCount);
    const next = element("button", "pagination-button", "Próxima");
    next.type = "button";
    next.disabled = state.page >= state.pageCount;
    next.addEventListener("click", () => {
      state.page += 1;
      loadAnimes();
      window.scrollTo({ top: 0, behavior: "smooth" });
    });
    pagination.append(previous, label, next);
  }

  async function loadAnimes() {
    const definition = currentDefinition();
    if (!definition) return;
    state.loading = true;
    list.replaceChildren(element("div", "loading-state", "Carregando animes…"));
    const params = new URLSearchParams({
      page_id: state.pageId,
      year: state.year,
      q: state.query,
      page: String(state.page),
    });
    try {
      const data = await requestJson("/api/animes?" + params.toString());
      state.page = data.page_number;
      state.pageCount = data.page_count;
      state.total = data.total;
      updateYearOptions(data.years);
      resultsCount.textContent =
        data.total.toLocaleString("pt-BR") + (data.total === 1 ? " anime" : " animes");
      $("#page-indicator").textContent =
        data.total ? "Exibindo " + (data.items.length ? ((data.page_number - 1) * data.page_size + 1) : 0)
          + "–" + ((data.page_number - 1) * data.page_size + data.items.length) : "";
      list.replaceChildren();
      if (!data.items.length) {
        const empty = element("div", "empty-state");
        empty.appendChild(element("div", "empty-icon", "⌕"));
        empty.appendChild(element("h2", "", state.hasCatalog ? "Nenhum anime encontrado" : "Catálogo ainda não gerado"));
        empty.appendChild(element(
          "p", "",
          state.hasCatalog
            ? "Não há resultados para os filtros selecionados."
            : "Execute a coleta e a classificação do projeto para preencher esta página."
        ));
        list.appendChild(empty);
      } else {
        const grid = element("div", "anime-grid");
        for (const anime of data.items) grid.appendChild(makeAnimeCard(anime));
        list.appendChild(grid);
      }
      renderPagination();
    } catch (error) {
      list.replaceChildren(element("div", "error-state", error.message));
      showToast(error.message, "error");
    } finally {
      state.loading = false;
    }
  }

  async function removeAnime(anime, card) {
    const title = anime.title || "este anime";
    const accepted = window.confirm(
      "Remover “" + title + "” desta página?\n\nEle não voltará a aparecer aqui em uma nova classificação. O registro original será preservado no catálogo e em outras páginas."
    );
    if (!accepted) return;

    const button = card.querySelector(".remove-button");
    button.disabled = true;
    try {
      await requestJson("/api/remove", {
        method: "POST",
        body: JSON.stringify({ page_id: state.pageId, mal_id: anime.mal_id }),
      });
      card.classList.add("removing");
      state.total = Math.max(0, state.total - 1);
      state.pageCount = Math.max(1, Math.ceil(state.total / 40));
      if (state.page > state.pageCount) state.page = state.pageCount;
      resultsCount.textContent = state.total.toLocaleString("pt-BR") + (state.total === 1 ? " anime" : " animes");
      renderPagination();
      showToast("Anime removido desta página.");
      window.setTimeout(() => { card.remove(); if (!list.querySelector(".anime-card")) loadAnimes(); }, 180);
      await loadPageCounts(false);
    } catch (error) {
      button.disabled = false;
      showToast(error.message, "error");
    }
  }

  async function markFilteredAsSeen() {
    const button = $("#mark-all-seen");
    if (!button || button.disabled) return;
    const scope = state.year === "todos" ? "todos os anos desta página" : "o ano " + state.year;
    const accepted = window.confirm(
      "Marcar como já vistas todas as sinopses das obras de " + scope +
      (state.query ? " que correspondem à busca atual" : "") +
      "? A marcação será mantida mesmo ao trocar o filtro de ano."
    );
    if (!accepted) return;
    button.disabled = true;
    try {
      const result = await requestJson("/api/sinopses-vistas", {
        method: "POST",
        body: JSON.stringify({
          action: "mark_filtered",
          page_id: state.pageId,
          year: state.year,
          q: state.query,
        }),
      });
      showToast(result.marked
        ? result.marked + (result.marked === 1 ? " anime marcado como visto." : " animes marcados como vistos.")
        : "Todas as obras deste filtro já estavam marcadas.");
      await loadAnimes();
    } catch (error) {
      showToast(error.message, "error");
    } finally {
      button.disabled = false;
    }
  }

  async function loadPageCounts(updateCurrentCount = true) {
    try {
      const data = await requestJson("/api/pages");
      state.pages = data.pages;
      state.catalogCount = data.catalog_count;
      state.hasCatalog = data.has_catalog;
      renderNavigation();
      const definition = currentDefinition();
      if (definition) {
        updateHeading(definition);
        if (updateCurrentCount) {
          const count = data.pages.find((p) => p.id === state.pageId)?.count ?? 0;
          resultsCount.textContent = count.toLocaleString("pt-BR") + (count === 1 ? " anime" : " animes");
        }
      }
    } catch (error) {
      showToast(error.message, "error");
    }
  }

  async function openPage(pageId) {
    if (state.pageId === pageId) return;
    state.pageId = pageId;
    state.year = "todos";
    state.page = 1;
    renderNavigation();
    const definition = currentDefinition();
    if (definition) updateHeading(definition);
    await loadAnimes();
  }

  async function initialize() {
    try {
      const data = await requestJson("/api/pages");
      state.pages = data.pages;
      state.catalogCount = data.catalog_count;
      state.hasCatalog = data.has_catalog;
      if (!state.pages.some((page) => page.id === state.pageId)) {
        state.pageId = state.pages[0]?.id || "";
      }
      renderNavigation();
      const definition = currentDefinition();
      if (definition) updateHeading(definition);
      await loadAnimes();
    } catch (error) {
      navigation.replaceChildren(element("div", "error-state", error.message));
      list.replaceChildren(element("div", "error-state", error.message));
    }
  }

  $("#mark-all-seen").addEventListener("click", markFilteredAsSeen);

  yearFilter.addEventListener("change", () => {
    state.year = yearFilter.value;
    state.page = 1;
    loadAnimes();
  });

  let searchTimer;
  searchInput.addEventListener("input", () => {
    window.clearTimeout(searchTimer);
    searchTimer = window.setTimeout(() => {
      state.query = searchInput.value.trim();
      state.page = 1;
      loadAnimes();
    }, 220);
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "/" && !["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName)) {
      event.preventDefault();
      searchInput.focus();
    }
    if (event.key === "Escape" && document.activeElement === searchInput) {
      searchInput.value = "";
      state.query = "";
      state.page = 1;
      loadAnimes();
      searchInput.blur();
    }
  });

  initialize();
})();
