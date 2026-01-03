from __future__ import annotations

from datetime import datetime

from flask import current_app
from sqlalchemy import case

from ..extensions import db
from ..models.product import Product, ProductStatus

_client = None


def is_search_enabled() -> bool:
    return bool(current_app.config.get('ELASTICSEARCH_URL'))


def get_client():
    global _client
    if _client is not None:
        return _client

    url = current_app.config.get('ELASTICSEARCH_URL')
    if not url:
        return None

    try:
        from elasticsearch import Elasticsearch
    except Exception:
        return None

    _client = Elasticsearch(url)
    return _client


def _index_name() -> str:
    return current_app.config.get('ELASTICSEARCH_INDEX', 'products')


def ensure_index():
    client = get_client()
    if not client:
        return False

    index = _index_name()
    if client.indices.exists(index=index):
        return True

    body = {
        "settings": {
            "number_of_shards": 1,
            "number_of_replicas": 0,
        },
        "mappings": {
            "properties": {
                "title": {"type": "text"},
                "description": {"type": "text"},
                "category_id": {"type": "integer"},
                "condition": {"type": "keyword"},
                "status": {"type": "keyword"},
                "price": {"type": "double"},
                "created_at": {"type": "date"},
                "view_count": {"type": "integer"},
                "favorite_count": {"type": "integer"},
            }
        }
    }
    client.indices.create(index=index, **body)
    return True


def _product_doc(product: Product) -> dict:
    created_at = product.created_at or datetime.utcnow()
    return {
        "title": product.title or "",
        "description": product.description or "",
        "category_id": product.category_id,
        "condition": product.condition,
        "status": product.status,
        "price": float(product.price) if product.price is not None else 0.0,
        "created_at": created_at.isoformat(),
        "view_count": int(product.view_count or 0),
        "favorite_count": int(product.favorite_count or 0),
    }


def index_product_by_id(product_id: int):
    if not is_search_enabled():
        return

    product = db.session.get(Product, int(product_id))
    if not product:
        return

    ensure_index()
    client = get_client()
    if not client:
        return

    client.index(index=_index_name(), id=str(product.id), document=_product_doc(product))


def delete_product_by_id(product_id: int):
    if not is_search_enabled():
        return

    client = get_client()
    if not client:
        return

    try:
        client.delete(index=_index_name(), id=str(int(product_id)))
    except Exception:
        pass


def reindex_all_products():
    if not is_search_enabled():
        return

    ensure_index()
    products = Product.query.all()
    for p in products:
        index_product_by_id(p.id)


def enqueue_index_product(product_id: int):
    celery = current_app.extensions.get('celery')
    if celery:
        celery.send_task('search.index_product', args=[int(product_id)])
        return
    index_product_by_id(product_id)


def enqueue_delete_product(product_id: int):
    celery = current_app.extensions.get('celery')
    if celery:
        celery.send_task('search.delete_product', args=[int(product_id)])
        return
    delete_product_by_id(product_id)


def search_product_ids(
    keyword: str,
    *,
    category_id: int | None = None,
    min_price: float | None = None,
    max_price: float | None = None,
    condition: str | None = None,
    status: str = ProductStatus.ON_SALE,
    size: int = 500,
) -> list[int]:
    client = get_client()
    if not client:
        return []

    must = []
    filters = [{"term": {"status": status}}]

    if keyword:
        must.append({
            "multi_match": {
                "query": keyword,
                "fields": ["title^3", "description"],
                "operator": "and"
            }
        })

    if category_id:
        filters.append({"term": {"category_id": int(category_id)}})

    if condition:
        filters.append({"term": {"condition": condition}})

    if min_price is not None or max_price is not None:
        range_q = {}
        if min_price is not None:
            range_q["gte"] = float(min_price)
        if max_price is not None:
            range_q["lte"] = float(max_price)
        filters.append({"range": {"price": range_q}})

    query = {
        "bool": {
            "must": must if must else [{"match_all": {}}],
            "filter": filters,
        }
    }

    res = client.search(
        index=_index_name(),
        query=query,
        size=size,
        _source=False,
    )
    hits = res.get("hits", {}).get("hits", [])
    ids = []
    for h in hits:
        try:
            ids.append(int(h["_id"]))
        except Exception:
            continue
    return ids


def apply_search_ids_to_query(query, ids: list[int]):
    if not ids:
        return query.filter(False)

    return query.filter(Product.id.in_(ids))


def apply_search_ids_with_relevance_order(query, ids: list[int]):
    if not ids:
        return query.filter(False)

    ordering = case({int(pid): idx for idx, pid in enumerate(ids)}, value=Product.id, else_=len(ids))
    return query.filter(Product.id.in_(ids)).order_by(ordering)
