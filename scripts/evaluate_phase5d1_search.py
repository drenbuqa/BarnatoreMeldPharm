#!/usr/bin/env python3
"""Evaluate Phase 5D.1 locally against a sanitized catalogue snapshot only."""
from __future__ import annotations

import argparse
import csv
import json
import re
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from services.product_search import _normalize_cached, _tokenize_cached, normalize_text, search_products


REQUIRED = [
    "larosh", "la roche posay", "larocheposay", "cerave", "cera ve",
    "efaclar", "effaclar", "effaclar 400ml", "krem dielli", "spf50",
    "lekure e thate", "lëkurë e thatë", "vitamin d3", "magnez",
    "magnez 400mg", "shampo kunder zbokthit", "niacinamide", "eucerin",
    "vichy dercos", "cicaplast", "produkt qe nuk ekziston xyz",
    "spf99", "vitamin d9", "magnez 999mg",
]
REQUIRED_EXPECTATIONS = {
    "larosh": ["la roche"], "la roche posay": ["la roche"], "larocheposay": ["la roche"],
    "cerave": ["cerave"], "cera ve": ["cerave"], "efaclar": ["effaclar"], "effaclar": ["effaclar"],
    "effaclar 400ml": ["effaclar", "400"], "krem dielli": ["dielli"], "spf50": ["spf50"],
    "lekure e thate": ["dry skin"], "lëkurë e thatë": ["dry skin"], "vitamin d3": ["d3"],
    "magnez": ["magnesium"], "magnez 400mg": ["magnesium", "400"],
    "shampo kunder zbokthit": ["dandruff"], "niacinamide": ["niacinamide"], "eucerin": ["eucerin"],
    "vichy dercos": ["vichy", "dercos"], "cicaplast": ["cicaplast"],
}
NEGATIVE_QUERIES={"produkt qe nuk ekziston xyz","spf99","vitamin d9","magnez 999mg"}


def load_products(path):
    payload=json.loads(Path(path).read_text(encoding="utf-8"))
    rows=payload if isinstance(payload,list) else payload.get("products",[])
    return [row for row in rows if not row.get("is_deleted")]


def legacy_search(products,query,limit=5):
    tokens=[token for token in normalize_text(query).split() if len(token)>=2]
    scored=[]
    for product in products:
        fields=[str(product.get(key) or "") for key in ("name","brand","category","subcategory","description")]
        normalized=[normalize_text(value) for value in fields]
        if not any(token in field for token in tokens for field in normalized): continue
        score=sum(weight for token in tokens for field,weight in zip(normalized,(10,6,3,3,1)) if token in field)
        scored.append((score,product))
    scored.sort(key=lambda row:(-row[0],normalize_text(row[1].get("name"))))
    return [row[1] for row in scored[:limit]],len(scored)


def expected_source(products,query):
    norm=normalize_text(query)
    tokens=[token for token in norm.split() if len(token)>2 and not token.isdigit()]
    for product in products:
        identity=normalize_text(" ".join(str(product.get(key) or "") for key in ("name","brand","size")))
        if tokens and all(token in identity for token in tokens): return product
    return None


def evaluation_queries(products):
    queries=list(REQUIRED)
    active=[p for p in products if p.get("name")]
    for product in active:
        if len(queries)>=125: break
        name=str(product["name"]).strip()
        brand=str(product.get("brand") or "").strip()
        size=str(product.get("size") or "").strip()
        for query in (name, f"{brand} {name.split()[0]}" if brand else "", f"{name.split()[0]} {size}" if size else ""):
            query=re.sub(r"\s+"," ",query).strip()
            if len(query)>=3 and query.lower() not in {q.lower() for q in queries}:
                queries.append(query)
            if len(queries)>=125: break
    return queries


def percentile(values,p):
    ordered=sorted(values)
    return ordered[min(len(ordered)-1,max(0,int(round((len(ordered)-1)*p))))]


def benchmark(products,queries):
    results=[]
    for size in (len(products),5000,10000):
        dataset=(products*((size+len(products)-1)//len(products)))[:size]
        timings=[]
        # Five representative queries per scale keep the local benchmark
        # repeatable while still exercising exact, alias and zero-result paths.
        sample=[queries[index] for index in (0,1,7,9,20)]
        for query in sample:
            _normalize_cached.cache_clear(); _tokenize_cached.cache_clear()
            started=time.perf_counter(); search_products(dataset,query,page_size=10); timings.append((time.perf_counter()-started)*1000)
        # Prime the bounded normalization cache once, then measure different
        # queries as a long-running Flask worker would handle them.
        search_products(dataset,sample[0],page_size=10)
        warm=[]
        for query in sample:
            started=time.perf_counter(); search_products(dataset,query,page_size=10); warm.append((time.perf_counter()-started)*1000)
        results.append({
            "products":size,"queries":len(sample),
            "cold_median_ms":round(statistics.median(timings),2),"cold_p95_ms":round(percentile(timings,.95),2),
            "warm_median_ms":round(statistics.median(warm),2),"warm_p95_ms":round(percentile(warm,.95),2),
        })
    return results


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("catalogue"); parser.add_argument("output")
    args=parser.parse_args(); out=Path(args.output); out.mkdir(parents=True,exist_ok=True)
    products=load_products(args.catalogue); queries=evaluation_queries(products)
    rows=[]
    for index,query in enumerate(queries,1):
        expected=expected_source(products,query)
        old,old_total=legacy_search(products,query)
        new=search_products(products,query,page_size=5)
        top=[match.product for match in new["matches"]]
        expected_id=str(expected.get("_id")) if expected else ""
        display=normalize_text(" ".join(" ".join(str(p.get(k) or "") for k in ("name","brand","size")) for p in top))
        if query in NEGATIVE_QUERIES:
            relevant=new["total_count"]==0
        elif query in REQUIRED_EXPECTATIONS:
            relevant=all(normalize_text(token).replace(" ","") in display.replace(" ","") for token in REQUIRED_EXPECTATIONS[query])
        else:
            relevant=any(str(p.get("_id"))==expected_id for p in top) if expected else new["total_count"]==0
        rows.append({
            "id":index,"query":query,"expected_intent":expected.get("name") if expected else "Exploratory / negative query",
            "source":"real catalogue" if expected else "required exploratory or negative",
            "legacy_top_5":" | ".join(str(p.get("name")) for p in old),"legacy_total":old_total,
            "improved_top_5":" | ".join(str(p.get("name")) for p in top),"improved_total":new["total_count"],
            "relevant_top_5":"Yes" if relevant else "Needs review",
            "false_positives":"Manual review required" if top and not relevant else "None observed",
            "false_negatives":"Expected source absent" if expected and not relevant else "None known",
            "remaining_limitations":"Free-text relevance requires human judgement" if not expected else "Expected intent derived from catalogue identity",
        })
    columns=list(rows[0])
    with (out/"real_catalogue_search_evaluation.csv").open("w",encoding="utf-8",newline="") as handle:
        writer=csv.DictWriter(handle,fieldnames=columns); writer.writeheader(); writer.writerows(rows)
    (out/"real_catalogue_search_evaluation.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding="utf-8")
    benchmarks=benchmark(products,queries)
    (out/"benchmark_results.json").write_text(json.dumps(benchmarks,indent=2),encoding="utf-8")
    summary={
        "catalogue_products":len(products),"queries":len(rows),
        "relevant_top_5":sum(row["relevant_top_5"]=="Yes" for row in rows),
        "needs_review":sum(row["relevant_top_5"]!="Yes" for row in rows),"benchmarks":benchmarks,
    }
    (out/"evaluation_summary.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
    print(json.dumps(summary,indent=2))


if __name__=="__main__": main()
