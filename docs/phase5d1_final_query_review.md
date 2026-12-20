# Phase 5D.1 final Albanian query review

The review used the local sanitized 882-product catalogue only.

## Corrected expressions

- `serum me niacinamide`: `me` is a connector. Removing it leaves two meaningful identity tokens and returns nine catalogue records. The first result is **Vitamin C 15% + Niacinamide 2% Serum L2818**.
- `krem per sy`: `per` is a connector and the reviewed `sy` to `eye` product-area translation is required because relevant catalogue names are predominantly English. Examples include **CeraVe Eye Repair Cream C.7272** and **La Roche-Posay Hyalu B5 Eye Cream**.
- `lekure e ndjeshme`: `e` is a connector. The catalogue contains this Albanian phrase in product text and now returns records including **Eucerin Q10 Active Krem Nate për Lëkurë të Ndjeshme**.
- `lekure e yndyrshme`: the same connector rule applies. A direct example is **DermoPURE KORREKTOR PËR LËKURË TË YNDYRSHME 88965**.

Connector removal is limited to multi-token queries. Protected measurements, short formulation identifiers and exact product identity tokens remain intact.

## Business decisions still required

- Skin-type terms currently match verified catalogue text as well as approved structured metadata. Some returned descriptions merely mention a skin type rather than declaring suitability. Decide whether public results should require approved structured metadata for suitability-oriented queries.
- Measurement-only queries such as `40`, `50`, `100`, `14 ml`, `473 ml` and `1 L` are inherently ambiguous across brands and product types. Decide whether to show broad results, request another term, or prioritize recent context.
- Duplicate catalogue records for the same named eye products should be reconciled separately; search must not merge them automatically.
- Albanian-to-English mappings beyond the reviewed `sy` to `eye` rule require business approval and evidence from actual catalogue terminology.
