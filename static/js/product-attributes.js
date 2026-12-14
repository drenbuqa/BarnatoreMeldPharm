/* product-attributes.js — Phase 3B.2
 * Attribute schema with correct Albanian grammar per Phase 3B.2 spec.
 * Keys are stable machine-readable IDs; labels are Albanian display names.
 */
'use strict';

const ProductAttributes = (() => {

  const PRODUCT_TYPES = [
    { key: 'skincare',     label: 'Kujdes lëkure' },
    { key: 'suncare',      label: 'Kujdes diellor (SPF)' },
    { key: 'haircare',     label: 'Kujdes flokësh' },
    { key: 'supplements',  label: 'Suplementa' },
    { key: 'baby',         label: 'Produkte foshnjore' },
    { key: 'medical',      label: 'Produkte mjekësore' },
    { key: 'orthopedic',   label: 'Këpucë ortopedike' },
    { key: 'general',      label: 'Të tjera' },
  ];

  // One centralized classification configuration. Stable IDs are internal to
  // the editor; catalogue values remain the exact legacy names stored today.
  const CLASSIFICATION = {
    dermocosmetics: {
      name: 'Dermokozmetikë', attributeGroup: 'skincare',
      subcategories: {
        facial_care: { name: 'Kujdesi për Fytyrën', types: ['Xhel pastrues','Shkumë pastruese','Ujë micelar','Krem hidratues','Serum','Tonik','Maskë për fytyrë','Vaj pastrues','Krem për sy','Emulsion','Losion','Balsam'] },
        facial_cleansers: { name: 'Pastrues për fytyrë', types: ['Xhel pastrues','Shkumë pastruese','Ujë micelar','Vaj pastrues','Qumësht pastrues','Krem pastrues','Balsam pastrues','Sapun pastrues'] },
        moisturizers: { name: 'Hidratues', types: ['Krem hidratues','Serum hidratues','Xhel hidratues','Emulsion','Losion','Balsam','Maskë hidratuese'] },
        serums: { name: 'Serume & Trajtime', types: ['Serum','Ampulë','Koncentrat','Trajtim lokal','Esencë'] },
        anti_age: { name: 'Anti-aging & Rrudhat', types: ['Krem anti-age','Serum anti-age','Maskë anti-age','Trajtim për rrudha'] },
        sensitive_skin: { name: 'Lëkurë Sensitive', types: ['Krem qetësues','Serum qetësues','Balsam riparues','Pastrues i butë'] },
        acne: { name: 'Kundër Akneve', types: ['Xhel kundër akneve','Krem kundër akneve','Serum kundër akneve','Trajtim lokal','Pastrues kundër akneve'] },
        pigmentation: { name: 'Pigmentim & Njolla', types: ['Serum kundër njollave','Krem kundër njollave','Trajtim lokal','Korrektor pigmentimi'] },
        sun_protection: { name: 'Kremra Dielli (SPF)', attributeGroup: 'suncare', types: ['Krem mbrojtës','Fluid mbrojtës','Sprej mbrojtës','Losion mbrojtës','Stick mbrojtës','Vaj mbrojtës','Xhel mbrojtës'] },
        eye_care: { name: 'Kujdesi i Syve', types: ['Krem për sy','Serum për sy','Xhel për sy','Maskë për sy'] },
        body_care: { name: 'Kujdesi i Trupit', types: ['Krem trupi','Losion trupi','Balsam trupi','Vaj trupi','Xhel trupi'] },
        repair_balms: { name: 'Riparues & Balma', types: ['Balsam riparues','Krem riparues','Pomadë mbrojtëse'] },
        hands_feet: { name: 'Mirëmbajtje për duar dhe këmbë', types: ['Krem duarsh','Krem këmbësh','Balsam','Trajtim për thonj'] },
        lip_care: { name: 'Kujdes për Buzët', types: ['Balsam buzësh','Krem buzësh','Stick buzësh','Trajtim buzësh'] },
        hair_care: { name: 'Kujdes për flokët', attributeGroup: 'haircare', types: ['Shampo','Balsam për flokë','Maskë për flokë','Serum për flokë','Vaj për flokë','Losion për flokë','Trajtim pa shpëlarje'] },
        mens_care: { name: 'Kujdes për Meshkuj', types: ['Krem fytyre','Xhel pastrues','Balsam pas rrojës','Shkumë rroje'] },
        pharmacy_makeup: { name: 'Make-up farmaceutik', types: ['Fondatinë','Korrektor','Pudër','BB krem','CC krem'] },
      },
    },
    supplements_vitamins: {
      name: 'Suplemente & Vitamina', attributeGroup: 'supplements',
      subcategories: {
        supplements: { name: 'Suplemente', types: ['Suplement ushqimor','Kompleks ushqyes','Ekstrakt i standardizuar'] },
        vitamins: { name: 'Vitamina (A, B, C, D, E)', types: ['Vitaminë individuale','Multivitaminë','Kompleks vitaminash','Kombinim vitaminash dhe mineralesh'] },
        minerals: { name: 'Minerale (magnez, hekur, zink)', types: ['Mineral individual','Kompleks mineralesh','Kombinim vitaminash dhe mineralesh'] },
        immunity: { name: 'Imunitet', types: ['Suplement për imunitet','Kompleks antioksidantësh','Probiotik'] },
        energy: { name: 'Energji & lodhje', types: ['Suplement për energji','Tonik ushqyes','Kompleks B'] },
        children: { name: 'Për fëmijë', types: ['Vitaminë për fëmijë','Multivitaminë për fëmijë','Suplement për fëmijë'] },
        pregnancy: { name: 'Për gra shtatzëna', types: ['Vitaminë prenatale','Suplement prenatal','Acid folik'] },
        omega_natural: { name: 'Omega 3 & produkte natyrale', types: ['Omega 3','Vaj peshku','Suplement natyral'] },
      },
    },
    personal_hygiene: {
      name: 'Kujdes Personal & Higjienë', attributeGroup: 'general',
      subcategories: {
        shower: { name: 'Sapunë & Xhele dushi', types: ['Sapun','Xhel dushi','Vaj dushi','Shkumë dushi'] },
        body: { name: 'Lotion & Kremra trupi', types: ['Losion trupi','Krem trupi','Balsam trupi','Vaj trupi'] },
        hair: { name: 'Shampo & Kujdes flokësh', attributeGroup: 'haircare', types: ['Shampo','Balsam për flokë','Maskë për flokë','Serum për flokë','Vaj për flokë','Trajtim pa shpëlarje'] },
        deodorants: { name: 'Deodorantë & Antiperspirantë', types: ['Deodorant','Antiperspirant','Roll-on','Sprej deodorant','Stick deodorant'] },
        intimate: { name: 'Higjienë Intime', types: ['Xhel intim','Larës intim','Peceta intime','Deodorant intim'] },
        oral: { name: 'Kujdes Oral', types: ['Pastë dhëmbësh','Furçë dhëmbësh','Fill dentar','Shpëlarës për gojë','Furçë interdentare','Xhel oral'] },
        disinfectants: { name: 'Dezinfektues & Mbrojtje', types: ['Dezinfektues duarsh','Dezinfektues sipërfaqesh','Sprej mbrojtës','Peceta dezinfektuese'] },
      },
    },
    medical_devices: {
      name: 'Pajisje Mjekësore', attributeGroup: 'medical',
      subcategories: {
        blood_pressure: { name: 'Matës tensioni', types: ['Matës tensioni'] },
        blood_glucose: { name: 'Matës sheqeri', types: ['Matës glukoze','Shirita testimi','Lanceta'] },
        thermometers: { name: 'Termometra', types: ['Termometër'] },
        masks_gloves: { name: 'Maskat & dorezat', types: ['Maskë mbrojtëse','Doreza mjekësore'] },
        nebulizers: { name: 'Nebulizatorë', types: ['Nebulizator','Inhalator','Aksesor nebulizatori'] },
        first_aid: { name: 'Banda, fasha, shiringa', types: ['Fashë','Garzë','Shiringë','Leukoplast','Banda elastike'] },
      },
    },
    mother_baby: {
      name: 'Nënë & Fëmijë', attributeGroup: 'baby',
      subcategories: {
        formula: { name: 'Qumësht formule', types: ['Qumësht formule','Formulë speciale'] },
        baby_food: { name: 'Ushqime për bebe', types: ['Pure për bebe','Drithëra për bebe','Ushqim i gatshëm për bebe'] },
        kids_vitamins: { name: 'Vitamina për fëmijë', attributeGroup: 'supplements', types: ['Vitaminë për fëmijë','Multivitaminë për fëmijë','Suplement për fëmijë'] },
        bottles: { name: 'Shishe, biberona', types: ['Shishe ushqimi','Biberon','Gotë për fëmijë','Aksesor ushqimi'] },
        diapers: { name: 'Pelena', types: ['Pelenë','Pelenë-pantallon','Pecetë e lagur'] },
        sensitive_skin: { name: 'Produkte për lëkurë sensitive', types: ['Krem për bebe','Losion për bebe','Pastrues për bebe','Krem mbrojtës'] },
      },
    },
    orthopedic: {
      name: 'Pajisje Ortopedike', attributeGroup: 'orthopedic',
      subcategories: {
        supports: { name: 'Mbajtëse trupi (gju, shpinë, qafë, dorë)', types: ['Mbajtëse gjuri','Mbajtëse shpinde','Mbajtëse qafe','Mbajtëse dore'] },
        foot_care: { name: 'Produkte për këmbë (sholla, korrektora, çorape)', types: ['Shollë ortopedike','Korrektor','Çorape ortopedike','Mbrojtëse këmbësh'] },
        compression: { name: 'Kompresion mjekësor', types: ['Çorape kompresive','Mbështetëse kompresive','Mëngë kompresive'] },
        rehabilitation: { name: 'Rehabilitim & ushtrime', types: ['Bandë ushtrimesh','Top rehabilitimi','Pajisje rehabilitimi'] },
        mobility: { name: 'Ndihmë lëvizjeje (shkop, walker, karrocë)', types: ['Shkop ecjeje','Walker','Karrocë invalidi','Patericë'] },
        postoperative: { name: 'Post-operativ & lëndime', types: ['Mbajtëse post-operative','Fashë stabilizuese','Imobilizues'] },
      },
    },
    natural_products: {
      name: 'Produkte Natyrale & Bimore', attributeGroup: 'general',
      subcategories: {
        teas: { name: 'Çajra shërues', types: ['Çaj bimor','Përzierje çajrash','Çaj funksional'] },
        herbal_capsules: { name: 'Kapsula bimore', attributeGroup: 'supplements', types: ['Suplement bimor','Ekstrakt bimor','Kompleks bimor'] },
        essential_oils: { name: 'Vajra esencialë', types: ['Vaj esencial','Përzierje vajrash esencialë','Vaj bartës'] },
        organic: { name: 'Produkte bio', types: ['Produkt bio','Suplement bio','Ushqim bio'] },
      },
    },
  };

  const CATEGORY_TYPE_DEFAULTS = {};
  const PRODUCT_TYPE_SUGGESTIONS = {};
  const GROUP_BY_PRODUCT_TYPE = {};
  const CLASSIFICATION_BY_CATEGORY = {};
  Object.entries(CLASSIFICATION).forEach(([categoryId, category]) => {
    category.id = categoryId;
    CATEGORY_TYPE_DEFAULTS[category.name] = category.attributeGroup;
    CLASSIFICATION_BY_CATEGORY[category.name] = category;
    Object.entries(category.subcategories || {}).forEach(([subcategoryId, subcategory]) => {
      subcategory.id = subcategoryId;
      subcategory.categoryId = categoryId;
      subcategory.attributeGroup = subcategory.attributeGroup || category.attributeGroup;
      CATEGORY_TYPE_DEFAULTS[subcategory.name] = subcategory.attributeGroup;
      PRODUCT_TYPE_SUGGESTIONS[subcategory.name] = subcategory.types;
      subcategory.types.forEach(type => { if (!GROUP_BY_PRODUCT_TYPE[type]) GROUP_BY_PRODUCT_TYPE[type] = subcategory.attributeGroup; });
    });
  });

  const PRODUCT_TYPE_ATTRIBUTES = {

    skincare: {
      primary: [
        {
          key: 'skin_type',
          label: 'Lloji i lëkurës',
          type: 'multiselect',
          options: ['Normale', 'E yndyrshme', 'E thatë', 'E kombinuar', 'E ndjeshme', 'E prirur ndaj akneve'],
        },
        {
          key: 'skin_needs',
          label: 'Nevojat e lëkurës',
          type: 'multiselect',
          options: ['Hidratim', 'Anti-plakje', 'Pastrim', 'Qetësim', 'Lëmueshmi', 'Ndriçim', 'Ngushtim poreve', 'Kontroll yndyre'],
        },
        {
          key: 'texture',
          label: 'Tekstura',
          type: 'select',
          options: ['Pa verifikuar', 'Xhel', 'Shkumë', 'Krem i lehtë', 'Krem i rëndë', 'Serum', 'Vajë', 'Spray', 'Tonik', 'Mjeliçe'],
        },
        {
          key: 'active_ingredients',
          label: 'Përbërësit aktivë',
          type: 'text',
          placeholder: 'p.sh. Niacinamidë, Retinol, Acid Hialuronik',
        },
        {
          key: 'parfume',
          label: 'Parfumi',
          type: 'tristate',
        },
      ],
      additional: [
        {
          key: 'usage_zone',
          label: 'Zona e përdorimit',
          type: 'multiselect',
          options: ['Fytyrë', 'Sy', 'Buzë', 'Trup', 'Duar', 'Qafë dhe dekolte'],
        },
        {
          key: 'spf',
          label: 'SPF',
          type: 'number',
          placeholder: 'p.sh. 30',
        },
        {
          key: 'uva_protection',
          label: 'Mbrojtja UVA',
          type: 'tristate',
        },
        {
          key: 'dermatologist_tested',
          label: 'Testuar nga dermatologë',
          type: 'tristate',
        },
        {
          key: 'alcohol_free',
          label: 'Pa alkool',
          type: 'tristate',
        },
      ],
    },

    suncare: {
      primary: [
        {
          key: 'spf',
          label: 'SPF',
          type: 'number',
          placeholder: 'p.sh. 50',
        },
        {
          key: 'skin_type',
          label: 'Lloji i lëkurës',
          type: 'multiselect',
          options: ['Normale', 'E yndyrshme', 'E thatë', 'E kombinuar', 'E ndjeshme'],
        },
        {
          key: 'texture',
          label: 'Tekstura',
          type: 'select',
          options: ['Pa verifikuar', 'Krem', 'Spray', 'Xhel', 'Shkumë', 'Vajë'],
        },
        {
          key: 'uva_protection',
          label: 'Mbrojtja UVA',
          type: 'tristate',
        },
        {
          key: 'parfume',
          label: 'Parfumi',
          type: 'tristate',
        },
      ],
      additional: [
        {
          key: 'usage_zone',
          label: 'Zona e aplikimit',
          type: 'multiselect',
          options: ['Fytyrë', 'Trup', 'Fëmijë', 'Sportiv'],
        },
        {
          key: 'tinted',
          label: 'Me ngjyrim',
          type: 'tristate',
        },
        {
          key: 'water_resistant',
          label: 'Rezistent ndaj ujit',
          type: 'tristate',
        },
        {
          key: 'dermatologist_tested',
          label: 'Testuar nga dermatologë',
          type: 'tristate',
        },
      ],
    },

    haircare: {
      primary: [
        {
          key: 'hair_type',
          label: 'Lloji i flokëve',
          type: 'multiselect',
          options: ['Normalë', 'Të yndyrshëm', 'Të thatë', 'Të dëmtuar', 'Kaçurrela', 'Të hollë', 'Të trashë'],
        },
        {
          key: 'hair_needs',
          label: 'Nevojat e flokëve',
          type: 'multiselect',
          options: ['Hidratim', 'Forcim', 'Riparim', 'Anti-rënie', 'Shkëlqim', 'Zbokth', 'Yndyrë e tepërt', 'Skalpi i ndjeshëm', 'Rritje'],
        },
        {
          key: 'active_ingredients',
          label: 'Përbërësit aktivë',
          type: 'text',
          placeholder: 'p.sh. Keratinë, Biotinë, Vaj argani',
        },
        {
          key: 'parfume',
          label: 'Parfumi',
          type: 'tristate',
        },
      ],
      additional: [
        {
          key: 'scalp_type',
          label: 'Lloji i skalpit',
          type: 'select',
          options: ['Pa verifikuar', 'Normal', 'Yndyros', 'I thatë', 'I ndjeshëm', 'Me zbokth'],
        },
        {
          key: 'sulfate_free',
          label: 'Pa sulfate',
          type: 'tristate',
        },
        {
          key: 'paraben_free',
          label: 'Pa parabene',
          type: 'tristate',
        },
      ],
    },

    supplements: {
      primary: [
        {
          key: 'active_ingredients',
          label: 'Përbërësi aktiv',
          type: 'text',
          placeholder: 'p.sh. Vitamina C, Zinc, Magnez',
        },
        {
          key: 'ingredient_form',
          label: 'Forma e përbërësit',
          type: 'text',
          placeholder: 'p.sh. Askorbat kalciumi, Citrat magnezi',
        },
        {
          key: 'form',
          label: 'Forma e produktit',
          type: 'select',
          options: ['Pa verifikuar', 'Kapsulë', 'Tabletë', 'Tabletë e çueshme', 'Pluhur', 'Lëng', 'Pastile', 'Softgel', 'Bustina', 'Ampula'],
        },
        {
          key: 'amount_per_unit',
          label: 'Doza për njësi',
          type: 'number',
          placeholder: 'p.sh. 500',
        },
        {
          key: 'unit',
          label: 'Njësia e dozës',
          type: 'select',
          options: ['Pa verifikuar', 'mg', 'mcg', 'g', 'IU', 'ml', 'CFU', 'mg/dl'],
        },
      ],
      additional: [
        {
          key: 'serving_size',
          label: 'Doza rekomandohet',
          type: 'text',
          placeholder: 'p.sh. 1 kapsulë në ditë',
        },
        {
          key: 'support_area',
          label: 'Fusha e mbështetjes',
          type: 'multiselect',
          options: ['Imunitet', 'Energji', 'Flokë & thonj', 'Lëkurë', 'Tretje', 'Gjumë', 'Zemër', 'Kocka & nyje', 'Mendim'],
        },
        {
          key: 'vegan',
          label: 'Vegan',
          type: 'tristate',
        },
        {
          key: 'allergens',
          label: 'Alergjenët e deklaruar',
          type: 'text',
          placeholder: 'p.sh. Soja, Gluten, Bulmet',
        },
        {
          key: 'supp_type',
          label: 'Kategoria',
          type: 'select',
          options: ['Pa verifikuar', 'Vitamina', 'Minerale', 'Probiotikë', 'Aminoacide', 'Barishte & ekstrakte', 'Omega', 'Kollagjen', 'Kompleks'],
        },
      ],
    },

    baby: {
      primary: [
        {
          key: 'age_range',
          label: 'Grupmoshat',
          type: 'select',
          options: ['Pa verifikuar', '0–3 muaj', '3–6 muaj', '6–12 muaj', '1–3 vjeç', '3–6 vjeç', '6+ vjeç'],
        },
        {
          key: 'skin_type',
          label: 'Lloji i lëkurës',
          type: 'multiselect',
          options: ['Normale', 'E ndjeshme', 'Atopike', 'Shumë e ndjeshme'],
        },
        {
          key: 'parfume',
          label: 'Parfumi',
          type: 'tristate',
        },
        {
          key: 'dermatologist_tested',
          label: 'Testuar nga dermatologë',
          type: 'tristate',
        },
      ],
      additional: [
        {
          key: 'usage_zone',
          label: 'Zona e përdorimit',
          type: 'multiselect',
          options: ['Trup', 'Fytyrë', 'Flokë', 'Banjë e plotë'],
        },
        {
          key: 'paraben_free',
          label: 'Pa parabene',
          type: 'tristate',
        },
      ],
    },

    medical: {
      primary: [
        {
          key: 'product_subtype',
          label: 'Lloji i produktit',
          type: 'select',
          options: ['Pa verifikuar', 'Ortopedik', 'Kompresion', 'Mbrojtje', 'Monitorim', 'Rehabilitim', 'Ndihmë lëvizjeje'],
        },
        {
          key: 'material',
          label: 'Materiali',
          type: 'text',
          placeholder: 'p.sh. Neopren, Elastan, ABS',
        },
        {
          key: 'usage_zone',
          label: 'Zona e trupit',
          type: 'multiselect',
          options: ['Gjuri', 'Kyçi dore', 'Kyçi këmbe', 'Krahëve', 'Shpina', 'Qafë', 'Këmbë', 'Kofshë'],
        },
        {
          key: 'compression_class',
          label: 'Klasa e kompresionit',
          type: 'select',
          options: ['Pa verifikuar', 'Klasa 1 (15–21 mmHg)', 'Klasa 2 (23–32 mmHg)', 'Klasa 3 (34–46 mmHg)'],
        },
      ],
      additional: [],
    },

    orthopedic: {
      primary: [
        {
          key: 'intended_for',
          label: 'Për kë është',
          type: 'multiselect',
          options: ['Burra', 'Gra', 'Fëmijë', 'Të gjithë'],
        },
        {
          key: 'material',
          label: 'Materiali',
          type: 'text',
          placeholder: 'p.sh. Lëkurë, EVA, Poliester',
        },
        {
          key: 'intended_use',
          label: 'Qëllimi i përdorimit',
          type: 'multiselect',
          options: ['Ecje', 'Sport', 'Shtëpi', 'Punë', 'Rehabilitim', 'Çdo ditë'],
        },
      ],
      additional: [],
    },

    general: {
      primary: [
        {
          key: 'usage_instructions',
          label: 'Udhëzimet e përdorimit',
          type: 'text',
          placeholder: 'Mënyra e përdorimit',
        },
        {
          key: 'storage',
          label: 'Ruajtja',
          type: 'text',
          placeholder: 'p.sh. Ruaje në vend të freskët dhe të thatë',
        },
      ],
      additional: [],
    },

  };

  function getAttributesForType(productType) {
    return PRODUCT_TYPE_ATTRIBUTES[productType] || PRODUCT_TYPE_ATTRIBUTES.general;
  }

  function getAttributesFlat(productType) {
    const schema = PRODUCT_TYPE_ATTRIBUTES[productType] || PRODUCT_TYPE_ATTRIBUTES.general;
    return [...(schema.primary || []), ...(schema.additional || [])];
  }

  function guessProductType(categoryName) {
    if (!categoryName) return '';
    const lc = categoryName.toLowerCase();
    for (const [cat, type] of Object.entries(CATEGORY_TYPE_DEFAULTS)) {
      if (lc.includes(cat.toLowerCase())) return type;
    }
    return '';
  }

  function getProductTypeSuggestions(category, subcategory) {
    return [...(PRODUCT_TYPE_SUGGESTIONS[subcategory] || PRODUCT_TYPE_SUGGESTIONS[category] || [])];
  }

  function getClassification(category, subcategory) {
    const categoryConfig = CLASSIFICATION_BY_CATEGORY[category] || null;
    if (!categoryConfig) return { category: null, subcategory: null };
    const subcategoryConfig = Object.values(categoryConfig.subcategories || {})
      .find(item => item.name === subcategory) || null;
    return { category: categoryConfig, subcategory: subcategoryConfig };
  }

  function resolveAttributeGroup(category, subcategory, productType) {
    if (PRODUCT_TYPE_ATTRIBUTES[productType]) return productType; // legacy group value
    return GROUP_BY_PRODUCT_TYPE[productType] || guessProductType(subcategory) || guessProductType(category) || '';
  }

  return {
    PRODUCT_TYPES, CLASSIFICATION, CATEGORY_TYPE_DEFAULTS, PRODUCT_TYPE_SUGGESTIONS,
    getAttributesForType, getAttributesFlat, guessProductType,
    getProductTypeSuggestions, getClassification, resolveAttributeGroup,
  };
})();
