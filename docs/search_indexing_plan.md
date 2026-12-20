# Normalized search candidate retrieval plan

## Scope

This is a future, separately reviewed migration. It does not create indexes or modify catalogue records. The current search service remains the ranking and variant-eligibility authority.

## Proposed normalized fields

- `search_identity`: normalized product name, brand, product line, product type, SKU and barcode.
- `search_terms`: reviewed aliases and searchable identity tokens.
- `search_measurements`: canonical value-unit tokens such as `400ml`, `0.5%` and `10x10ml`.
- `search_variant_identity`: per-variant tokens keyed by stable variant ID.
- `search_variant_commercial`: current variant price, discount eligibility and stock state.
- `search_metadata_approved`: only approved discovery metadata. Suggested metadata remains private.
- `search_schema_version` and `search_updated_at` for compatibility and invalidation.

The materialized representation must retain parent and variant boundaries. It must never flatten attributes from different variants into one candidate document.

## Recommended indexes

Review locally before creating any index:

- Multikey index on `search_identity` or `search_terms` with `is_deleted`.
- Exact indexes for parent and variant SKU/barcode.
- Compound candidate indexes for `is_deleted`, normalized category/subcategory, and approved search terms.
- Carefully reviewed variant indexes for canonical measurements and current stock.

MongoDB text indexes are not sufficient for protected measurements or variant integrity. Exact candidate retrieval should precede the existing deterministic ranker.

## Candidate retrieval

1. Interpret the query and separate identity, protected measurements and exact identifiers.
2. Resolve exact SKU/barcode candidates first.
3. Retrieve bounded parent candidates from normalized identity terms.
4. Require each variant-specific constraint to resolve against one variant ID.
5. Pass candidates to the current scorer, commercial filters and serializer.
6. Calculate distinct-parent counts before pagination.

## Catalogue changes and freshness

Update normalized fields in the same application workflow that commits product or variant changes. Price and stock must be read from authoritative current fields or invalidated immediately; they must not depend on a stale long-lived result cache. Rebuild jobs should be idempotent and versioned.

## Backward compatibility

Documents without `search_schema_version` continue through the current full-scan path. Mixed-version operation is required during migration. Legacy `option_groups` remain readable, but uncertain Cartesian reconciliation cannot authorize direct purchase.

## Migration and rollback

1. Build normalized documents in an isolated local copy.
2. Compare candidate recall and variant identity against the existing 125 queries, curated Albanian queries and protected-measurement regressions.
3. Benchmark proposed indexes with `explain()` locally.
4. Backfill in bounded batches only after approval.
5. Run dual-read comparison without changing public results.
6. Enable candidate retrieval behind a feature flag.
7. Roll back by disabling the flag; retain the current search path until validation completes.

## Limitations

- Albanian morphology still requires a reviewed dictionary rather than unrestricted stemming.
- Ambiguous size-only queries need a product decision.
- Medical suitability cannot be inferred from missing or unverified text.
- Indexes reduce candidate retrieval cost but do not replace variant-safe ranking.

## Local benchmark plan

Measure database retrieval, candidate generation, normalization, ranking, variant matching, serialization and total request time separately. Report median and p95 for the 882-product snapshot and synthetic 5,000 and 10,000 product sets. Compare full-scan and indexed-candidate recall, record count and latency. Production estimates must remain labelled estimates until an authorized production observation exists.
