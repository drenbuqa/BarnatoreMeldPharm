# Phase 5C.1 taxonomy reconciliation

Status: local infrastructure implementation only. No catalogue migration or public filter activation.

## Phase 5C.2 final infrastructure corrections

- `customer_need` is reachable for every compatible product type that has at
  least one scoped proposal. Oral-care types use exactly five relevant
  canonical needs; broad body-hygiene and hair needs are excluded.
- The canonical customer-need control replaces overlapping `oral_need` and
  `hair_concern` controls for new structured entry. Existing legacy fields are
  preserved and remain readable without automatic migration.
- Proposed associations remain inactive (`publication_status: proposal`) and
  continue to require authorized review, particularly health-related needs.
- Structured characteristic validation is type-aware on the server. Select,
  multiselect, tristate, number, number-with-unit and text values reject
  malformed types, duplicate values, invalid options and invalid units.
- A measurement is stored canonically as an object:
  `{"amount": 500, "unit": "mg"}`. `amount` is a finite JSON number and
  `unit` must be one of the characteristic's permitted units. Existing legacy
  strings remain unchanged until an administrator explicitly standardizes
  them.
- Product detail rendering formats canonical measurements as `500 mg` and
  suppresses unknown structured objects rather than displaying raw objects.
- Changing category, subcategory or canonical product type invalidates an
  existing approval by moving it back to `suggested`, with an invalidation
  timestamp and reason. Ordinary editor saves still cannot approve metadata.

## Product type identifiers

The 40 Phase 5B.1 product types were compared with the Phase 5C definitions.

| Phase 5B.1 ID | Canonical Phase 5C.1 ID | Decision |
|---|---|---|
| `gloves` | `medical_gloves` | Backward-compatible alias; equivalent meaning. |
| `mask` | `protective_mask` | Backward-compatible alias; equivalent meaning. |
| `device_accessory` | `medical_accessory` | Backward-compatible alias; equivalent meaning. |

Phase 5C additions retained: `baby_care`, `baby_food`, `essential_oil`, `herbal_product`, `orthopedic_support`. These extend categories that Phase 5B.1 left hidden, overlapping, or unresolved. They remain infrastructure definitions and do not classify catalogue records automatically.

## Characteristics

All 17 Phase 5B.1 fields and all useful Phase 5C additions were reviewed.

- Retained unchanged: `skin_type`, `application_area`, `customer_need`, `spf_value`, `water_resistance`, `texture_format`, `hair_type`, `active_ingredient`, `supplement_form`, `strength_amount`, `pack_quantity`, `age_group`, `device_compatibility`.
- Added from Phase 5B.1: `oral_need`, `device_measurement`.
- Retained Phase 5C additions: `fragrance`, `usage_time`, `hair_concern`.
- Merged: `orthopedic_material` is a backward-compatible alias of the broader canonical `material` field.
- Removed as a characteristic: `orthopedic_size`. Its replacement is the existing `size` variant dimension so product variants and filter metadata cannot disagree.
- `material` remains applicable to verified medical and orthopedic materials.

All fields support explicit unknown and not-applicable states. Missing values are not interpreted as negative answers.

## Customer needs

Needs are centrally scoped by category, family and optional product type. The current definitions cover skincare, sun protection, haircare, personal hygiene, oral care, supplements, mother and baby, medical devices, orthopedics and natural products.

Every need is `proposal` status and requires verification. Health-related associations are additionally marked `health_related`; no inference or public activation is performed.

## Search dictionary

The complete 250-entry Phase 5B.1 workbook is represented in `config/search_dictionary_v5d_proposal.json`:

- 142 brand entries
- 100 observed product-line terms
- 3 product-type entries
- 3 unit entries
- 2 customer-need entries
- 0 supplied common-misspelling entries

Entries retain their relation types. Every entry is disabled and the entire dictionary has `activation_status: inactive`. Broad related expressions such as SPF are not promoted to true synonyms.

## Approval boundary

Normal product saves reject `discovery_metadata`. Approval is accepted only through the authenticated admin approval endpoint, which validates the characteristic, applicability and option against the canonical taxonomy and stamps reviewer/time metadata. Public serializers do not read suggested metadata, and the public helper returns values only when status is `approved`.
