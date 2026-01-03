from __future__ import annotations

from celery import shared_task


@shared_task(name='search.index_product')
def index_product_task(product_id: int):
    from app.utils.search import index_product_by_id
    index_product_by_id(product_id)


@shared_task(name='search.delete_product')
def delete_product_task(product_id: int):
    from app.utils.search import delete_product_by_id
    delete_product_by_id(product_id)


@shared_task(name='search.reindex_all')
def reindex_all_products_task():
    from app.utils.search import reindex_all_products
    reindex_all_products()

