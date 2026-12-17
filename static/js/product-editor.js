/* product-editor.js — Phase 3B.3
   Inline variant editor, improved gallery, auto-detect attrs, premium UX
*/
const PEditor = (() => {

  /* ── State ──────────────────────────────────────────────────────────── */
  let _cfg     = {};
  let _product = null;
  let _dirty   = false;
  let _saving  = false;
  let _currentTab  = 'informacioni';
  let _currentCtab = 'desc';
  let _hasVariants = false;
  let _quills  = {};
  let _sourcesOpen = false;
  let _sources = [];
  let _subcats = {};
  let _leaveUrl = null;

  /* ── Init ───────────────────────────────────────────────────────────── */
  function init(cfg) {
    _cfg = cfg;

    const pEl = document.getElementById('pe-product-data');
    const cEl = document.getElementById('pe-categories-data');
    const bEl = document.getElementById('pe-brands-data');
    _product   = pEl ? JSON.parse(pEl.textContent || 'null') : null;
    const categories = cEl ? JSON.parse(cEl.textContent || '[]') : [];
    const brands     = bEl ? JSON.parse(bEl.textContent || '[]') : [];

    _buildSubcatMap(categories);
    _buildBrandList(brands);
    _loadProduct();
    _initRichText();
    _initAttrs();
    _initGallery();
    SelectControl.init();
    DatePicker.init();
    _initToastContainer();

    window.addEventListener('beforeunload', (e) => {
      if (_dirty) { e.preventDefault(); e.returnValue = ''; }
    });
  }

  function _buildSubcatMap(categories) {
    _subcats = {};
    if (Array.isArray(categories)) {
      categories.forEach(c => {
        if (typeof c === 'object' && c.subcategories) {
          _subcats[c.name] = c.subcategories;
        } else if (typeof c === 'object' && c.name) {
          _subcats[c.name] = [];
        }
      });
    } else if (categories && typeof categories === 'object') {
      _subcats = categories;
    }
  }

  function _buildBrandList(brands) {
    window.__peBrands = brands.map(b => typeof b === 'object' ? (b.name || b) : b);
  }

  function _loadProduct() {
    if (!_product) {
      Variants._init([], []);
      _populateVisibleProductTypes();
      _resolveAttributeGroup();
      _renderVariantSummary();
      return;
    }

    const cat = _product.category || '';
    if (cat) onCatChange(cat, _product.subcategory || '', true);

    _populateVisibleProductTypes(_product.product_type_id || _product.product_type || '');

    const ptSelect = document.getElementById('peAttrType');
    if (ptSelect) {
      _populateProductTypes(ptSelect);
      const resolved = _product.attribute_group || ProductAttributes?.resolveAttributeGroup?.(cat, _product.subcategory || '', _product.product_type_id || _product.product_type || '') || '';
      if (resolved) ptSelect.value = resolved;
      if (_product.attribute_group && !(_product.product_type_id || _product.product_type)) {
        ptSelect.dataset.override='1';
      }
    }

    _hasVariants = !!(_product.has_variants || (_product.variants && _product.variants.length > 0));
    setVariantMode(_hasVariants, true);

    const hasDiscount = _product.discount_price && parseFloat(_product.discount_price) > 0;
    if (hasDiscount) {
      toggleDiscount(true);
      const pct = _calcDiscountPct(_product.price, _product.discount_price);
      const pctEl = document.getElementById('peDiscountPct');
      if (pctEl && pct) pctEl.value = pct;
      if (_product.discount_from || _product.discount_until) {
        const schkEl = document.getElementById('peDiscScheduleChk');
        if (schkEl) { schkEl.checked = true; toggleDiscountSchedule(); }
      }
    }

    _updatePreview();

    const ogs = _product.option_groups || [];
    const vs  = _product.variants || [];
    Variants._init(ogs, vs);

    _sources = _product.sources || [];
    _renderSources();

    Gallery._loadFromProduct();
    _updateTabCounts();

    if (_product.product_type) Attrs._render();
  }

  function _populateProductTypes(select) {
    if (!select || select.options.length > 1) return;
    const PA = (typeof ProductAttributes !== 'undefined') ? ProductAttributes : null;
    let types;
    if (PA && Array.isArray(PA.PRODUCT_TYPES)) {
      types = PA.PRODUCT_TYPES.map(t => ({ key: t.key, label: t.label }));
    } else if (PA && PA.PRODUCT_TYPES && typeof PA.PRODUCT_TYPES === 'object') {
      types = Object.entries(PA.PRODUCT_TYPES).map(([k,v]) => ({ key: k, label: typeof v === 'string' ? v : k }));
    } else {
      types = [
        {key:'skincare',label:'Kujdesi i lëkurës'},
        {key:'haircare',label:'Kujdesi i flokëve'},
        {key:'supplements',label:'Suplementet'},
        {key:'baby',label:'Produkte për foshnja'},
        {key:'medical',label:'Produkte mjekësore'},
        {key:'general',label:'Të përgjithshme'},
      ];
    }
    types.forEach(t => {
      const o = document.createElement('option');
      o.value = t.key; o.textContent = t.label;
      select.appendChild(o);
    });
  }

  /* ── Field change tracking ──────────────────────────────────────────── */
  function onFieldChange() {
    if (!_dirty) {
      _dirty = true;
    }
    _updatePreview();
  }

  function onNameChange(el) {
    const h1 = document.getElementById('peHeaderName');
    if (h1) h1.textContent = el.value || 'Produkt i ri';
    onFieldChange();
  }

  function onPriceChange() {
    const dp = document.getElementById('peDiscountPanel');
    if (dp && dp.style.display !== 'none') _syncDiscountPct();
  }

  /* ── Category / subcategory ────────────────────────────────────────── */
  function onCatChange(overrideCat, overrideSub, silent) {
    const catEl = document.getElementById('peCat');
    const subEl = document.getElementById('peSub');
    if (!catEl || !subEl) return;

    const cat = overrideCat || catEl.value;
    if (overrideCat) catEl.value = cat;
    const subcategories = _subcats[cat] || [];
    const priorSub = overrideSub || subEl.value || '';
    subEl.innerHTML = `<option value="" disabled ${priorSub ? '' : 'selected'}>${cat ? (subcategories.length ? 'Zgjidh nënkategorinë' : 'Nuk kërkohet nënkategori') : 'Zgjidh fillimisht kategorinë'}</option>`;
    subcategories.forEach(s => {
      const o = document.createElement('option');
      o.value = s; o.textContent = s;
      subEl.appendChild(o);
    });
    subEl.disabled = !cat || !subcategories.length;
    if (priorSub && subcategories.includes(priorSub)) subEl.value = priorSub;

    _populateVisibleProductTypes(document.getElementById('peProductTypeInfo')?.dataset.current || '', true);
    _resolveAttributeGroup();
    SelectControl.refresh(subEl);
    if (!silent) onFieldChange();
  }

  function onSubcategoryChange() {
    _populateVisibleProductTypes('', true);
    _resolveAttributeGroup();
    onFieldChange();
  }

  function _populateVisibleProductTypes(preferred, preserveCompatible) {
    const select = document.getElementById('peProductTypeInfo');
    if (!select) return;
    const status = document.getElementById('peProductTypeStatus');
    const cat = document.getElementById('peCat')?.value || '';
    const sub = document.getElementById('peSub')?.value || '';
    const requiresSubcategory = (_subcats[cat] || []).length > 0;
    const sufficient = !!cat && (!requiresSubcategory || !!sub);
    const suggestions = ProductAttributes?.getProductTypeSuggestions?.(cat, sub) || [];
    const suggestionIds = suggestions.map(item => typeof item === 'string' ? item : item.id);
    const selected = select.value || '';
    const savedLegacy = preferred || select.dataset.current || '';
    const resolvedSaved = ProductAttributes?.resolveProductTypeId?.(savedLegacy) || savedLegacy;
    const current = resolvedSaved || (preserveCompatible && suggestionIds.includes(selected) ? selected : '');
    const legacy = savedLegacy && !suggestionIds.includes(resolvedSaved) ? [{id:savedLegacy,label:savedLegacy,legacy:true}] : [];
    const values = [...legacy, ...suggestions.map(item => typeof item === 'string' ? {id:item,label:item} : item)];
    const placeholder = !cat ? 'Zgjidh fillimisht kategorinë' :
      (requiresSubcategory && !sub ? 'Zgjidh fillimisht nënkategorinë' :
      (!values.length ? 'Nuk ka hartëzim për këtë klasifikim' : 'Zgjidh llojin e produktit'));
    select.innerHTML = `<option value="" disabled ${current ? '' : 'selected'}>${placeholder}</option>` +
      values.map(value => `<option value="${_escAtt(value.id)}">${_escHtml(value.label)}${value.legacy ? ' (vlerë ekzistuese)' : ''}</option>`).join('');
    select.disabled = !sufficient || !values.length;
    if (current && values.some(value => value.id === current)) select.value = current;
    else if (suggestions.length === 1) {
      select.value = suggestionIds[0];
      requestAnimationFrame(() => onProductTypeChange());
    }
    if (status) {
      status.textContent = !cat ? 'Zgjidh kategorinë për të vazhduar.' :
        (requiresSubcategory && !sub ? 'Zgjidh nënkategorinë për të shfaqur llojet përkatëse.' :
        (!suggestions.length ? 'Nuk ka ende hartëzim për këtë klasifikim; lloji i produktit mbetet opsional.' : `${suggestions.length} lloje produkti të përshtatshme.`));
      status.classList.toggle('pe-helper-warning', sufficient && !suggestions.length);
    }
    select.dataset.current = '';
    SelectControl.refresh(select);
  }

  function _resolveAttributeGroup() {
    const groupSelect = document.getElementById('peAttrType');
    if (!groupSelect) return;
    const cat = document.getElementById('peCat')?.value || '';
    const sub = document.getElementById('peSub')?.value || '';
    const productType = document.getElementById('peProductTypeInfo')?.value || '';
    if (groupSelect.dataset.override !== '1') {
      groupSelect.value = ProductAttributes?.resolveAttributeGroup?.(cat, sub, productType) || '';
    }
    const label = document.getElementById('peAttrGroupLabel');
    const selected = groupSelect.options[groupSelect.selectedIndex];
    if (label) label.textContent = groupSelect.value ? `Automatik: ${selected?.textContent || groupSelect.value}` : 'Përcaktohet pas kategorizimit';
    Attrs._render();
  }

  function onProductTypeChange() {
    document.getElementById('peAttrType')?.removeAttribute('data-override');
    _resolveAttributeGroup();
    onFieldChange();
  }

  function focusCategory() {
    switchTab('informacioni');
    requestAnimationFrame(() => {
      const el = document.getElementById('peCat');
      el?.focus();
      el?.scrollIntoView({behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block:'center'});
    });
  }

  /* ── Variant mode ───────────────────────────────────────────────────── */
  function setVariantMode(enabled, silent) {
    _hasVariants = enabled;
    ['segNoVariants','segWithVariants'].forEach((id,i) => {
      const el = document.getElementById(id);
      if (el) el.classList.toggle('active', i === (enabled ? 1 : 0));
    });

    const simple = document.getElementById('peSimpleCard');
    const summ   = document.getElementById('peVariantSummaryCard');
    const noMsg  = document.getElementById('peNoVariantsMsg');
    const editor = document.getElementById('peVariantsEditor');

    if (simple) simple.style.display = enabled ? 'none' : '';
    if (summ)   summ.style.display   = (enabled && _product) ? '' : 'none';
    if (noMsg)  noMsg.style.display  = enabled ? 'none' : '';
    if (editor) editor.style.display = enabled ? ''     : 'none';

    Gallery._syncVariantPills();
    if (!silent) onFieldChange();
  }

  /* ── Discount ───────────────────────────────────────────────────────── */
  function toggleDiscount(forceShow) {
    const btn   = document.getElementById('peDiscountAddBtn');
    const panel = document.getElementById('peDiscountPanel');
    if (!panel) return;
    const show = forceShow === true ? true : (panel.style.display === 'none');
    panel.style.display = show ? '' : 'none';
    if (btn) btn.style.display = show ? 'none' : '';
    if (show) setTimeout(() => document.getElementById('peDiscountPrice')?.focus(), 50);
  }

  function removeDiscount() {
    ['peDiscountPrice','peDiscountPct','peDiscFrom','peDiscUntil'].forEach(id => {
      const el = document.getElementById(id);
      if (el) el.value = '';
    });
    const schk = document.getElementById('peDiscScheduleChk');
    if (schk) { schk.checked = false; toggleDiscountSchedule(); }
    const panel = document.getElementById('peDiscountPanel');
    const btn   = document.getElementById('peDiscountAddBtn');
    if (panel) panel.style.display = 'none';
    if (btn)   btn.style.display   = '';
    onFieldChange();
  }

  function toggleDiscountSchedule() {
    const chk    = document.getElementById('peDiscScheduleChk');
    const fields = document.getElementById('peDiscScheduleFields');
    if (fields) fields.style.display = (chk && chk.checked) ? '' : 'none';
  }

  function onDiscountChange(source) {
    const priceEl = document.getElementById('pePrice');
    const discEl  = document.getElementById('peDiscountPrice');
    const pctEl   = document.getElementById('peDiscountPct');
    if (!priceEl || !discEl || !pctEl) return;
    const price = parseFloat(priceEl.value) || 0;
    if (source === 'price') {
      const disc = parseFloat(discEl.value) || 0;
      pctEl.value = price > 0 && disc > 0 ? Math.round((1-disc/price)*100) : '';
    } else {
      const pct = parseFloat(pctEl.value) || 0;
      discEl.value = price > 0 && pct > 0 ? (price*(1-pct/100)).toFixed(2) : '';
    }
    onFieldChange();
  }

  function _syncDiscountPct() {
    const price = parseFloat(document.getElementById('pePrice')?.value) || 0;
    const disc  = parseFloat(document.getElementById('peDiscountPrice')?.value) || 0;
    const pctEl = document.getElementById('peDiscountPct');
    if (pctEl && price > 0 && disc > 0) pctEl.value = Math.round((1-disc/price)*100);
  }

  function _calcDiscountPct(price, discPrice) {
    const p = parseFloat(price)||0, d = parseFloat(discPrice)||0;
    return (p > 0 && d > 0) ? Math.round((1-d/p)*100) : '';
  }

  /* ── Live preview ───────────────────────────────────────────────────── */
  function _updatePreview() {
    const nameEl  = document.getElementById('pePreviewName');
    if (!nameEl) return;
    const name    = document.getElementById('peName')?.value || 'Produkt i ri';
    const brand   = document.getElementById('peBrand')?.value || '';
    const price   = parseFloat(document.getElementById('pePrice')?.value) || 0;
    const disc    = parseFloat(document.getElementById('peDiscountPrice')?.value) || 0;
    const inStock = document.getElementById('peInStock')?.checked;

    nameEl.textContent = name;
    const brandEl = document.getElementById('pePreviewBrand');
    if (brandEl) brandEl.textContent = brand;
    const priceEl = document.getElementById('pePreviewPricing');
    if (priceEl) {
      if (disc > 0 && disc < price) {
        priceEl.innerHTML = `<span style="text-decoration:line-through;font-size:13px;color:#999;font-weight:400">€${price.toFixed(2)}</span> <span style="color:#c0392b">€${disc.toFixed(2)}</span>`;
      } else if (price > 0) {
        priceEl.textContent = `€${price.toFixed(2)}`;
      } else {
        priceEl.textContent = '';
      }
    }
    const stockEl = document.getElementById('pePreviewStock');
    if (stockEl) { stockEl.textContent = inStock ? 'Në stok' : 'Pa stok'; stockEl.style.color = inStock ? '' : '#c0392b'; }
  }

  /* ── Brand combobox ─────────────────────────────────────────────────── */
  function onBrandInput(el) {
    const q = el.value.toLowerCase();
    const list = document.getElementById('peBrandList');
    if (!list) return;
    const filtered = (window.__peBrands || []).filter(b => b.toLowerCase().includes(q));
    if (filtered.length && q.length > 0) {
      list.innerHTML = filtered.slice(0,8).map(b => `<li onclick="PEditor._selectBrand('${_escAtt(b)}')">${_escHtml(b)}</li>`).join('');
      list.classList.add('open');
    } else {
      list.classList.remove('open');
    }
    onFieldChange();
  }
  function onBrandFocus()  { const el = document.getElementById('peBrand'); if (el?.value?.length) onBrandInput(el); }
  function onBrandBlur()   { setTimeout(() => document.getElementById('peBrandList')?.classList.remove('open'), 150); }
  function _selectBrand(b) { const el = document.getElementById('peBrand'); if (el) el.value = b; document.getElementById('peBrandList')?.classList.remove('open'); onFieldChange(); }

  /* ── Tabs ───────────────────────────────────────────────────────────── */
  function switchTab(name) {
    _currentTab = name;
    document.querySelectorAll('.pe-tab').forEach(t => t.classList.toggle('active', t.dataset.tab === name));
    document.querySelectorAll('.pe-panel').forEach(p => p.classList.toggle('pe-panel-hidden', p.id !== `panel-${name}`));
    if (name === 'karakteristikat') Attrs._renderFiltersSidebar();
    if (name === 'permbajtja') RichText._updateContentPreview();
  }

  function switchContentTab(name) {
    _currentCtab = name;
    document.querySelectorAll('.pe-ctab-btn').forEach(b => b.classList.toggle('active', b.dataset.ctab === name));
    document.querySelectorAll('.pe-ctab-panel').forEach(p => p.classList.toggle('pe-ctab-hidden', p.id !== `cpanel-${name}`));
    if (_quills[name]) _quills[name].focus();
    const previewKey = {desc:'Desc',usage:'Usage',ingr:'Ingr',fullIngr:'FullIngr'}[name];
    ['Desc','Usage','Ingr','FullIngr'].forEach(key => {
      const body = document.getElementById(`prev${key}Body`);
      const icon = document.getElementById(`prev${key}Chevron`);
      if (body) body.style.display = key === previewKey ? '' : 'none';
      if (icon) icon.className = key === previewKey ? 'fas fa-chevron-up' : 'fas fa-chevron-down';
    });
  }

  function toggleContentSection(key) {
    const body = document.getElementById(`prev${key}Body`);
    const chevron = document.getElementById(`prev${key}Chevron`);
    if (!body) return;
    const open = body.style.display !== 'none';
    body.style.display = open ? 'none' : '';
    if (chevron) chevron.className = open ? 'fas fa-chevron-down' : 'fas fa-chevron-up';
  }

  function toggleSources() {
    _sourcesOpen = !_sourcesOpen;
    const body = document.getElementById('peSourcesBody');
    const chevron = document.getElementById('peSourcesChevron');
    if (body)    body.style.display = _sourcesOpen ? '' : 'none';
    if (chevron) chevron.className  = _sourcesOpen ? 'fas fa-chevron-up' : 'fas fa-chevron-down';
    document.getElementById('peSourcesToggle')?.setAttribute('aria-expanded', String(_sourcesOpen));
  }

  function onAttrTypeChange() {
    const el = document.getElementById('peAttrType');
    if (el) el.dataset.override = el.value ? '1' : '0';
    _resolveAttributeGroup();
    onFieldChange();
  }

  /* ── Actions menu ───────────────────────────────────────────────────── */
  function toggleActionsMenu() {
    const dd = document.getElementById('peActionsDropdown');
    if (!dd) return;
    dd.hidden = !dd.hidden;
    if (!dd.hidden) setTimeout(() => document.addEventListener('click', _closeActionsMenu, {once:true}), 50);
  }
  function _closeActionsMenu() { const dd = document.getElementById('peActionsDropdown'); if (dd) dd.hidden = true; }

  function duplicateProduct() {
    _closeActionsMenu();
    const data = {
      brand:        document.getElementById('peBrand')?.value || '',
      category:     document.getElementById('peCat')?.value || '',
      subcategory:  document.getElementById('peSub')?.value || '',
      product_type: ProductAttributes?.getProductTypeLabel?.(document.getElementById('peProductTypeInfo')?.value || '') || '',
      product_type_id: document.getElementById('peProductTypeInfo')?.value || '',
    };
    sessionStorage.setItem('pe_duplicate', JSON.stringify(data));
    const target = new URL('/admin/product/new-v2', window.location.origin);
    target.searchParams.set('duplicate', '1');
    target.searchParams.set('next', _cfg.returnUrl || '/admin/products');
    window.location.href = target.pathname + target.search;
  }

  function deleteProduct() {
    _closeActionsMenu();
    if (!_cfg.productId) return;
    if (confirm('Fshi produktin? Ky veprim nuk mund të kthehet.')) {
      fetch(`/admin/product/delete/${_cfg.productId}`, {
        method: 'POST',
        headers: { 'X-CSRFToken': _cfg.csrfToken, 'Content-Type': 'application/json' }
      }).then(r => r.ok ? (window.location.href = '/admin/products') : alert('Gabim gjatë fshirjes.'));
    }
  }

  function _returnToProducts() {
    window.location.href = _cfg.returnUrl || '/admin/products';
  }
  function cancel() {
    if (_dirty) { Modals.open('modalUnsaved'); } else { _returnToProducts(); }
  }
  function confirmLeave() { _dirty = false; Modals.close(); _returnToProducts(); }

  /* ── Save ───────────────────────────────────────────────────────────── */
  function save() {
    if (_saving) return;
    const name = document.getElementById('peName')?.value?.trim();
    if (!name) { _showFieldError('err-name'); Toasts.show('Emri i produktit është i detyrueshëm.', 'error'); return; }
    if (!_hasVariants) {
      const price = document.getElementById('pePrice')?.value?.trim();
      if (!price || parseFloat(price) <= 0) { _showFieldError('err-price'); Toasts.show('Çmimi duhet të jetë më i madh se 0.', 'error'); return; }
    }

    _saving = true;
    const btn = document.getElementById('peSaveBtn');
    if (btn) { btn.disabled = true; btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Po ruaj...'; }

    fetch(_cfg.saveUrl, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': _cfg.csrfToken },
      body: JSON.stringify(_buildPayload()),
    })
    .then(r => r.json())
    .then(data => {
      if (data.ok || data.success) {
        _dirty = false;
        Toasts.show('Produkti u ruajt me sukses!', 'success');
        if (data.product_id && !_cfg.productId) {
          setTimeout(() => { window.location.href = data.redirect_url || `/admin/product/edit-v2/${data.product_id}`; }, 800);
        } else {
          if (btn) { btn.disabled = false; btn.innerHTML = '<i class="fas fa-save"></i> Ruaj ndryshimet'; }
        }
      } else {
        Toasts.show(data.error || 'Gabim gjatë ruajtjes.', 'error');
        if (btn) { btn.disabled = false; btn.innerHTML = '<i class="fas fa-save"></i> Ruaj ndryshimet'; }
      }
    })
    .catch(err => {
      Toasts.show('Gabim rrjeti: ' + err.message, 'error');
      if (btn) { btn.disabled = false; btn.innerHTML = '<i class="fas fa-save"></i> Ruaj ndryshimet'; }
    })
    .finally(() => { _saving = false; });
  }

  function _showFieldError(id) {
    const el = document.getElementById(id);
    if (el) { el.hidden = false; setTimeout(() => el.hidden = true, 4000); }
  }

  function _buildPayload() {
    const galData = Gallery.getAllData();
    const galAlts = Gallery.getAllAlts();
    const dp = document.getElementById('peDiscountPanel');
    const discActive   = dp && dp.style.display !== 'none';
    const schk = document.getElementById('peDiscScheduleChk');
    const schedActive  = schk && schk.checked;

    return {
      scope: 'full',
      name:          document.getElementById('peName')?.value?.trim() || '',
      brand:         document.getElementById('peBrand')?.value?.trim() || '',
      category:      document.getElementById('peCat')?.value || '',
      subcategory:   document.getElementById('peSub')?.value || '',
      product_type:  ProductAttributes?.getProductTypeLabel?.(document.getElementById('peProductTypeInfo')?.value || '') || '',
      product_type_id: document.getElementById('peProductTypeInfo')?.value || '',
      attribute_group: document.getElementById('peAttrType')?.value || '',
      has_variants:  _hasVariants,
      size:          document.getElementById('peSize')?.value?.trim() || '',
      sku:           document.getElementById('peSku')?.value?.trim() || '',
      barcode:       document.getElementById('peBarcode')?.value?.trim() || '',
      price:         parseFloat(document.getElementById('pePrice')?.value) || 0,
      in_stock:      document.getElementById('peInStock')?.checked !== false,
      discount_price:  discActive ? (parseFloat(document.getElementById('peDiscountPrice')?.value)||null) : null,
      discount_from:   (discActive && schedActive) ? (document.getElementById('peDiscFrom')?.value||null) : null,
      discount_until:  (discActive && schedActive) ? (document.getElementById('peDiscUntil')?.value||null) : null,
      variants:      Variants.getAll(),
      option_groups: Variants.getOptionGroups(),
      images:        galData['product'] || [],
      image_alts:    galAlts['product'] || [],
      variant_images: Object.fromEntries(Object.entries(galData).filter(([k]) => k !== 'product')),
      description:     RichText.get('desc'),
      how_to_use:      RichText.get('usage'),
      key_ingredients: RichText.get('ingr'),
      full_ingredients: RichText.get('fullIngr'),
      attributes:    Attrs.getAll(),
      sources:       _sources,
      is_best_seller:       document.getElementById('peBestSeller')?.checked || false,
      is_pharmacist_choice: document.getElementById('pePharmChoice')?.checked || false,
      featured:             document.getElementById('peFeatured')?.checked || false,
      is_limited:           document.getElementById('peLimited')?.checked || false,
      is_new:               document.getElementById('peNew')?.checked || false,
      is_on_sale:           document.getElementById('peOnSale')?.checked || false,
      is_bundle:            document.getElementById('peBundle')?.checked || false,
      variant_group:        document.getElementById('peVariantGroup')?.value || '',
      return_url:           _cfg.returnUrl || '/admin/products',
    };
  }

  /* ── Variant summary ────────────────────────────────────────────────── */
  function _renderVariantSummary() {
    const list = document.getElementById('peVariantSummaryList');
    if (!list) return;
    const variants = Variants.getAll();
    if (!variants.length) { list.innerHTML = ''; return; }
    list.innerHTML = variants.slice(0,8).map(v => `
      <div class="pe-vsummary-row">
        <span class="pe-vsummary-name">${_escHtml(v.name||'')}</span>
        <span class="pe-vsummary-price">${v.price ? '€'+parseFloat(v.price).toFixed(2) : '—'}</span>
        <span class="pe-vsummary-stock ${v.in_stock!==false?'in':'out'}">${v.in_stock!==false?'Stok':'Pa stok'}</span>
      </div>
    `).join('');
  }

  /* ── Tab counts ─────────────────────────────────────────────────────── */
  function _updateTabCounts() {
    const vc  = Variants.getAll().length;
    const tb  = document.getElementById('tbVariantet');
    if (tb) { tb.textContent = vc; tb.hidden = vc === 0; }
    const vtc = document.getElementById('peVtCount');
    if (vtc) vtc.textContent = vc;
    const gc  = Gallery.getTotalCount();
    const gtb = document.getElementById('tbFotograife');
    if (gtb) { gtb.textContent = gc; gtb.hidden = gc === 0; }
  }

  /* ── Sources ────────────────────────────────────────────────────────── */
  function addSource() {
    _sources.push({url:'',label:''});
    if (!_sourcesOpen) toggleSources();
    _renderSources();
    requestAnimationFrame(() => document.querySelector('#peSourcesList .pe-source-row:last-child input')?.focus());
    onFieldChange();
  }
  function _renderSources() {
    const list = document.getElementById('peSourcesList');
    if (!list) return;
    list.innerHTML = _sources.map((s,i) => `
      <div class="pe-source-row">
        <input type="url" class="pe-input" aria-label="Adresa e burimit" placeholder="Adresa e burimit" value="${_escAtt(s.url||'')}"
               oninput="PEditor._setSource(${i},'url',this.value)">
        <input type="text" class="pe-input" aria-label="Emri i burimit" placeholder="Emri i burimit" value="${_escAtt(s.label||'')}"
               oninput="PEditor._setSource(${i},'label',this.value)">
        <button type="button" class="pe-source-delete" aria-label="Hiq burimin" onclick="PEditor._removeSource(${i})"><i class="fas fa-times"></i></button>
      </div>
    `).join('');
    const count = document.getElementById('peSourcesCount');
    if (count) count.textContent = _sources.length ? `(${_sources.length})` : '';
  }
  function _setSource(i,key,val) { _sources[i][key]=val; onFieldChange(); }
  function _removeSource(i) { _sources.splice(i,1); _renderSources(); onFieldChange(); }

  function _initRichText() { RichText._init(); }
  function _initGallery() { Gallery._init(); }
  function _initAttrs() {
    const ptSelect = document.getElementById('peAttrType');
    if (!ptSelect) return;
    _populateProductTypes(ptSelect);
    _resolveAttributeGroup();
  }
  function _initToastContainer() {
    if (!document.querySelector('.adm-toast-wrap')) {
      const wrap = document.createElement('div');
      wrap.className = 'adm-toast-wrap';
      document.body.appendChild(wrap);
    }
  }

  function _uuid() {
    return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, c => {
      const r = Math.random()*16|0;
      return (c==='x' ? r : (r&0x3|0x8)).toString(16);
    });
  }
  function _escHtml(s) {
    return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
  }
  function _escAtt(s) {
    return String(s).replace(/&/g,'&amp;').replace(/"/g,'&quot;').replace(/'/g,'&#39;');
  }

  /* ══════════════════════════════════════════════════════════════════════
     VARIANTS — combination-based multi-dimensional
  ══════════════════════════════════════════════════════════════════════ */
  const Variants = (() => {
    let _optionGroups = [];
    let _variants     = [];
    let _pendingRemoveId = null;

    const OPTION_TYPES = [
      {key:'Vëllimi',  units:['ml','L','fl oz']},
      {key:'Pesha',    units:['g','kg','oz','lb']},
      {key:'Sasia',    units:['copë','pack']},
      {key:'Ngjyra',   units:[]},
      {key:'Nuanca',   units:[]},
      {key:'Numri',    units:['EU','UK','US']},
      {key:'Madhësia', units:['XS','S','M','L','XL','XXL']},
      {key:'Shija',    units:[]},
      {key:'Aroma',    units:[]},
      {key:'Tjetër',   units:[]},
    ];

    function _init(ogs, vs) {
      _optionGroups = (ogs||[]).map(og => ({
        id: og.id||_uuid(), label: og.label||og.name||'', values: og.values||[], unit: og.unit||''
      }));
      _variants = (vs||[]).map(v => ({
        id: v.id||_uuid(), name: v.name||'',
        option_values: v.option_values||{},
        sku: v.sku||'', barcode: v.barcode||'',
        price: v.price!=null?v.price:'',
        discount_price: v.discount_price||'', discount_from: v.discount_from||'', discount_until: v.discount_until||'',
        in_stock: v.in_stock!==false, images: v.images||[]
      }));
      _renderAll();
    }

    function _getAllCombinations() {
      const groups = _optionGroups.filter(og => og.values.length > 0);
      if (!groups.length) return [];
      let result = [{}];
      for (const og of groups) {
        const next = [];
        for (const combo of result) for (const val of og.values) next.push({...combo,[og.label]:val});
        result = next;
      }
      return result;
    }

    function _comboKey(ov) {
      if (!ov || typeof ov !== 'object') return '';
      return Object.keys(ov).sort().map(k=>`${k}:${ov[k]}`).join('|');
    }

    function _comboName(ov) {
      if (!ov) return '';
      return Object.entries(ov).map(([k, v]) => {
        const og = _optionGroups.find(g => g.label === k);
        return og && og.unit ? `${v} ${og.unit}` : v;
      }).join(' / ');
    }

    function _syncCombinations(activeCombos) {
      const combos = activeCombos !== undefined ? activeCombos : _getAllCombinations();
      _variants = combos.map(combo => {
        const key = _comboKey(combo);
        const ex  = _variants.find(v => _comboKey(v.option_values) === key);
        return ex ? {...ex, option_values:combo, name:_comboName(combo)} : {
          id:_uuid(), name:_comboName(combo), option_values:combo,
          sku:'', barcode:'', price:'', discount_price:'', discount_from:'', discount_until:'',
          in_stock:true, images:[]
        };
      });
      _renderAll();
      onFieldChange();
    }

    function addInlineOption() {
      const usedKeys = new Set(_optionGroups.map(og=>og.label));
      const avail = OPTION_TYPES.filter(t=>!usedKeys.has(t.key));
      const defaultType = avail.length ? avail[0] : OPTION_TYPES[OPTION_TYPES.length-1];
      _optionGroups.push({id:_uuid(), label:defaultType.key, values:[], unit:defaultType.units?.[0]||''});
      _renderAll();
      onFieldChange();
      // Focus the add-value input for the new row
      setTimeout(()=>{
        const inputs=document.querySelectorAll('.pe-og-add-input');
        if (inputs.length) inputs[inputs.length-1].focus();
      },50);
    }

    function _addOptionGroup(label) {
      if (_optionGroups.some(og=>og.label===label)) return;
      _optionGroups.push({id:_uuid(),label,values:[],unit:''});
      _renderAll();
      onFieldChange();
    }

    function _changeOgType(ogId, newLabel) {
      const og = _optionGroups.find(o=>o.id===ogId);
      if (!og) return;
      og.label = newLabel;
      og.unit = OPTION_TYPES.find(type=>type.key===newLabel)?.units?.[0]||'';
      _syncCombinations();
    }

    function _setOgUnit(ogId, unit) {
      const og = _optionGroups.find(o=>o.id===ogId);
      if (!og) return;
      og.unit = unit;
      _syncCombinations();
    }

    function _removeOptionGroup(id) {
      _optionGroups = _optionGroups.filter(og=>og.id!==id);
      _syncCombinations();
    }

    function _addOgValue(ogId, value) {
      value = (value||'').trim();
      if (!value) return;
      const og = _optionGroups.find(o=>o.id===ogId);
      if (!og || og.values.includes(value)) return;
      og.values.push(value);
      _syncCombinations();
    }

    function _removeOgValue(ogId, value) {
      const og = _optionGroups.find(o=>o.id===ogId);
      if (!og) return;
      og.values = og.values.filter(v=>v!==value);
      _syncCombinations();
    }

    function _onCombinationCheck(cb) {
      const allCombos = _getAllCombinations();
      const groups    = _optionGroups.filter(og=>og.values.length>0);
      if (groups.length < 2) { _syncCombinations(allCombos); return; }

      const dim1 = groups[0], dim2 = groups[1];
      const activeCombos = [];

      document.querySelectorAll('.pe-combo-chk:checked').forEach(chkEl => {
        try {
          const base = JSON.parse(chkEl.dataset.combo.replace(/&quot;/g,'"'));
          allCombos.forEach(full => {
            if (Object.keys(base).every(k=>full[k]===base[k]) && !activeCombos.some(c=>_comboKey(c)===_comboKey(full))) {
              activeCombos.push(full);
            }
          });
        } catch(e) {}
      });

      _syncCombinations(activeCombos.length ? activeCombos : []);
    }

    function _renderAll() {
      _renderOptionGroups();
      _renderCombinationMatrix();
      _renderTable();
      _renderVariantSummary();
      Gallery._syncVariantPills();
      _updateTabCounts();
    }

    function _renderOptionGroups() {
      const wrap = document.getElementById('peOptionGroups');
      if (!wrap) return;
      if (!_optionGroups.length) { wrap.innerHTML=''; return; }

      const usedLabels = new Set(_optionGroups.map(og=>og.label));

      wrap.innerHTML = _optionGroups.map(og => {
        const typeOpts = OPTION_TYPES.map(t => {
          const disabled = t.key !== og.label && usedLabels.has(t.key) ? 'disabled' : '';
          return `<option value="${_escAtt(t.key)}" ${t.key===og.label?'selected':''} ${disabled}>${_escHtml(t.key)}</option>`;
        }).join('');

        const curType = OPTION_TYPES.find(t=>t.key===og.label);
        let unitHtml = '';
        if (curType && curType.units && curType.units.length) {
          const unitOpts = ['', ...curType.units].map(u=>`<option value="${_escAtt(u)}" ${u===og.unit?'selected':''}>${u||'—'}</option>`).join('');
          unitHtml = `<select class="pe-og-unit-select" onchange="PEditor.Variants._setOgUnit('${og.id}',this.value)">${unitOpts}</select>`;
        } else {
          unitHtml = `<input type="text" class="pe-og-add-input" style="width:100%" placeholder="Njësia" value="${_escAtt(og.unit||'')}" oninput="PEditor.Variants._setOgUnit('${og.id}',this.value)">`;
        }

        const chips = og.values.map(v=>`
          <span class="pe-og-chip">${_escHtml(v)}
            <button class="pe-og-chip-remove" onclick="PEditor.Variants._removeOgValue('${og.id}','${_escAtt(v)}')">×</button>
          </span>
        `).join('');

        return `
          <div class="pe-og-row" id="ogrow-${og.id}">
            <select class="pe-og-type-select" onchange="PEditor.Variants._changeOgType('${og.id}',this.value)">${typeOpts}</select>
            <div class="pe-og-chips-wrap">
              ${chips}
              <input type="text" class="pe-og-add-input" id="oginput-${og.id}" placeholder="Shto, Enter..."
                     onkeydown="if(event.key==='Enter'||event.key===','){PEditor.Variants._addOgValue('${og.id}',this.value);this.value='';event.preventDefault();}
                                if(event.key==='Backspace'&&!this.value&&${og.values.length}){PEditor.Variants._removeOgValue('${og.id}','${_escAtt(og.values[og.values.length-1]||'')}');event.preventDefault();}">
            </div>
            ${unitHtml}
            <button class="pe-og-delete-btn" onclick="PEditor.Variants._removeOptionGroup('${og.id}')" title="Hiq opsionin">
              <i class="fas fa-trash-alt"></i>
            </button>
          </div>
        `;
      }).join('');
    }

    function _renderCombinationMatrix() {
      const card   = document.getElementById('peCombinationCard');
      const matrix = document.getElementById('peCombinationMatrix');
      if (!card || !matrix) return;
      const groups = _optionGroups.filter(og=>og.values.length>0);
      if (groups.length < 2) { card.style.display='none'; return; }
      card.style.display='';
      const dim1=groups[0], dim2=groups[1], rest=groups.slice(2);
      let html = '<table class="pe-combo-matrix"><thead><tr><th></th>';
      dim2.values.forEach(v=>{html+=`<th>${_escHtml(v)}</th>`;});
      html += '</tr></thead><tbody>';
      dim1.values.forEach(v1=>{
        html+=`<tr><th>${_escHtml(v1)}</th>`;
        dim2.values.forEach(v2=>{
          const base={[dim1.label]:v1,[dim2.label]:v2};
          const baseKey=_comboKey(base);
          const isActive=_variants.some(v=>{
            const fk=_comboKey(Object.fromEntries(Object.entries(v.option_values||{}).filter(([k])=>k===dim1.label||k===dim2.label)));
            return fk===baseKey;
          });
          const dataCombo=JSON.stringify(base).replace(/"/g,'&quot;');
          html+=`<td class="pe-combo-cell"><input type="checkbox" class="pe-combo-chk" data-combo="${dataCombo}" ${isActive?'checked':''} onchange="PEditor.Variants._onCombinationCheck(this)"></td>`;
        });
        html+='</tr>';
      });
      html+='</tbody></table>';
      if (rest.length) html+=`<p class="pe-muted-text" style="margin-top:.5rem;font-size:12px">Dimensionet e tjera (${rest.map(g=>g.label).join(', ')}) kombinohen automatikisht.</p>`;
      matrix.innerHTML=html;
    }

    function _renderTable() {
      const tableCard=document.getElementById('peVariantTableCard');
      const tbody=document.getElementById('peVariantTableBody');
      const emptyEl=document.getElementById('peVtEmpty');
      const tableWrap=document.getElementById('peVtTableWrap');
      if (!tableCard) return;
      const hasOgs=_optionGroups.some(og=>og.values.length>0);
      tableCard.style.display=hasOgs?'':'none';
      if (!tbody) return;
      if (!_variants.length) {
        if (emptyEl) emptyEl.style.display='';
        if (tableWrap) tableWrap.style.display='none';
      } else {
        if (emptyEl) emptyEl.style.display='none';
        if (tableWrap) tableWrap.style.display='';
      }
      tbody.innerHTML=_variants.map((v,i)=>_renderRow(v,i)).join('');
      const vtc=document.getElementById('peVtCount');
      if (vtc) vtc.textContent=_variants.length;
    }

    function _renderRow(v, i) {
      const disc=parseFloat(v.discount_price)||0;
      const hasDisc=disc>0;
      const imgSrc=v.images&&v.images[0]?v.images[0]:'';
      const optDisplay=Object.entries(v.option_values||{}).map(([k,val])=>`${k}: ${val}`).join(', ');
      return `
        <tr id="vtr-${v.id}">
          <td class="col-drag"><span class="pe-vt-drag-handle">⠿</span></td>
          <td class="col-check"><input type="checkbox"></td>
          <td class="col-thumb">${imgSrc?`<img class="pe-vt-thumb" src="${_escAtt(imgSrc)}" alt="">`:`<div class="pe-vt-thumb-ph"><i class="fas fa-image"></i></div>`}</td>
          <td class="col-name">
            <div class="pe-vt-name">${_escHtml(v.name||'')}</div>
            ${optDisplay?`<div class="pe-vt-opts">${_escHtml(optDisplay)}</div>`:''}
          </td>
          <td class="col-sku"><input type="text" class="pe-vt-input" placeholder="SKU" value="${_escAtt(v.sku||'')}" oninput="PEditor.Variants._setField('${v.id}','sku',this.value)"></td>
          <td class="col-barcode"><input type="text" class="pe-vt-input" placeholder="Barcode" value="${_escAtt(v.barcode||'')}" oninput="PEditor.Variants._setField('${v.id}','barcode',this.value)"></td>
          <td class="col-price"><input type="number" class="pe-vt-input" placeholder="0.00" step="0.01" min="0" value="${_escAtt(v.price||'')}" oninput="PEditor.Variants._setField('${v.id}','price',this.value);PEditor.Variants._syncVtDiscPct('${v.id}')"></td>
          <td class="col-disc">
            <button class="pe-vt-disc-btn" onclick="PEditor.Variants.toggleDiscountRow('${v.id}')">
              ${hasDisc?`<span style="color:#c0392b">€${parseFloat(v.discount_price).toFixed(2)}</span>`:`<i class="fas fa-tag"></i>`}
            </button>
          </td>
          <td class="col-stock"><button class="pe-vt-stock ${v.in_stock!==false?'in':'out'}" onclick="PEditor.Variants.toggleStock('${v.id}')">${v.in_stock!==false?'Stok':'Pa stok'}</button></td>
          <td class="col-actions"><button class="pe-og-delete-btn" onclick="PEditor.Variants.confirmRemove('${v.id}','${_escAtt(v.name||'')}')"><i class="fas fa-trash-alt"></i></button></td>
        </tr>
        <tr class="pe-vt-disc-panel-row" id="vtdisc-${v.id}" style="display:none">
          <td colspan="10">
            <div class="pe-vt-disc-inner">
              <div class="pe-field">
                <label class="pe-label" style="font-size:12px">Çmimi me zbritje (€)</label>
                <input type="number" class="pe-vt-input" step="0.01" min="0" placeholder="0.00" value="${_escAtt(v.discount_price||'')}" id="vtdp-${v.id}"
                       oninput="PEditor.Variants._setField('${v.id}','discount_price',this.value);PEditor.Variants._syncVtDiscPct('${v.id}')">
              </div>
              <div class="pe-field">
                <label class="pe-label" style="font-size:12px">Zbritja %</label>
                <input type="number" class="pe-vt-input" step="1" min="1" max="99" placeholder="0" id="vtpct-${v.id}"
                       oninput="PEditor.Variants._calcVtFromPct('${v.id}',this.value)">
              </div>
              <div class="pe-field">
                <label class="pe-label" style="font-size:12px">Kohëzgjatja</label>
                <div style="display:flex;gap:.4rem">
                  <input type="date" class="pe-vt-input" value="${_escAtt(v.discount_from||'')}" oninput="PEditor.Variants._setField('${v.id}','discount_from',this.value)">
                  <input type="date" class="pe-vt-input" value="${_escAtt(v.discount_until||'')}" oninput="PEditor.Variants._setField('${v.id}','discount_until',this.value)">
                </div>
              </div>
              <button class="pe-remove-link" onclick="PEditor.Variants._clearDiscount('${v.id}')"><i class="fas fa-times"></i> Hiq</button>
            </div>
          </td>
        </tr>
      `;
    }

    function toggleDiscountRow(id) {
      const row=document.getElementById(`vtdisc-${id}`);
      if (!row) return;
      const show=row.style.display==='none';
      row.style.display=show?'':'none';
      document.getElementById(`vtr-${id}`)?.classList.toggle('vt-expanded',show);
      if (show) {
        const v=_variants.find(v=>v.id===id);
        if (v&&v.price) { const pct=_calcVtPct(v.price,v.discount_price); const el=document.getElementById(`vtpct-${id}`); if (el&&pct) el.value=pct; }
      }
    }

    function _syncVtDiscPct(id) {
      const v=_variants.find(v=>v.id===id);
      if (!v) return;
      const el=document.getElementById(`vtpct-${id}`);
      if (el) el.value=_calcVtPct(v.price,v.discount_price)||'';
    }

    function _calcVtFromPct(id,pct) {
      const v=_variants.find(v=>v.id===id);
      if (!v||!v.price) return;
      const disc=parseFloat(v.price)*(1-parseFloat(pct)/100);
      v.discount_price=disc>0?disc.toFixed(2):'';
      const el=document.getElementById(`vtdp-${id}`);
      if (el) el.value=v.discount_price;
      onFieldChange();
    }

    function _calcVtPct(price,discPrice) {
      const p=parseFloat(price)||0, d=parseFloat(discPrice)||0;
      return (p>0&&d>0)?Math.round((1-d/p)*100):'';
    }

    function _clearDiscount(id) {
      const v=_variants.find(v=>v.id===id);
      if (!v) return;
      v.discount_price=''; v.discount_from=''; v.discount_until='';
      toggleDiscountRow(id);
      _renderTable();
      onFieldChange();
    }

    function toggleStock(id) {
      const v=_variants.find(v=>v.id===id);
      if (!v) return;
      v.in_stock=!v.in_stock;
      const btn=document.querySelector(`#vtr-${id} .pe-vt-stock`);
      if (btn) { btn.className=`pe-vt-stock ${v.in_stock?'in':'out'}`; btn.textContent=v.in_stock?'Stok':'Pa stok'; }
      _renderVariantSummary();
      onFieldChange();
    }

    function _setField(id,key,val) {
      const v=_variants.find(v=>v.id===id);
      if (v) v[key]=val;
      if (key==='price'||key==='discount_price') _renderVariantSummary();
      onFieldChange();
    }

    function toggleSelectAll(cb) {
      document.querySelectorAll('#peVariantTableBody input[type="checkbox"]').forEach(c=>c.checked=cb.checked);
    }

    function confirmRemove(id,name) {
      _pendingRemoveId=id;
      const body=document.getElementById('modalVariantRemoveBody');
      if (body) body.textContent=`Hiq "${name}"? Të dhënat e variantit do të humbasin.`;
      Modals.open('modalVariantRemove');
    }

    function executeRemove() {
      if (!_pendingRemoveId) return;
      _variants=_variants.filter(v=>v.id!==_pendingRemoveId);
      _pendingRemoveId=null;
      Modals.close();
      _renderAll();
      onFieldChange();
    }

    function getAll() { return _variants; }
    function getOptionGroups() { return _optionGroups; }

    return {
      _init, addInlineOption, _addOptionGroup, _removeOptionGroup,
      _addOgValue, _removeOgValue, _onCombinationCheck,
      _changeOgType, _setOgUnit,
      toggleDiscountRow, _syncVtDiscPct, _calcVtFromPct, _clearDiscount,
      toggleStock, _setField, toggleSelectAll,
      confirmRemove, executeRemove, getAll, getOptionGroups,
    };
  })();

  /* ══════════════════════════════════════════════════════════════════════
     GALLERY
  ══════════════════════════════════════════════════════════════════════ */
  const Gallery = (() => {
    let _panels = {product:{urls:[],alts:[]}};
    let _activePanel = 'product';
    let _selectedIndex = -1;
    let _pendingRemovePanel = null;
    let _pendingRemoveIndex = -1;

    function _init() {
      _syncVariantPills();
      _renderGrid('product');
      _refreshDetail();
    }

    function _loadFromProduct() {
      if (!_product) return;
      _panels['product'] = {urls:[...(_product.images||[])], alts:[...(_product.image_alts||[])]};
      Object.entries(_product.variant_images||{}).forEach(([k,urls]) => {
        _panels[k]={urls:Array.isArray(urls)?[...urls]:[],alts:[]};
      });
      _syncVariantPills();
      _renderGrid('product');
      _updateGalleryActions(_panels['product'].urls.length);
      _updateTabCounts();
    }

    function _syncVariantPills() {
      const pills = document.getElementById('peGalleryFilterPills');
      if (!pills) return;
      const hasVars = _hasVariants && Variants.getAll().length > 0;
      const variantNames = Variants.getAll().map(v=>({key:v.id,label:v.name||v.id.slice(0,8)}));
      const totalCount = (_panels['product']?.urls||[]).length;
      const sharedCount = totalCount;

      const sharedPill = document.getElementById('gpill-shared');
      if (sharedPill) sharedPill.style.display = hasVars ? '' : 'none';
      const filterRow = document.getElementById('peGalleryFilterRow');
      if (filterRow) filterRow.hidden = !hasVars;

      const totalCountEl = document.getElementById('gpcount-product');
      if (totalCountEl) totalCountEl.textContent = totalCount > 0 ? totalCount : '';

      // Remove old variant pills (keep first two: Të gjitha + Të përbashkëta)
      pills.querySelectorAll('.pe-filter-pill[data-variant]').forEach(p=>p.remove());

      if (hasVars) {
        variantNames.forEach(vn=>{
          if (!_panels[vn.key]) _panels[vn.key]={urls:[],alts:[]};
          const vc = (_panels[vn.key]?.urls||[]).length;
          const btn = document.createElement('button');
          btn.className = `pe-filter-pill ${_activePanel===vn.key?'active':''}`;
          btn.dataset.panel = vn.key;
          btn.dataset.variant = '1';
          btn.innerHTML = `${_escHtml(vn.label)} <span class="pe-pill-count">${vc||''}</span>`;
          btn.onclick = () => { switchTab(vn.key, btn); };
          pills.appendChild(btn);
        });
      }
      _updateUploadLabel();
    }

    function _updateUploadLabel() {
      const label = document.getElementById('peUploadLabel');
      if (label) label.htmlFor = `fileInput-${_activePanel}`;
      if (!document.getElementById(`fileInput-${_activePanel}`)) {
        const inp = document.createElement('input');
        inp.type='file'; inp.accept='image/*'; inp.multiple=true;
        inp.id=`fileInput-${_activePanel}`; inp.style.display='none';
        inp.addEventListener('change',(e)=>onFileSelect(e,_activePanel));
        document.body.appendChild(inp);
      }
    }

    function switchTab(panelKey, pillBtn) {
      _activePanel = panelKey; _selectedIndex = -1;
      document.querySelectorAll('.pe-filter-pill').forEach(p=>p.classList.remove('active'));
      if (pillBtn) pillBtn.classList.add('active');
      else {
        const btn = document.querySelector(`.pe-filter-pill[data-panel="${panelKey}"]`);
        if (btn) btn.classList.add('active');
      }
      document.querySelectorAll('.pe-gpanel').forEach(p=>p.classList.remove('active'));
      let panel = document.getElementById(`gpanel-${panelKey}`);
      if (!panel) {
        panel = document.createElement('div');
        panel.className = 'pe-gpanel'; panel.id = `gpanel-${panelKey}`;
        document.getElementById('peGalleryPanels')?.appendChild(panel);
      }
      panel.classList.add('active');
      if (!_panels[panelKey]) _panels[panelKey] = {urls:[],alts:[]};
      _renderGrid(panelKey);
      _refreshDetail();
      _updateUploadLabel();
    }

    function _renderGrid(panelKey) {
      const panelEl = document.getElementById(`gpanel-${panelKey}`);
      if (!panelEl) return;
      const p = _panels[panelKey] || {urls:[],alts:[]};
      const isProduct = panelKey === 'product';

      // Main dropzone (product panel only)
      const dz = document.getElementById('peGalleryDropzone');
      if (dz) dz.style.display = (isProduct && !p.urls.length) ? '' : 'none';
      const headerUpload = document.getElementById('peUploadLabel');
      if (headerUpload) headerUpload.hidden = isProduct && !p.urls.length;

      let grid = document.getElementById(`gallery-${panelKey}`);
      if (!grid) {
        grid = document.createElement('div');
        grid.className = 'pe-gallery-grid'; grid.id = `gallery-${panelKey}`;
        panelEl.appendChild(grid);
      }

      if (!p.urls.length) {
        grid.style.display = 'none';
        if (!isProduct) {
          // Mini dropzone for empty variant panels — always show upload option
          panelEl.innerHTML = `
            <div class="pe-mini-dropzone"
                 ondragover="event.preventDefault();this.classList.add('dragover')"
                 ondragleave="this.classList.remove('dragover')"
                 ondrop="PEditor.Gallery.onDrop(event,'${panelKey}');this.classList.remove('dragover')">
              <i class="fas fa-cloud-upload-alt"></i>
              <span>Tërhiq foto ose</span>
              <label class="pe-add-link" style="cursor:pointer" for="fileInput-${panelKey}">kliko për të ngarkuar</label>
              <input type="file" id="fileInput-${panelKey}" accept="image/*" multiple style="display:none"
                     onchange="PEditor.Gallery.onFileSelect(event,'${panelKey}')">
            </div>
          `;
        }
        _updateGalleryActions(0);
        return;
      }

      if (!isProduct) {
        // Clear any mini dropzone if now has photos
        const miniDz = panelEl.querySelector('.pe-mini-dropzone');
        if (miniDz) miniDz.remove();
      }

      grid.style.display = '';
      grid.innerHTML = p.urls.map((url,i) => `
        <div class="pe-thumb ${_selectedIndex===i?'selected':''}" data-assignment="${_escAtt(isProduct ? 'Të gjitha variantet' : (Variants.getAll().find(v=>v.id===panelKey)?.name || 'Variant'))}" onclick="PEditor.Gallery.select(${i},'${panelKey}')">
          <img src="${_escAtt(url)}" alt="" loading="lazy">
          <span class="pe-thumb-num">${i+1}</span>
          ${i===0 ? '<span class="pe-thumb-main-badge">Kryesorja</span>' : ''}
        </div>
      `).join('');
      _updateGalleryActions(p.urls.length);
    }

    function _updateGalleryActions(count) {
      const bar = document.getElementById('peGalleryActions');
      const counter = document.getElementById('peGalleryCount');
      if (bar) bar.style.display = count > 0 ? '' : 'none';
      if (counter) counter.textContent = count > 0 ? `${count} foto` : '';
      _updateTabCounts();
      // Update pill count for current panel
      const countEl = document.getElementById(`gpcount-${_activePanel}`);
      if (countEl) countEl.textContent = count > 0 ? count : '';
    }

    function select(index,panelKey) {
      _activePanel=panelKey||_activePanel; _selectedIndex=index;
      _renderGrid(_activePanel); _refreshDetail();
    }

    function _refreshDetail() {
      const empty=document.getElementById('peDetailEmpty');
      const panel=document.getElementById('peDetailPanel');
      const card=document.getElementById('peGalleryDetailCard');
      const p=_panels[_activePanel];
      if (!p||_selectedIndex<0||_selectedIndex>=p.urls.length) {
        if (card) card.hidden=true;
        if (empty) empty.style.display=''; if (panel) panel.style.display='none'; return;
      }
      if (card) card.hidden=false;
      if (empty) empty.style.display='none'; if (panel) panel.style.display='';
      const img=document.getElementById('peDetailImg');
      if (img) img.src=p.urls[_selectedIndex];
      const altEl=document.getElementById('peDetailAlt');
      if (altEl) altEl.value=p.alts[_selectedIndex]||'';
      const metaEl=document.getElementById('peDetailMeta');
      if (metaEl) metaEl.textContent=`Foto ${_selectedIndex+1} nga ${p.urls.length}`;
      const setBtn=document.getElementById('peSetMainBtn');
      if (setBtn) setBtn.disabled=_selectedIndex===0;
    }

    function onAltChange(val) { const p=_panels[_activePanel]; if (p&&_selectedIndex>=0) { p.alts[_selectedIndex]=val; onFieldChange(); } }

    function setMainImage() {
      const p=_panels[_activePanel];
      if (!p||_selectedIndex<=0) return;
      p.urls.unshift(p.urls.splice(_selectedIndex,1)[0]);
      p.alts.unshift(p.alts.splice(_selectedIndex,1)[0]);
      _selectedIndex=0; _renderGrid(_activePanel); _refreshDetail(); onFieldChange();
    }

    function replaceImage() {
      const inp=document.createElement('input'); inp.type='file'; inp.accept='image/*';
      inp.onchange=(e)=>onFileSelect(e,_activePanel,true); inp.click();
    }

    function confirmRemove() {
      _pendingRemovePanel=_activePanel; _pendingRemoveIndex=_selectedIndex;
      const body=document.getElementById('modalGalleryRemoveBody');
      if (body) body.textContent=`Hiq foton ${_pendingRemoveIndex+1}?`;
      Modals.open('modalGalleryRemove');
    }

    function executeRemove() {
      const p=_panels[_pendingRemovePanel];
      if (p) { p.urls.splice(_pendingRemoveIndex,1); p.alts.splice(_pendingRemoveIndex,1); }
      _selectedIndex=-1; Modals.close();
      _renderGrid(_pendingRemovePanel); _refreshDetail(); onFieldChange(); _updateTabCounts();
    }

    function showUrlImport(panelKey) {
      if (panelKey) _activePanel = panelKey;
      const inp = document.getElementById('peUrlInput');
      if (inp) inp.value = '';
      Modals.open('modalUrlImport');
    }

    function executeUrlImport() {
      const url=document.getElementById('peUrlInput')?.value?.trim();
      if (!url) return;
      if (!_panels[_activePanel]) _panels[_activePanel]={urls:[],alts:[]};
      _panels[_activePanel].urls.push(url); _panels[_activePanel].alts.push('');
      _selectedIndex=_panels[_activePanel].urls.length-1;
      Modals.close(); _renderGrid(_activePanel); _refreshDetail(); onFieldChange(); _updateTabCounts();
    }

    function onDrop(event,panelKey) {
      event.preventDefault(); _activePanel=panelKey;
      Array.from(event.dataTransfer.files).filter(f=>f.type.startsWith('image/')).forEach(f=>_uploadFile(f,panelKey));
    }

    function onFileSelect(event,panelKey,replace) {
      _activePanel=panelKey;
      Array.from(event.target.files).forEach(f=>_uploadFile(f,panelKey,replace));
      event.target.value='';
    }

    function _uploadFile(file,panelKey,replace) {
      const prog=document.getElementById('progress-product');
      if (prog) prog.innerHTML=`<div class="pe-progress-bar"><div class="pe-progress-fill" id="progFill" style="width:0%"></div></div>`;
      const fd=new FormData(); fd.append('file',file);
      const xhr=new XMLHttpRequest();
      xhr.open('POST',_cfg.uploadUrl);
      xhr.setRequestHeader('X-CSRFToken',_cfg.csrfToken);
      xhr.upload.onprogress=e=>{if(e.lengthComputable){const pct=Math.round(e.loaded/e.total*100);const fill=document.getElementById('progFill');if(fill)fill.style.width=pct+'%';}};
      xhr.onload=()=>{
        if (prog) prog.innerHTML='';
        if (xhr.status===200) {
          try {
            const data=JSON.parse(xhr.responseText);
            if (data.url) {
              if (!_panels[panelKey]) _panels[panelKey]={urls:[],alts:[]};
              if (replace&&_selectedIndex>=0) _panels[panelKey].urls[_selectedIndex]=data.url;
              else { _panels[panelKey].urls.push(data.url); _panels[panelKey].alts.push(file.name.replace(/\.[^.]+$/,'')); _selectedIndex=_panels[panelKey].urls.length-1; }
              _renderGrid(panelKey); _refreshDetail(); onFieldChange(); _updateTabCounts();
            }
          } catch(e) {}
        } else { Toasts.show('Gabim gjatë ngarkimit.','error'); }
      };
      xhr.onerror=()=>{ if(prog)prog.innerHTML=''; Toasts.show('Gabim rrjeti.','error'); };
      xhr.send(fd);
    }

    function getAllData() { const out={}; Object.entries(_panels).forEach(([k,p])=>{out[k]=p.urls;}); return out; }
    function getAllAlts() { const out={}; Object.entries(_panels).forEach(([k,p])=>{out[k]=p.alts;}); return out; }
    function getTotalCount() { return Object.values(_panels).reduce((s,p)=>s+(p.urls||[]).length,0); }

    return {
      _init, _loadFromProduct, _syncVariantPills, switchTab,
      select, onAltChange, setMainImage, replaceImage, confirmRemove, executeRemove,
      showUrlImport, executeUrlImport, onDrop, onFileSelect, getAllData, getAllAlts, getTotalCount,
    };
  })();

  /* ══════════════════════════════════════════════════════════════════════
     RICH TEXT (Quill)
  ══════════════════════════════════════════════════════════════════════ */
  const RichText = (() => {
    const TOOLBAR = [
      ['bold','italic','underline'],
      [{list:'bullet'},{list:'ordered'}],
      ['link'],
      ['undo','redo'],
      ['clean'],
    ];

    function _init() {
      _quills['desc']  = _mkQuill('qDesc','peDesc');
      _quills['usage'] = _mkQuill('qUsage','peUsage');
      _quills['ingr']  = _mkQuill('qIngr','peIngr');
      _quills['fullIngr'] = _mkQuill('qFullIngr','peFullIngr');
    }

    function _mkQuill(cid,tid) {
      const container=document.getElementById(cid);
      if (!container||!window.Quill) return null;
      const ta=document.getElementById(tid);
      const q=new Quill(`#${cid}`,{
        theme:'snow',
        placeholder: cid === 'qFullIngr'
          ? 'Vendosni listën e plotë të përbërësve sipas paketimit ose prodhuesit.'
          : 'Shkruaj këtu…',
        modules:{
          toolbar:{
            container:TOOLBAR,
            handlers:{
              undo:function(){this.quill.history.undo();},
              redo:function(){this.quill.history.redo();},
            },
          },
          history:{delay:700,maxStack:100,userOnly:true},
          clipboard:{matchVisual:false},
        },
      });
      const toolbarEl=container.previousElementSibling?.classList.contains('ql-toolbar')
        ? container.previousElementSibling
        : container.parentElement?.querySelector('.ql-toolbar');
      const titles={bold:'Trashë',italic:'Pjerrët',underline:'Nënvizuar',link:'Shto lidhje',clean:'Pastro formatimin',undo:'Zhbëj',redo:'Ribëj'};
      Object.entries(titles).forEach(([name,title])=>toolbarEl?.querySelector(`.ql-${name}`)?.setAttribute('title',title));
      toolbarEl?.querySelector('.ql-list[value="bullet"]')?.setAttribute('title','Listë me pika');
      toolbarEl?.querySelector('.ql-list[value="ordered"]')?.setAttribute('title','Listë e numëruar');
      Object.entries(titles).forEach(([name,title])=>toolbarEl?.querySelector(`.ql-${name}`)?.setAttribute('aria-label',title));
      toolbarEl?.querySelector('.ql-list[value="bullet"]')?.setAttribute('aria-label','Listë me pika');
      toolbarEl?.querySelector('.ql-list[value="ordered"]')?.setAttribute('aria-label','Listë e numëruar');
      const undo=toolbarEl?.querySelector('.ql-undo');
      const redo=toolbarEl?.querySelector('.ql-redo');
      if (undo) { undo.innerHTML='<i class="fas fa-undo" aria-hidden="true"></i>'; undo.setAttribute('aria-label','Zhbëj'); }
      if (redo) { redo.innerHTML='<i class="fas fa-redo" aria-hidden="true"></i>'; redo.setAttribute('aria-label','Ribëj'); }
      const counter=document.createElement('div');
      counter.className='pe-editor-counter';
      container.appendChild(counter);
      const updateCounter=()=>{
        const text=q.getText().trim();
        const words=text ? text.split(/\s+/).length : 0;
        counter.textContent=`${words} fjalë · ${text.length} karaktere`;
      };
      if (ta?.value) { try { q.clipboard.dangerouslyPasteHTML(ta.value); } catch(e) {} }
      updateCounter();
      q.on('text-change',()=>{ updateCounter(); _updateContentPreview(); onFieldChange(); });
      return q;
    }

    function get(key) {
      const q=_quills[key];
      if (!q) {
        const idMap={desc:'peDesc',usage:'peUsage',ingr:'peIngr',fullIngr:'peFullIngr'};
        return document.getElementById(idMap[key])?.value||'';
      }
      const c=q.root.innerHTML;
      return c==='<p><br></p>'?'':c;
    }

    function _updateContentPreview() {
      const map={desc:'prevDescBody',usage:'prevUsageBody',ingr:'prevIngrBody',fullIngr:'prevFullIngrBody'};
      const labels={desc:'Nuk ka përshkrim.',usage:'Nuk ka të dhëna.',ingr:'Nuk ka të dhëna.',fullIngr:'Nuk ka listë të plotë.'};
      Object.entries(map).forEach(([k,id])=>{
        const el=document.getElementById(id);
        if (el) el.innerHTML=get(k)||`<em style="color:#aaa">${labels[k]}</em>`;
      });
      const imgEl=document.getElementById('peContentPreviewImg');
      const ph   =document.getElementById('peContentPreviewImgPh');
      const first=(Gallery.getAllData()['product']||[])[0];
      if (first) { if (imgEl){imgEl.src=first;imgEl.style.display='';} if (ph) ph.style.display='none'; }
      else       { if (imgEl) imgEl.style.display='none'; if (ph) ph.style.display=''; }
    }

    return {_init,get,_updateContentPreview};
  })();

  /* ══════════════════════════════════════════════════════════════════════
     ACCESSIBLE SELECTS
  ══════════════════════════════════════════════════════════════════════ */
  const SelectControl = (() => {
    let active=null;

    function init() {
      enhanceAll(document);
      new MutationObserver(records=>records.forEach(record=>record.addedNodes.forEach(node=>{
        if (node.nodeType===1) enhanceAll(node);
      }))).observe(document.getElementById('peWrap')||document.body,{childList:true,subtree:true});
      document.addEventListener('pointerdown',e=>{if(active&&!active.contains(e.target))close();});
    }

    function enhanceAll(root) {
      const selects=[];
      if(root.matches?.('select.pe-select,select.pe-og-type-select,select.pe-og-unit-select'))selects.push(root);
      root.querySelectorAll?.('select.pe-select,select.pe-og-type-select,select.pe-og-unit-select').forEach(select=>selects.push(select));
      selects.forEach(enhance);
    }

    function enhance(select) {
      if(select.dataset.peSelectEnhanced)return;
      select.dataset.peSelectEnhanced='1'; select.classList.add('pe-native-select');
      const wrap=document.createElement('div'); wrap.className='pe-select-control';
      const button=document.createElement('button'); button.type='button'; button.className='pe-select-trigger';
      button.setAttribute('role','combobox'); button.setAttribute('aria-haspopup','listbox'); button.setAttribute('aria-expanded','false');
      const panel=document.createElement('div'); panel.className='pe-select-panel'; panel.hidden=true;
      select.parentNode.insertBefore(wrap,select); wrap.append(select,button,panel);
      if(select.id){button.id=`${select.id}-trigger`;document.querySelector(`label[for="${select.id}"]`)?.setAttribute('for',button.id);}

      const updateButton=()=>{
        const opt=select.options[select.selectedIndex];
        button.innerHTML=`<span>${_escHtml(opt?.textContent||'Zgjidh')}</span><i class="fas fa-chevron-down"></i>`;
        button.disabled=select.disabled;
      };
      const render=(query='')=>{
        const options=Array.from(select.options);
        const filtered=options.filter(opt=>!query||opt.textContent.toLowerCase().includes(query.toLowerCase()));
        panel.innerHTML=(options.length>6?`<div class="pe-select-search"><i class="fas fa-search"></i><input type="search" placeholder="Kërko…" aria-label="Kërko opsionin" value="${_escAtt(query)}"></div>`:'')+
          `<div class="pe-select-options" role="listbox">${filtered.map((opt,index)=>`<button type="button" role="option" class="pe-select-option ${opt.selected?'selected':''}" aria-selected="${opt.selected}" data-value="${_escAtt(opt.value)}" ${opt.disabled?'disabled':''}><span>${_escHtml(opt.textContent)}</span>${opt.selected?'<i class="fas fa-check"></i>':''}</button>`).join('')||'<div class="pe-select-empty">Nuk u gjet asnjë opsion</div>'}</div>`;
        const search=panel.querySelector('input');
        if(search){search.addEventListener('input',()=>render(search.value));requestAnimationFrame(()=>{search.focus();search.setSelectionRange(query.length,query.length);});}
      };
      const open=()=>{
        if(active&&active!==wrap)close(); active=wrap; render(); panel.hidden=false; button.setAttribute('aria-expanded','true');
        const rect=wrap.getBoundingClientRect(); wrap.classList.toggle('drop-up',innerHeight-rect.bottom<280&&rect.top>280);
        panel.querySelector('.pe-select-option.selected:not(:disabled),.pe-select-option:not(:disabled)')?.focus();
      };
      button.addEventListener('click',()=>panel.hidden?open():close());
      button.addEventListener('keydown',e=>{if(['ArrowDown','ArrowUp','Enter',' '].includes(e.key)){e.preventDefault();open();}});
      panel.addEventListener('click',e=>{
        const option=e.target.closest('.pe-select-option'); if(!option||option.disabled)return;
        select.value=option.dataset.value; select.dispatchEvent(new Event('change',{bubbles:true})); updateButton(); close(); button.focus();
      });
      panel.addEventListener('keydown',e=>{
        if(e.key==='Escape'){e.preventDefault();close();button.focus();return;}
        if(!['ArrowDown','ArrowUp','Home','End','Enter',' '].includes(e.key))return;
        const options=Array.from(panel.querySelectorAll('.pe-select-option:not(:disabled)'));
        const index=options.indexOf(document.activeElement);
        if(e.key==='Enter'||e.key===' '){document.activeElement?.click();return;}
        e.preventDefault();
        const next=e.key==='Home'?0:e.key==='End'?options.length-1:e.key==='ArrowDown'?Math.min(index+1,options.length-1):Math.max(index-1,0);
        options[next]?.focus();
      });
      select._peSelectRefresh=()=>{updateButton();if(!panel.hidden)render();};
      select.addEventListener('change',updateButton);
      new MutationObserver(()=>select._peSelectRefresh()).observe(select,{childList:true,subtree:true,attributes:true,attributeFilter:['selected','disabled']});
      updateButton();
    }

    function refresh(select){select?._peSelectRefresh?.();}
    function close(){if(active){active.querySelector('.pe-select-panel').hidden=true;active.querySelector('.pe-select-trigger').setAttribute('aria-expanded','false');active.classList.remove('drop-up');}active=null;}
    return {init,enhanceAll,refresh,close};
  })();

  /* ══════════════════════════════════════════════════════════════════════
     DATE PICKER — Albanian display, ISO persistence
  ══════════════════════════════════════════════════════════════════════ */
  const DatePicker = (() => {
    const MONTHS=['janar','shkurt','mars','prill','maj','qershor','korrik','gusht','shtator','tetor','nëntor','dhjetor'];
    const DAYS=['Hë','Ma','Më','En','Pr','Sh','Di'];
    let openWrap=null;

    const isoDate=d=>`${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`;
    const parseIso=value=>{
      const m=String(value||'').slice(0,10).match(/^(\d{4})-(\d{2})-(\d{2})$/);
      if (!m) return null;
      const d=new Date(+m[1],+m[2]-1,+m[3]);
      return d.getFullYear()===+m[1]&&d.getMonth()===+m[2]-1&&d.getDate()===+m[3]?d:null;
    };
    const display=d=>d?`${String(d.getDate()).padStart(2,'0')}.${String(d.getMonth()+1).padStart(2,'0')}.${d.getFullYear()}`:'';
    const parseDisplay=value=>{
      const m=String(value||'').trim().match(/^(\d{1,2})\.(\d{1,2})\.(\d{4})$/);
      return m?parseIso(`${m[3]}-${String(m[2]).padStart(2,'0')}-${String(m[1]).padStart(2,'0')}`):null;
    };

    function init() {
      enhanceAll(document);
      new MutationObserver(records=>records.forEach(record=>record.addedNodes.forEach(node=>{
        if (node.nodeType===1) enhanceAll(node);
      }))).observe(document.getElementById('peWrap')||document.body,{childList:true,subtree:true});
      document.addEventListener('pointerdown',e=>{
        if (openWrap&&!openWrap.contains(e.target)) close();
      });
    }

    function enhanceAll(root) {
      const inputs=[];
      if (root.matches?.('input[type="date"]')) inputs.push(root);
      root.querySelectorAll?.('input[type="date"]').forEach(input=>inputs.push(input));
      inputs.forEach(enhance);
    }

    function enhance(input) {
      if (input.dataset.peDateEnhanced) return;
      input.dataset.peDateEnhanced='1';
      input.value=String(input.value||'').slice(0,10);
      const wrap=document.createElement('div'); wrap.className='pe-date-wrap';
      const visible=document.createElement('input');
      visible.type='text'; visible.className=(input.className||'pe-input')+' pe-date-input';
      visible.placeholder='DD.MM.YYYY'; visible.inputMode='numeric'; visible.autocomplete='off';
      visible.value=display(parseIso(input.value)); visible.setAttribute('aria-label','Data');
      if (input.id) {
        visible.id=`${input.id}-display`;
        document.querySelector(`label[for="${input.id}"]`)?.setAttribute('for',visible.id);
      }
      const toggle=document.createElement('button'); toggle.type='button'; toggle.className='pe-date-toggle';
      toggle.innerHTML='<i class="far fa-calendar-alt"></i>'; toggle.title='Hap kalendarin'; toggle.setAttribute('aria-label','Hap kalendarin');
      const calendar=document.createElement('div'); calendar.className='pe-calendar'; calendar.hidden=true;
      wrap.append(visible,toggle,calendar); input.parentNode.insertBefore(wrap,input); wrap.appendChild(input); input.type='hidden';
      let view=parseIso(input.value)||new Date(); view=new Date(view.getFullYear(),view.getMonth(),1);

      const commit=date=>{
        const value=date?isoDate(date):'';
        input.value=value; visible.value=display(date);
        input.dispatchEvent(new Event('input',{bubbles:true})); input.dispatchEvent(new Event('change',{bubbles:true}));
        if (input.id==='peDiscFrom') {
          const end=document.getElementById('peDiscUntil');
          if (end) end.min=value;
        }
        close();
      };
      const render=()=>{
        const selected=parseIso(input.value), today=new Date();
        const first=new Date(view.getFullYear(),view.getMonth(),1);
        const mondayOffset=(first.getDay()+6)%7;
        const start=new Date(first); start.setDate(first.getDate()-mondayOffset);
        let cells='';
        DAYS.forEach(day=>cells+=`<span class="pe-calendar-weekday">${day}</span>`);
        for(let i=0;i<42;i++){
          const d=new Date(start); d.setDate(start.getDate()+i);
          const iso=isoDate(d);
          const min=input.min||'', max=input.max||'';
          const disabled=(min&&iso<min)||(max&&iso>max);
          const cls=['pe-calendar-day',d.getMonth()!==view.getMonth()?'outside':'',iso===isoDate(today)?'today':'',selected&&iso===isoDate(selected)?'selected':''].filter(Boolean).join(' ');
          cells+=`<button type="button" class="${cls}" data-date="${iso}" ${disabled?'disabled':''}>${d.getDate()}</button>`;
        }
        calendar.innerHTML=`<div class="pe-calendar-head">
          <button type="button" class="pe-calendar-nav" data-move="-1" aria-label="Muaji i mëparshëm"><i class="fas fa-chevron-left"></i></button>
          <span class="pe-calendar-title">${MONTHS[view.getMonth()]} ${view.getFullYear()}</span>
          <button type="button" class="pe-calendar-nav" data-move="1" aria-label="Muaji tjetër"><i class="fas fa-chevron-right"></i></button>
        </div><div class="pe-calendar-grid">${cells}</div>
        <div class="pe-calendar-actions"><button type="button" class="pe-calendar-action" data-action="today">Sot</button><button type="button" class="pe-calendar-action" data-action="clear">Pastro</button></div>`;
      };
      const open=()=>{
        if(openWrap&&openWrap!==wrap) close();
        openWrap=wrap; render(); calendar.hidden=false;
        const rect=wrap.getBoundingClientRect();
        if(innerWidth>700){
          calendar.classList.add('viewport');
          const height=calendar.offsetHeight;
          const opensUp=innerHeight-rect.bottom<height+12&&rect.top>height+12;
          calendar.style.left=`${Math.max(12,Math.min(rect.left,innerWidth-calendar.offsetWidth-12))}px`;
          calendar.style.top=`${opensUp?Math.max(12,rect.top-height-6):Math.min(innerHeight-height-12,rect.bottom+6)}px`;
        }
      };
      toggle.addEventListener('click',()=>calendar.hidden?open():close());
      visible.addEventListener('keydown',e=>{ if(e.key==='Escape') close(); if(e.key==='ArrowDown'&&e.altKey){e.preventDefault();open();} });
      visible.addEventListener('blur',()=>{
        if(!visible.value.trim()) { if(input.value) commit(null); return; }
        const parsed=parseDisplay(visible.value);
        if(parsed) commit(parsed); else { visible.setCustomValidity('Përdorni formatin DD.MM.YYYY'); visible.reportValidity(); }
      });
      visible.addEventListener('input',()=>visible.setCustomValidity(''));
      calendar.addEventListener('click',e=>{
        const btn=e.target.closest('button'); if(!btn) return;
        if(btn.dataset.move){view.setMonth(view.getMonth()+Number(btn.dataset.move));render();}
        else if(btn.dataset.date) commit(parseIso(btn.dataset.date));
        else if(btn.dataset.action==='today') commit(new Date());
        else if(btn.dataset.action==='clear') commit(null);
      });
    }

    function close(){
      if(openWrap){
        const cal=openWrap.querySelector('.pe-calendar');
        if(cal){cal.hidden=true;cal.classList.remove('viewport');cal.style.left='';cal.style.top='';}
      }
      openWrap=null;
    }
    return {init,enhanceAll,close};
  })();

  /* ══════════════════════════════════════════════════════════════════════
     ATTRIBUTES
  ══════════════════════════════════════════════════════════════════════ */
  const Attrs = (() => {
    let _values = {};
    let _hydrated = false;

    function _render() {
      const container = document.getElementById('peAttrsFields');
      if (!container) return;
      const groupSelect = document.getElementById('peAttrType');
      const selectedType = document.getElementById('peProductTypeInfo')?.value;
      const pt = selectedType || groupSelect?.value;
      if (!pt) {
        container.innerHTML = `<div class="pe-attrs-empty">
          <i class="fas fa-sliders-h"></i>
          <span>Zgjidh kategorinë e produktit për të shfaqur karakteristikat përkatëse.</span>
          <button type="button" class="pe-btn-secondary pe-btn-sm" onclick="PEditor.focusCategory()">Zgjidh kategorinë</button>
        </div>`;
        _renderFiltersSidebar(); return;
      }
      let attrs = [];
      if (typeof ProductAttributes !== 'undefined') {
        if (ProductAttributes.getAttributesFlat) {
          attrs = ProductAttributes.getAttributesFlat(pt);
        } else if (ProductAttributes.getAttributesForType) {
          const schema = ProductAttributes.getAttributesForType(pt);
          attrs = Array.isArray(schema) ? schema : [...(schema.primary||[]), ...(schema.additional||[])];
        }
      }
      if (!attrs || !attrs.length) attrs = _fallbackAttrs(pt);
      if (!_hydrated && _product?.attributes) {
        Object.assign(_values, _product.attributes);
        _hydrated = true;
      }
      container.innerHTML = attrs.map(a => `
        <div class="pe-attr-row">
          <div class="pe-attr-label">${_escHtml(a.label)}</div>
          <div class="pe-attr-ctrl">${_renderAttrField(a)}</div>
        </div>
      `).join('');
      _renderFiltersSidebar();
    }

    function _renderAttrField(a) {
      const val=_values[a.key];
      if (a.type==='multiselect') {
        const special = a.unknownAllowed || a.unknown_allowed
          ? `<button type="button" class="pe-chip ${val==='unknown'?'selected':''}" onclick="PEditor.Attrs._setSpecial('${_escAtt(a.key)}','unknown')">E panjohur</button>` : '';
        const na = a.notApplicableAllowed || a.not_applicable_allowed
          ? `<button type="button" class="pe-chip ${val==='not_applicable'?'selected':''}" onclick="PEditor.Attrs._setSpecial('${_escAtt(a.key)}','not_applicable')">Nuk aplikohet</button>` : '';
        return `<div class="pe-chip-wrap">${special}${na}${(a.options||[]).map(option=>{
          const opt=typeof option==='object' ? option.value : option;
          const label=typeof option==='object' ? option.label : option;
          const sel=Array.isArray(val)?val.includes(opt):val===opt;
          return `<button type="button" class="pe-chip ${sel?'selected':''}" aria-pressed="${sel?'true':'false'}" onclick="PEditor.Attrs._toggleChip('${_escAtt(a.key)}','${_escAtt(opt)}',this)">${_escHtml(label)}</button>`;
        }).join('')}</div>`;
      }
      if (a.type==='select') {
        return `<select class="pe-select" onchange="PEditor.Attrs._set('${_escAtt(a.key)}',this.value)">
          <option value="unknown" ${(!val||val==='unknown')?'selected':''}>E panjohur</option>
          <option value="not_applicable" ${val==='not_applicable'?'selected':''}>Nuk aplikohet</option>
          ${(a.options||[]).map(option=>{
            const value=typeof option==='object' ? option.value : option;
            const label=typeof option==='object' ? option.label : option;
            return `<option value="${_escAtt(value)}" ${val===value?'selected':''}>${_escHtml(label)}</option>`;
          }).join('')}
        </select>`;
      }
      if (a.type==='boolean'||a.type==='tristate') {
        const opts = a.key==='parfume'
          ? [{label:'E panjohur',val:'unknown'},{label:'Nuk aplikohet',val:'not_applicable'},{label:'Me parfum',val:'yes'},{label:'Pa parfum',val:'no'}]
          : [{label:'E panjohur',val:'unknown'},{label:'Nuk aplikohet',val:'not_applicable'},{label:'Po',val:'yes'},{label:'Jo',val:'no'}];
        return `<div class="pe-tristate-wrap">${opts.map(o=>{
          const sel=(val===o.val)||(!val&&o.val==='unknown');
          return `<button class="pe-tristate-btn ${sel?'selected':''}" onclick="PEditor.Attrs._setTristate('${_escAtt(a.key)}','${o.val}',this)">${o.label}</button>`;
        }).join('')}</div>`;
      }
      if (a.type==='number') {
        return `${_specialValueControls(a,val)}<input type="number" class="pe-input" style="max-width:120px" value="${_escAtt(['unknown','not_applicable'].includes(val)?'':val||'')}" placeholder="${_escAtt(a.placeholder||'')}" oninput="PEditor.Attrs._set('${_escAtt(a.key)}',this.value)">`;
      }
      if (a.type==='number_with_unit') {
        const structured=val && typeof val==='object' && !Array.isArray(val);
        const amount=structured ? val.amount : '';
        const unit=structured ? val.unit : '';
        const legacy=(typeof val==='string' && !['unknown','not_applicable'].includes(val)) ? val : '';
        return `${_specialValueControls(a,val)}
          <div class="pe-measurement" data-measurement="${_escAtt(a.key)}">
            <input type="number" inputmode="decimal" step="any" min="${_escAtt(a.min ?? 0)}"
              class="pe-input pe-measurement-amount" value="${_escAtt(amount)}"
              aria-label="${_escAtt(a.label)} — sasia" placeholder="0"
              oninput="PEditor.Attrs._setMeasurement('${_escAtt(a.key)}',this.closest('.pe-measurement'))">
            <select class="pe-select pe-measurement-unit" aria-label="${_escAtt(a.label)} — njësia"
              onchange="PEditor.Attrs._setMeasurement('${_escAtt(a.key)}',this.closest('.pe-measurement'))">
              <option value="">Njësia</option>
              ${(a.units||[]).map(u=>`<option value="${_escAtt(u)}" ${unit===u?'selected':''}>${_escHtml(u)}</option>`).join('')}
            </select>
          </div>
          <div class="pe-field-message" data-measurement-message="${_escAtt(a.key)}" ${legacy?'':'hidden'}>
            ${legacy ? `Vlerë ekzistuese: ${_escHtml(legacy)}. Plotësoni sasinë dhe njësinë vetëm nëse dëshironi ta standardizoni.` : ''}
          </div>`;
      }
      return `${_specialValueControls(a,val)}<input type="text" class="pe-input" value="${_escAtt(['unknown','not_applicable'].includes(val)?'':val||'')}" placeholder="${_escAtt(a.placeholder||'')}" oninput="PEditor.Attrs._set('${_escAtt(a.key)}',this.value)">`;
    }

    function _specialValueControls(a,val) {
      return `<div class="pe-chip-wrap" style="margin-bottom:6px">
        <button type="button" class="pe-chip ${val==='unknown'?'selected':''}" onclick="PEditor.Attrs._setSpecial('${_escAtt(a.key)}','unknown')">E panjohur</button>
        <button type="button" class="pe-chip ${val==='not_applicable'?'selected':''}" onclick="PEditor.Attrs._setSpecial('${_escAtt(a.key)}','not_applicable')">Nuk aplikohet</button>
      </div>`;
    }

    function _fallbackAttrs() { return []; }

    function _set(key,val) { _values[key]=val; _renderFiltersSidebar(); onFieldChange(); }

    function _setSpecial(key,val) {
      _values[key]=val;
      _render();
      onFieldChange();
    }

    function _setMeasurement(key,wrap) {
      const amountEl=wrap?.querySelector('.pe-measurement-amount');
      const unitEl=wrap?.querySelector('.pe-measurement-unit');
      const message=wrap?.nextElementSibling;
      const raw=amountEl?.value?.trim() || '';
      const unit=unitEl?.value || '';
      if (!raw && !unit) {
        delete _values[key];
        if (message) { message.hidden=true; message.textContent=''; }
      } else if (!raw || !unit || !Number.isFinite(Number(raw))) {
        if (message) {
          message.hidden=false;
          message.textContent='Plotësoni një sasi numerike dhe zgjidhni njësinë.';
        }
        _values[key]={amount:raw,unit};
      } else {
        _values[key]={amount:Number(raw),unit};
        if (message) { message.hidden=true; message.textContent=''; }
      }
      _renderFiltersSidebar(); onFieldChange();
    }

    function _toggleChip(key,opt,el) {
      if (!Array.isArray(_values[key])) _values[key]=[];
      const idx=_values[key].indexOf(opt);
      if (idx>=0) { _values[key].splice(idx,1); el.classList.remove('selected'); }
      else        { _values[key].push(opt);       el.classList.add('selected'); }
      el.setAttribute('aria-pressed', String(_values[key].includes(opt)));
      _renderFiltersSidebar(); onFieldChange();
    }

    function _setTristate(key,val,btn) {
      _values[key]=val;
      btn.closest('.pe-tristate-wrap').querySelectorAll('.pe-tristate-btn').forEach(b=>b.classList.remove('selected'));
      btn.classList.add('selected');
      _renderFiltersSidebar(); onFieldChange();
    }

    function _renderFiltersSidebar() {
      const content = document.getElementById('peFiltersContent');
      if (!content) return;
      const groupSelect = document.getElementById('peAttrType');
      const selectedType = document.getElementById('peProductTypeInfo')?.value;
      const pt = selectedType || groupSelect?.value;
      let attrs = [];
      if (pt) {
        if (typeof ProductAttributes !== 'undefined') {
          if (ProductAttributes.getAttributesFlat) {
            attrs = ProductAttributes.getAttributesFlat(pt);
          } else if (ProductAttributes.getAttributesForType) {
            const schema = ProductAttributes.getAttributesForType(pt);
            attrs = Array.isArray(schema) ? schema : [...(schema.primary||[]), ...(schema.additional||[])];
          }
        }
        if (!attrs.length) attrs = _fallbackAttrs(pt);
      }
      const filled=attrs.filter(a=>{
        const v=_values[a.key];
        return v!==undefined&&v!==''&&v!=='unknown'&&!(Array.isArray(v)&&!v.length);
      });
      if (!filled.length) {
        document.getElementById('peFiltersSidebar')?.setAttribute('hidden','');
        content.innerHTML=''; return;
      }
      document.getElementById('peFiltersSidebar')?.removeAttribute('hidden');
      content.innerHTML=filled.map(a=>{
        const v=_values[a.key];
        const display=Array.isArray(v)?v.join(', '):
          (v && typeof v==='object' && 'amount' in v ? `${v.amount} ${v.unit||''}`.trim() : v);
        return `<div class="pe-filter-sidebar-item">
          <span class="pe-filter-sidebar-label">${_escHtml(a.label)}</span>
          <span class="pe-filter-sidebar-val">${_escHtml(String(display))}</span>
        </div>`;
      }).join('');
    }

    function getAll() { return {..._values}; }

    return {_render,_set,_setSpecial,_setMeasurement,_toggleChip,_setTristate,_renderFiltersSidebar,getAll};
  })();

  /* ══════════════════════════════════════════════════════════════════════
     MODALS
  ══════════════════════════════════════════════════════════════════════ */
  const Modals = (() => {
    function open(id) {
      document.getElementById('peModalOverlay')?.classList.add('open');
      document.querySelectorAll('.pe-modal').forEach(m=>m.hidden=true);
      const m=document.getElementById(id); if (m) m.hidden=false;
    }
    function close() {
      document.getElementById('peModalOverlay')?.classList.remove('open');
      document.querySelectorAll('.pe-modal').forEach(m=>m.hidden=true);
    }
    function closeOnBackdrop(e) { if (e.target===document.getElementById('peModalOverlay')) close(); }
    return {open,close,closeOnBackdrop};
  })();

  /* ══════════════════════════════════════════════════════════════════════
     TOASTS
  ══════════════════════════════════════════════════════════════════════ */
  const Toasts = (() => {
    function show(msg,type='info') {
      let wrap=document.querySelector('.adm-toast-wrap');
      if (!wrap) { wrap=document.createElement('div'); wrap.className='adm-toast-wrap'; document.body.appendChild(wrap); }
      const t=document.createElement('div');
      t.className=`adm-toast ${type}`; t.textContent=msg;
      wrap.appendChild(t); setTimeout(()=>t.remove(),3500);
    }
    return {show};
  })();

  /* ── Public API ─────────────────────────────────────────────────────── */
  return {
    init, switchTab, switchContentTab, toggleContentSection, toggleSources,
    setVariantMode, toggleDiscount, removeDiscount, toggleDiscountSchedule, onDiscountChange,
    onNameChange, onFieldChange, onPriceChange, onCatChange, onSubcategoryChange, onProductTypeChange, onAttrTypeChange, focusCategory,
    onBrandInput, onBrandFocus, onBrandBlur, _selectBrand,
    cancel, confirmLeave, save,
    addSource, _setSource, _removeSource,
    toggleActionsMenu, duplicateProduct, deleteProduct,
    _renderVariantSummary,
    Variants, Gallery, RichText, DatePicker, Attrs, Modals, Toasts,
  };
})();
