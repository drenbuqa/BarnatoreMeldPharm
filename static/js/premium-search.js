(() => {
  'use strict';

  const desktopInput = document.getElementById('premiumProductSearch');
  const mobileInput = document.getElementById('premiumProductSearchMobile');
  if (!desktopInput && !mobileInput) return;

  const MOBILE_MAX = 768;
  const DEBOUNCE_MS = 190;
  const HISTORY_KEY = 'meldRecentSearches';
  const shortcuts = ['SPF 50', 'Vitaminë D', 'Hidratues', 'Krem për sy'];
  const brandLogos = {
    cerave: '/static/img/brands/CeraVe.png',
    eucerin: '/static/img/brands/eucerin.png',
    'la roche-posay': '/static/img/brands/laroche-posay.png',
    'la roche posay': '/static/img/brands/laroche-posay.png',
    vichy: '/static/img/brands/vichy.png',
    swanson: '/static/img/brands/swanson.png',
    pediakid: '/static/img/brands/pediakid.png',
    vitabiotics: '/static/img/brands/vitabiotics.png',
    pharmaceris: '/static/img/brands/pharmaceris.png',
    bioblas: '/static/img/brands/bioblas.png',
    curaprox: '/static/img/brands/curaprox.png',
    restorex: '/static/img/brands/restorex.png'
  };

  const state = {
    open: false,
    mobile: false,
    panel: null,
    backdrop: null,
    sourceInput: null,
    timer: null,
    controller: null,
    generation: 0,
    activeIndex: -1,
    scrollY: 0,
    historyEntry: false,
    closingFromPopstate: false,
    discoveryProducts: [],
    query: '',
    queryIdentity: '',
    lastRequestKind: 'discovery',
    suppressOpen: false
  };

  function cleanQuery(value) {
    return String(value || '').replace(/\s+/g, ' ').trim();
  }

  const escapeHtml = value => String(value ?? '').replace(/[&<>'"]/g, char => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', "'": '&#39;', '"': '&quot;'
  })[char]);

  function normalizeMeasurement(value) {
    return String(value || '').replace(/(\d+(?:[.,]\d+)?)\s*(ml|mg|mcg|g|kg|l)\b/gi,
      (_, number, unit) => `${number} ${unit.toLowerCase()}`);
  }

  function recentSearches() {
    try {
      const value = JSON.parse(sessionStorage.getItem(HISTORY_KEY) || '[]');
      return Array.isArray(value) ? value.filter(item => typeof item === 'string').slice(0, 6) : [];
    } catch (_) {
      return [];
    }
  }

  function writeRecentSearches(items) {
    try { sessionStorage.setItem(HISTORY_KEY, JSON.stringify(items.slice(0, 6))); } catch (_) {}
  }

  function saveSubmittedSearch(query) {
    query = cleanQuery(query);
    if (!query) return;
    const next = recentSearches().filter(item => item.toLowerCase() !== query.toLowerCase());
    next.unshift(query);
    writeRecentSearches(next);
  }

  function abortRequests() {
    clearTimeout(state.timer);
    state.timer = null;
    state.generation += 1;
    state.controller?.abort();
    state.controller = null;
  }

  function imageFallback(event) {
    const image = event.target;
    if (image.dataset.fallbackApplied) return;
    image.dataset.fallbackApplied = 'true';
    image.removeEventListener('error', imageFallback);
    image.src = '/static/img/placeholder.png';
  }

  function priceHtml(product) {
    const price = Number(product.price || 0);
    const discount = Number(product.discount_price || 0);
    if (discount > 0 && discount < price) {
      return `<span class="ps-old">€${price.toFixed(2)}</span><span>€${discount.toFixed(2)}</span>`;
    }
    return `<span>€${price.toFixed(2)}</span>`;
  }

  function productRow(product) {
    const url = product.product_url || `/product/${product.id}`;
    const meta = [product.brand, normalizeMeasurement(product.size)].filter(Boolean).join(' · ');
    return `<a class="ps-row ps-product ps-actionable" href="${escapeHtml(url)}">
      <span class="ps-thumb-wrap"><img class="ps-thumb" src="${escapeHtml(product.image_url || '/static/img/placeholder.png')}" alt="" loading="lazy"></span>
      <span class="ps-info"><span class="ps-name">${escapeHtml(product.name)}</span><span class="ps-meta">${escapeHtml(meta)}</span></span>
      <span class="ps-price">${priceHtml(product)}</span>
    </a>`;
  }

  function brandLink(brand) {
    const logo = brandLogos[brand.toLowerCase()];
    const content = logo
      ? `<img src="${logo}" alt="${escapeHtml(brand)}">`
      : `<span>${escapeHtml(brand)}</span>`;
    return `<a class="ps-brand ps-actionable" href="/products?brand=${encodeURIComponent(brand)}">${content}</a>`;
  }

  function historyHtml() {
    const items = recentSearches();
    if (!items.length) return '';
    return `<section class="ps-section ps-history-section">
      <div class="ps-head"><h2 class="ps-title">Kërkimet e fundit</h2><button class="ps-clear-all" type="button">Pastro të gjitha</button></div>
      <div class="ps-history">${items.map((query, index) => `<div class="ps-history-row">
        <button class="ps-history-query ps-query ps-actionable" type="button" data-query="${escapeHtml(query)}"><span class="iconify" data-icon="lucide:history"></span><span>${escapeHtml(query)}</span></button>
        <button class="ps-remove" type="button" data-history-index="${index}" aria-label="Hiq ${escapeHtml(query)}"><span class="iconify" data-icon="lucide:x"></span></button>
      </div>`).join('')}</div>
    </section>`;
  }

  function discoveryHtml(products) {
    const brands = [...new Set(products.map(product => product.brand).filter(Boolean))].slice(0, 5);
    return `<div class="ps-grid ps-discovery-grid">
      <div class="ps-col ps-discovery-left">${historyHtml()}
        <section class="ps-section"><h2 class="ps-title">Sugjerime</h2><div class="ps-chips">${shortcuts.map(query => `<button class="ps-chip ps-query ps-actionable" type="button" data-query="${escapeHtml(query)}">${escapeHtml(query)}</button>`).join('')}</div></section>
      </div>
      <div class="ps-col ps-results-col">
        ${brands.length ? `<section class="ps-section"><h2 class="ps-title">Brendet</h2><div class="ps-brands">${brands.map(brandLink).join('')}</div></section>` : ''}
        ${products.length ? `<section class="ps-section"><h2 class="ps-title">Produkte të zgjedhura</h2><div class="ps-list">${products.slice(0, 4).map(productRow).join('')}</div></section>` : ''}
      </div>
    </div>`;
  }

  function loadingHtml() {
    return `<div class="ps-loading" aria-label="Duke kërkuar"><div class="ps-skeleton"></div><div class="ps-skeleton"></div><div class="ps-skeleton"></div></div>`;
  }

  function emptyHtml(query, payload = {}) {
    const broader = cleanQuery(payload.broader_query);
    return `<div class="ps-empty"><span class="iconify" data-icon="lucide:search-x" data-width="30"></span>
      <h2>Nuk u gjetën produkte</h2><p>Nuk gjetëm rezultate për “${escapeHtml(query)}”.</p>
      <p>${broader ? 'Provo të kërkosh pa madhësinë ose kontrollo drejtshkrimin.' : 'Provo një emër tjetër ose kontrollo drejtshkrimin.'}</p>
      <div class="ps-empty-actions">${broader ? `<button class="ps-broaden-query" data-query="${escapeHtml(broader)}" type="button">Kërko “${escapeHtml(broader)}”</button>` : ''}
      <button class="ps-clear-query" type="button">Pastro kërkimin</button></div></div>`;
  }

  function liveHtml(query, payload) {
    const products = Array.isArray(payload.products) ? payload.products : [];
    const visibleProducts = products.slice(0, state.mobile ? 3 : 6);
    const total = Number(payload.total_count || 0);
    if (!products.length && total === 0) return emptyHtml(query, payload);

    const categories = (payload.matching_categories || []).slice(0, state.mobile ? 2 : 4);
    const brands = (payload.matching_brands || []).slice(0, state.mobile ? 2 : 4);
    const suggestions = (payload.suggestions || []).filter(item => item && item.toLowerCase() !== query.toLowerCase()).slice(0, 3);
    const secondary = `${suggestions.length ? `<section class="ps-live-section"><h2 class="ps-mini-title">Sugjerime</h2>${suggestions.map(item => `<button class="ps-shortcut ps-query ps-actionable" type="button" data-query="${escapeHtml(item)}"><span class="iconify" data-icon="lucide:search"></span>${escapeHtml(item)}</button>`).join('')}</section>` : ''}
      ${categories.length ? `<section class="ps-live-section"><h2 class="ps-mini-title">Kategoritë</h2>${categories.map(category => `<a class="ps-shortcut ps-actionable" href="/products?category=${encodeURIComponent(category)}"><span>${escapeHtml(category)}</span><span class="iconify" data-icon="lucide:chevron-right"></span></a>`).join('')}</section>` : ''}
      ${brands.length ? `<section class="ps-live-section"><h2 class="ps-mini-title">Brendet</h2><div class="ps-live-brands">${brands.map(brandLink).join('')}</div></section>` : ''}`;
    const countLabel = `${total} ${total === 1 ? 'produkt' : 'produkte'}`;
    const corrected = cleanQuery(payload.corrected_query);
    const correction = corrected && corrected.toLowerCase() !== cleanQuery(query).toLowerCase()
      ? `<div class="ps-correction"><span>Rezultate për <strong>“${escapeHtml(corrected)}”</strong></span><a href="/products?search=${encodeURIComponent(cleanQuery(query))}&original=1">Kërko vetëm “${escapeHtml(cleanQuery(query))}”</a></div>` : '';
    return `<div class="ps-grid ps-live-grid">
      <div class="ps-col ps-live-left">${secondary}</div>
      <div class="ps-col ps-results-col">${correction}<div class="ps-head"><h2 class="ps-title">Produktet</h2><span class="ps-count">${countLabel}</span></div>
        <div class="ps-list">${visibleProducts.map(productRow).join('')}</div>
      </div>
      <div class="ps-action-area"><a class="ps-action ps-actionable" href="/products?search=${encodeURIComponent(query)}">${total === 1 ? 'Shiko 1 produkt' : `Shiko ${total} produkte`}<span class="iconify" data-icon="lucide:arrow-right"></span></a></div>
    </div>`;
  }

  function errorHtml() {
    return `<div class="ps-error"><span class="iconify" data-icon="lucide:wifi-off" data-width="30"></span><h2>Kërkimi nuk u ngarkua</h2><p>Kontrollo lidhjen dhe provo përsëri.</p><button class="ps-retry" type="button">Provo përsëri</button></div>`;
  }

  function refreshIcons() {
    if (window.Iconify) window.Iconify.scan(state.panel);
  }

  function bindRenderedInteractions() {
    if (!state.panel) return;
    state.panel.querySelectorAll('.ps-thumb').forEach(image => image.addEventListener('error', imageFallback, { once: true }));
    state.panel.querySelectorAll('.ps-query').forEach(button => button.addEventListener('click', () => submitSearch(button.dataset.query)));
    state.panel.querySelector('.ps-broaden-query')?.addEventListener('click', event => handleQueryChange(event.currentTarget.dataset.query));
    state.panel.querySelector('.ps-clear-query')?.addEventListener('click', clearQuery);
    state.panel.querySelector('.ps-retry')?.addEventListener('click', () => {
      if (state.lastRequestKind === 'discovery' || !state.queryIdentity) requestDiscovery();
      else requestLiveResults(state.queryIdentity);
    });
    state.panel.querySelector('.ps-clear-all')?.addEventListener('click', () => {
      writeRecentSearches([]);
      renderDiscovery(state.discoveryProducts);
    });
    state.panel.querySelectorAll('.ps-remove').forEach(button => button.addEventListener('click', () => {
      const items = recentSearches();
      items.splice(Number(button.dataset.historyIndex), 1);
      writeRecentSearches(items);
      renderDiscovery(state.discoveryProducts);
    }));
    state.activeIndex = -1;
    refreshIcons();
  }

  function setContent(html) {
    if (!state.panel) return;
    state.panel.querySelector('.ps-content').innerHTML = html;
    bindRenderedInteractions();
  }

  function renderDiscovery(products) {
    if (!state.panel || state.queryIdentity) return;
    state.panel.classList.remove('has-query');
    setContent(discoveryHtml(products));
    announce('Sugjerimet e kërkimit u ngarkuan');
  }

  async function requestDiscovery() {
    abortRequests();
    state.lastRequestKind = 'discovery';
    const generation = state.generation;
    state.controller = new AbortController();
    setContent(loadingHtml());
    try {
      const response = await fetch('/api/search?limit=12', { signal: state.controller.signal });
      if (!response.ok) throw new Error('request-failed');
      const products = await response.json();
      if (!state.open || generation !== state.generation || state.queryIdentity) return;
      state.discoveryProducts = Array.isArray(products) ? products : [];
      renderDiscovery(state.discoveryProducts);
    } catch (error) {
      if (error.name === 'AbortError' || !state.open || generation !== state.generation) return;
      setContent(errorHtml());
    }
  }

  async function requestLiveResults(query) {
    abortRequests();
    const requestIdentity = cleanQuery(query);
    if (!requestIdentity) return requestDiscovery();
    state.lastRequestKind = 'live';
    const generation = state.generation;
    state.controller = new AbortController();
    state.panel?.classList.add('has-query');
    setContent(loadingHtml());
    try {
      const response = await fetch(`/api/search?q=${encodeURIComponent(requestIdentity)}&limit=6&include_count=1`, { signal: state.controller.signal });
      if (!response.ok) throw new Error('request-failed');
      const payload = await response.json();
      if (!payload || !Array.isArray(payload.products) || !Number.isFinite(Number(payload.total_count))) throw new Error('invalid-response');
      if (!state.open || generation !== state.generation || requestIdentity !== state.queryIdentity) return;
      setContent(liveHtml(state.query, payload));
      announce(`${payload.total_count} rezultate`);
    } catch (error) {
      if (error.name === 'AbortError' || !state.open || generation !== state.generation) return;
      setContent(errorHtml());
      announce('Kërkimi nuk u ngarkua');
    }
  }

  function announce(message) {
    const live = state.panel?.querySelector('.ps-live');
    if (live) live.textContent = message;
  }

  function setMirroredValues(query) {
    state.query = String(query || '');
    state.queryIdentity = cleanQuery(query);
    if (state.sourceInput) state.sourceInput.value = query;
    const overlayInput = state.panel?.querySelector('.ps-mobile-input');
    if (overlayInput && overlayInput.value !== query) overlayInput.value = query;
    state.panel?.querySelector('.ps-mobile-clear')?.classList.toggle('is-visible', Boolean(state.queryIdentity));
  }

  function handleQueryChange(query) {
    setMirroredValues(query);
    abortRequests();
    if (!state.queryIdentity) {
      requestDiscovery();
      return;
    }
    const requestIdentity = state.queryIdentity;
    state.timer = window.setTimeout(() => requestLiveResults(requestIdentity), DEBOUNCE_MS);
  }

  function clearQuery() {
    handleQueryChange('');
    state.panel?.querySelector('.ps-mobile-input')?.focus();
  }

  function submitSearch(query) {
    const clean = cleanQuery(query || state.query);
    if (!clean) return;
    saveSubmittedSearch(clean);
    window.location.assign(`/products?search=${encodeURIComponent(clean)}`);
  }

  function actionableItems() {
    return [...(state.panel?.querySelectorAll('.ps-actionable') || [])].filter(element => element.offsetParent !== null);
  }

  function updateActiveItem(nextIndex) {
    const items = actionableItems();
    if (!items.length) return;
    state.activeIndex = (nextIndex + items.length) % items.length;
    items.forEach((item, index) => {
      item.classList.toggle('is-active', index === state.activeIndex);
      if (index === state.activeIndex) item.setAttribute('aria-current', 'true');
      else item.removeAttribute('aria-current');
    });
    items[state.activeIndex].scrollIntoView({ block: 'nearest' });
  }

  function handleKeyboard(event) {
    if (!state.open) return;
    const items = actionableItems();
    if (event.key === 'ArrowDown') {
      event.preventDefault();
      updateActiveItem(state.activeIndex + 1);
    } else if (event.key === 'ArrowUp') {
      event.preventDefault();
      updateActiveItem(state.activeIndex < 0 ? items.length - 1 : state.activeIndex - 1);
    } else if (event.key === 'Enter') {
      if (state.activeIndex >= 0 && items[state.activeIndex]) {
        event.preventDefault();
        items[state.activeIndex].click();
      } else if (event.target.matches('input')) {
        event.preventDefault();
        submitSearch(event.target.value);
      }
    } else if (event.key === 'Escape') {
      event.preventDefault();
      closeSearch({ restoreFocus: true, consumeHistory: true });
    } else if (event.key === 'Tab' && state.mobile) {
      const focusable = [...state.panel.querySelectorAll('button:not([disabled]),a[href],input')].filter(item => item.offsetParent !== null);
      if (!focusable.length) return;
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
      else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
    } else if (event.key.length === 1 && document.activeElement !== currentTextInput()) {
      currentTextInput()?.focus();
    }
  }

  function currentTextInput() {
    return state.mobile ? state.panel?.querySelector('.ps-mobile-input') : state.sourceInput;
  }

  function buildShell() {
    state.backdrop = document.createElement('div');
    state.backdrop.className = 'ps-backdrop';
    state.panel = document.createElement('section');
    state.panel.className = 'ps-panel';
    state.panel.id = 'premiumSearchDialog';
    state.panel.setAttribute('role', 'dialog');
    state.panel.setAttribute('aria-modal', state.mobile ? 'true' : 'false');
    state.panel.setAttribute('aria-label', 'Kërkimi i produkteve');
    state.panel.innerHTML = `<div class="ps-mobile-bar">
      <button class="ps-mobile-back" type="button" aria-label="Mbyll kërkimin"><span class="iconify" data-icon="lucide:arrow-left"></span></button>
      <div class="ps-mobile-input-wrap"><span class="iconify ps-mobile-search-icon" data-icon="lucide:search"></span><input class="ps-mobile-input" type="text" inputmode="search" enterkeyhint="search" placeholder="Kërko produkte, brende..." aria-label="Kërko produkte"><button class="ps-mobile-clear" type="button" aria-label="Pastro kërkimin"><span class="iconify" data-icon="lucide:x"></span></button></div>
    </div><div class="ps-live" aria-live="polite" aria-atomic="true"></div><div class="ps-content"></div>`;
    document.body.append(state.backdrop, state.panel);
    state.backdrop.addEventListener('click', () => closeSearch({ restoreFocus: true, consumeHistory: false }));
    state.panel.querySelector('.ps-mobile-back').addEventListener('click', () => closeSearch({ restoreFocus: false, consumeHistory: true }));
    state.panel.querySelector('.ps-mobile-clear').addEventListener('click', clearQuery);
    const overlayInput = state.panel.querySelector('.ps-mobile-input');
    overlayInput.addEventListener('input', event => handleQueryChange(event.target.value));
    state.panel.addEventListener('keydown', handleKeyboard);
    refreshIcons();
  }

  function dispatchSearchState(open) {
    document.dispatchEvent(new CustomEvent('meld:search-state', { detail: { open } }));
  }

  function openSearch(input) {
    if (state.open) return;
    state.open = true;
    state.mobile = window.innerWidth <= MOBILE_MAX;
    state.sourceInput = input;
    state.scrollY = window.scrollY;
    state.query = input.value || '';
    state.queryIdentity = cleanQuery(state.query);
    buildShell();
    document.body.classList.add('ps-search-active', 'ps-lock');
    input.setAttribute('aria-expanded', 'true');
    input.setAttribute('aria-controls', state.panel.id);
    dispatchSearchState(true);
    if (state.mobile && !history.state?.meldSearchOpen) {
      history.pushState({ ...(history.state || {}), meldSearchOpen: true }, '', location.href);
      state.historyEntry = true;
    }
    handleQueryChange(state.query);
    if (state.mobile) requestAnimationFrame(() => currentTextInput()?.focus({ preventScroll: true }));
  }

  function closeSearch({ restoreFocus = true, consumeHistory = false } = {}) {
    if (!state.open) return;
    abortRequests();
    const source = state.sourceInput;
    state.open = false;
    state.panel?.remove();
    state.backdrop?.remove();
    state.panel = null;
    state.backdrop = null;
    document.body.classList.remove('ps-search-active', 'ps-lock');
    source?.setAttribute('aria-expanded', 'false');
    dispatchSearchState(false);
    window.scrollTo({ top: state.scrollY, behavior: 'instant' });
    if (consumeHistory && state.historyEntry && !state.closingFromPopstate) {
      state.historyEntry = false;
      history.back();
    } else {
      state.historyEntry = false;
    }
    if (restoreFocus) {
      state.suppressOpen = true;
      requestAnimationFrame(() => {
        source?.focus({ preventScroll: true });
        window.setTimeout(() => { state.suppressOpen = false; }, 0);
      });
    }
  }

  [desktopInput, mobileInput].filter(Boolean).forEach(input => {
    input.setAttribute('role', 'combobox');
    input.setAttribute('aria-expanded', 'false');
    input.setAttribute('aria-haspopup', 'dialog');
    input.addEventListener('focus', () => { if (!state.suppressOpen) openSearch(input); });
    input.addEventListener('click', () => { if (!state.open && !state.suppressOpen) openSearch(input); });
    input.addEventListener('input', event => {
      if (!state.open && !state.suppressOpen) openSearch(input);
      else if (state.open) handleQueryChange(event.target.value);
    });
    input.addEventListener('keydown', handleKeyboard);
    input.closest('form')?.addEventListener('submit', event => {
      event.preventDefault();
      submitSearch(input.value);
    });
  });

  window.addEventListener('popstate', () => {
    if (!state.open) return;
    state.closingFromPopstate = true;
    closeSearch({ restoreFocus: false, consumeHistory: false });
    state.closingFromPopstate = false;
  });
  window.addEventListener('pageshow', event => { if (event.persisted && state.open) closeSearch({ restoreFocus: false }); });
  window.addEventListener('resize', () => {
    if (!state.open) return;
    const shouldBeMobile = window.innerWidth <= MOBILE_MAX;
    if (shouldBeMobile === state.mobile) return;
    const query = state.query;
    const source = shouldBeMobile ? (mobileInput || desktopInput) : (desktopInput || mobileInput);
    if (state.historyEntry && history.state?.meldSearchOpen) {
      const nextState = { ...(history.state || {}) };
      delete nextState.meldSearchOpen;
      history.replaceState(nextState, '', location.href);
    }
    closeSearch({ restoreFocus: false, consumeHistory: false });
    source.value = query;
    openSearch(source);
  });
  window.visualViewport?.addEventListener('resize', () => {
    if (state.mobile && state.panel) state.panel.style.setProperty('--ps-vvh', `${window.visualViewport.height}px`);
  });
})();
