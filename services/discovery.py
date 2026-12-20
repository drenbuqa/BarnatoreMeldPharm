"""Reusable response contracts for product discovery surfaces."""
from __future__ import annotations


def search_result_contract(products, total_count, page_size, **metadata):
    """Keep the authoritative match count separate from the returned page."""
    response = {
        "products": list(products),
        "total_count": max(0, int(total_count or 0)),
        "page_size": max(0, int(page_size or 0)),
    }
    response.update(metadata)
    return response
