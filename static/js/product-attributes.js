/* Canonical product taxonomy adapter. Definitions are server-owned. */
'use strict';

const ProductAttributes = (() => {
  const node = document.getElementById('pe-taxonomy-data');
  const TAXONOMY = node ? JSON.parse(node.textContent || '{}') : {};
  const productTypes = TAXONOMY.product_types || {};
  const productTypeAliases = TAXONOMY.product_type_aliases || {};
  const characteristics = TAXONOMY.characteristics || {};
  const customerNeeds = TAXONOMY.customer_needs || {};
  const categories = TAXONOMY.categories || [];

  const PRODUCT_TYPES = Object.values(TAXONOMY.product_families || {})
    .map(item => ({key:item.id,label:item.label}));

  function _norm(value) {
    return String(value || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '')
      .toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_|_$/g, '');
  }
  function _category(value) {
    const key=_norm(value);
    return categories.find(c => [c.id, ...(c.legacy_labels||[])].some(x => _norm(x)===key)) || null;
  }
  function _subcategory(category,value) {
    const key=_norm(value);
    return (category?.subcategories||[]).find(s => [s.id, ...(s.legacy_labels||[])].some(x => _norm(x)===key)) || null;
  }
  function resolveProductTypeId(value) {
    if (productTypes[value]) return value;
    const key=_norm(value);
    if (productTypeAliases[key] && productTypes[productTypeAliases[key]]) return productTypeAliases[key];
    return Object.keys(productTypes).find(id => _norm(productTypes[id].label)===key) || '';
  }
  function getProductTypeLabel(value) {
    const id=resolveProductTypeId(value);
    return id ? productTypes[id].label : String(value||'');
  }
  function getProductTypeSuggestions(category,subcategory) {
    const cat=_category(category); if(!cat) return [];
    const sub=_subcategory(cat,subcategory);
    const ids=sub ? (sub.product_types||[]) : [];
    return ids.map(id => ({id,label:productTypes[id]?.label||id,group:productTypes[id]?.group||'general'}));
  }
  function resolveAttributeGroup(category,subcategory,productType) {
    const id=resolveProductTypeId(productType);
    if(id) return productTypes[id]?.group || 'general';
    const first=getProductTypeSuggestions(category,subcategory)[0];
    return first?.group || '';
  }
  function getAttributesForType(value) {
    const id=resolveProductTypeId(value);
    const group=productTypes[id]?.group || value;
    const category=_category(document.getElementById('peCat')?.value || '');
    const specializedNeedTypes=new Set(['toothpaste','mouthwash','toothbrush']);
    const needOptions=Object.values(customerNeeds)
      .filter(need => (!category || (need.categories||[]).includes(category.id))
        && (!specializedNeedTypes.has(id) || (need.product_types||[]).length)
        && (!id || ((need.product_types||[]).length
          ? need.product_types.includes(id)
          : (!(need.families||[]).length || need.families.includes(group)))))
      .map(need => ({value:need.id,label:need.label}));
    const rows=Object.values(characteristics)
      .filter(c => id
        ? (c.applicable_product_types||[]).includes(id)
        : (c.groups||[]).includes(group))
      .filter(c => c.id!=='customer_need' || needOptions.length)
      .sort((a,b)=>(a.priority||999)-(b.priority||999));
    const mapped=rows.map(c => ({
      key:c.id,label:c.label,type:c.type,
      options:c.id==='customer_need' ? needOptions : (c.options||[]),units:c.units||[],
      filter:c.filter,search:c.search,details:c.details,verification:c.verification,
      unknownAllowed:c.unknown_allowed!==false,notApplicableAllowed:c.not_applicable_allowed!==false,
    }));
    return {primary:mapped.slice(0,5),additional:mapped.slice(5)};
  }
  function getAttributesFlat(value) {
    const schema=getAttributesForType(value);
    return [...schema.primary,...schema.additional];
  }
  function getClassification(category,subcategory) {
    const cat=_category(category); return {category:cat,subcategory:_subcategory(cat,subcategory)};
  }
  function guessProductType(category) {
    const cat=_category(category); const first=cat?.subcategories?.[0]?.product_types?.[0];
    return first ? productTypes[first]?.group || '' : '';
  }
  return {TAXONOMY,PRODUCT_TYPES,getProductTypeSuggestions,resolveProductTypeId,getProductTypeLabel,
    resolveAttributeGroup,getAttributesForType,getAttributesFlat,getClassification,guessProductType};
})();
