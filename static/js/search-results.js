(() => {
  'use strict';

  const summary = document.querySelector('[data-search-results-summary]');
  const grid = document.getElementById('productGrid');
  if (!summary || !grid) return;

  function updateCount(value) {
    const total = Math.max(0, Number(value || 0));
    const count = summary.querySelector('[data-search-total]');
    const noun = summary.querySelector('[data-search-noun]');
    if (count) count.textContent = String(total);
    if (noun) noun.textContent = total === 1 ? 'produkt' : 'produkte';
  }

  const originalUpdate = window.updateResultsCount;
  window.updateResultsCount = function updateSearchResultsCount(value) {
    if (typeof originalUpdate === 'function') originalUpdate(value);
    updateCount(value);
  };

  function recoveryUrl(clearFilters = false, queryOverride = null) {
    const params = new URLSearchParams(location.search);
    params.delete('ajax'); params.delete('page'); params.delete('per_page');
    if (queryOverride !== null) params.set('search', queryOverride);
    if (clearFilters) {
      ['category', 'subcategory', 'brand', 'min_price', 'max_price', 'discount_only',
       'no_discount', 'best_sellers', 'pharmacist_choice', 'labels', 'offer_name'].forEach(key => params.delete(key));
    }
    return `/products${params.toString() ? `?${params}` : ''}`;
  }

  function renderAjaxEmpty(data) {
    if (Number(data.total_count || 0) !== 0) return;
    const query = String(data.search_query || summary.dataset.query || '').trim();
    const hasFilters = Boolean(data.has_active_filters);
    const broader = String(data.broader_query || '').trim();
    const empty = document.createElement('div');
    empty.className = 'search-results-empty';
    empty.style.gridColumn = '1/-1';
    const icon = document.createElement('span'); icon.className = 'iconify search-results-empty-icon'; icon.dataset.icon = 'lucide:search-x';
    const title = document.createElement('h2'); title.textContent = 'Nuk u gjetën produkte';
    const detail = document.createElement('p'); detail.textContent = query ? `Nuk gjetëm rezultate për “${query}”.` : 'Nuk u gjetën produkte me filtrat aktivë.';
    const help = document.createElement('p');
    help.textContent = hasFilters ? 'Filtrat aktivë mund të kenë hequr rezultatet e kërkimit.' :
      broader ? 'Provo të kërkosh pa madhësinë ose kontrollo drejtshkrimin.' : 'Provo një emër tjetër ose kontrollo drejtshkrimin.';
    const actions = document.createElement('div'); actions.className = 'search-results-empty-actions';
    if (hasFilters) {
      const reset = document.createElement('a'); reset.className = 'search-recovery-primary'; reset.href = recoveryUrl(true); reset.textContent = 'Pastro filtrat'; actions.append(reset);
    }
    if (broader) {
      const broad = document.createElement('a'); broad.className = 'search-recovery-primary'; broad.href = recoveryUrl(false, broader); broad.textContent = `Kërko “${broader}”`; actions.append(broad);
    }
    const clear = document.createElement('a'); clear.className = 'search-recovery-secondary'; clear.href = '/products'; clear.textContent = 'Pastro kërkimin'; actions.append(clear);
    empty.append(icon, title, detail, help, actions); grid.replaceChildren(empty);
    if (window.Iconify) window.Iconify.scan(empty);
  }

  document.addEventListener('meld:shop-results', event => {
    updateCount(event.detail?.total_count);
    renderAjaxEmpty(event.detail || {});
  });

  window.addEventListener('pageshow', () => {
    const params = new URLSearchParams(location.search);
    const query = params.get('search') || params.get('q') || '';
    document.querySelectorAll('#premiumProductSearch,#premiumProductSearchMobile').forEach(input => {
      input.value = query;
    });
  });

  // AJAX filtering uses pushState. A history traversal must restore the
  // server-rendered grid for that exact URL instead of leaving newer cards in
  // place under an older query/filter state.
  window.addEventListener('popstate', () => {
    window.location.reload();
  });
})();
