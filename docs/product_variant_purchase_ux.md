# Product variant purchase experience

## Status

Approved design decision for future implementation. Phase 5D.1.1 documents these rules but does not add product-card controls, cart upgrades, or a storefront redesign.

## Product cards

- Every product card keeps the existing **Shto në shportë** button and current visual style.
- Show one card for each actual parent product. Do not merge separate catalogue records.
- Identical formulations that differ only by volume, weight, or eligible package quantity may be added directly when the card clearly identifies the displayed variant.
- Show the actual displayed size and price. Example: `200 ml · +1 madhësi` and `€18.05`.
- Do not show a “Nga” price when the button adds a specific displayed variant.
- The `+1 madhësi` control may open an optional quick-selection bottom sheet.
- Opening the main product link selects the displayed or search-matched variant on product details.
- Size-specific searches and filters must display and add the exact eligible variant.
- Personal sizes, orthopedic sizes, shades, flavors, and strengths require explicit customer selection when a safe default is not appropriate.

## Product details

- Show transparent unit-price comparisons between eligible variants.
- Highlight best value only when current effective prices and comparable units support the claim.
- Never substitute a different strength, formulation, personal size, shade, or flavor.

## Upgrade offer

- After adding an eligible smaller pack, the interface may show a dismissible larger-size upgrade.
- Example: `200 ml — €18.05` and `400 ml — €26.30`.
- Show the additional cost and calculated unit-price saving. For the example, the additional cost is €8.25 and the unit-price saving is approximately 27%.
- Accepting an upgrade replaces only the newly added matching cart line. It must not increase quantity or modify unrelated cart entries.
- Never upgrade automatically.
- Cart variant switching is allowed only between appropriate variants of the same parent product.
- Calculate all comparisons from current server-validated effective prices.

## Search response requirements

Search results must expose one parent product plus:

- displayed variant ID;
- exact search-matched variant ID when applicable;
- displayed size, photograph, price, discount, and stock from the same variant;
- eligible variant IDs;
- available variants;
- whether explicit selection is required;
- a product-details URL that preselects the displayed variant.

## Measurement

Plan event measurement for:

- product-card conversion rate;
- average order value;
- quick variant selection usage;
- upgrade offer views, dismissals, and acceptance;
- cart variant switches;
- upgrade-related removals or checkout abandonment.

Analytics must distinguish an offer view from an accepted replacement and retain the original and replacement variant IDs.
