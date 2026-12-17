"""Inactive, versioned search dictionary contract prepared for Phase 5D."""
from __future__ import annotations

import json
from copy import deepcopy
from functools import lru_cache
from pathlib import Path

_PATH = Path(__file__).resolve().parents[1] / "config" / "search_dictionary_v5d_proposal.json"
ALLOWED_KINDS = {"brand", "product_line_term", "product_type", "unit", "need", "common_misspelling"}
ALLOWED_RELATIONS = {
    "spelling_alias", "observed_catalogue_term", "unit_alias", "true_synonym",
    "related_search_expression", "spelling_and_language_alias",
    "diacritic_and_language_alias", "common_misspelling",
}


@lru_cache(maxsize=1)
def load_search_dictionary():
    data=json.loads(_PATH.read_text(encoding="utf-8"))
    if data.get("activation_status") != "inactive":
        raise ValueError("Phase 5D search dictionary must remain inactive")
    entries=data.get("entries") or []
    if len(entries) != 250:
        raise ValueError("Expected the complete 250-entry Phase 5B.1 dictionary")
    seen=set()
    for entry in entries:
        if entry.get("kind") not in ALLOWED_KINDS:
            raise ValueError(f"Unsupported search entry kind: {entry.get('kind')}")
        if entry.get("relation") not in ALLOWED_RELATIONS:
            raise ValueError(f"Unsupported search relation: {entry.get('relation')}")
        if entry.get("enabled") is not False:
            raise ValueError("Proposal entries cannot be activated automatically")
        key=(entry["kind"],entry["id"])
        if key in seen:
            raise ValueError(f"Duplicate search dictionary identifier: {key}")
        seen.add(key)
    return deepcopy(data)


def search_dictionary_summary():
    data=load_search_dictionary()
    counts={kind:0 for kind in data["entry_groups"]}
    relations={}
    for entry in data["entries"]:
        counts[entry["kind"]]=counts.get(entry["kind"],0)+1
        relation=entry["relation"]
        relations[relation]=relations.get(relation,0)+1
    return {"version":data["version"],"active":False,"counts":counts,"relations":relations}
