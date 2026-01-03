"""
主页视图
"""
from flask import Blueprint, render_template, request
from sqlalchemy.orm import selectinload
from ..models.product import Product, ProductStatus
from ..utils.helpers import get_root_categories
from ..utils.search import is_search_enabled, search_product_ids, apply_search_ids_to_query

main_bp = Blueprint('main', __name__)


@main_bp.route('/')
def index():
    """首页"""
    # 获取最新商品
    latest_products = Product.query.filter_by(
        status=ProductStatus.ON_SALE
    ).options(selectinload(Product.images)).order_by(Product.created_at.desc()).limit(12).all()

    # 获取热门商品（按浏览量）
    hot_products = Product.query.filter_by(
        status=ProductStatus.ON_SALE
    ).options(selectinload(Product.images)).order_by(Product.view_count.desc()).limit(8).all()

    # 获取分类
    categories = get_root_categories()

    return render_template('main/index.html',
                           latest_products=latest_products,
                           hot_products=hot_products,
                           categories=categories)


@main_bp.route('/search')
def search():
    """搜索"""
    keyword = request.args.get('q', '')
    category_id = request.args.get('category', type=int)
    min_price = request.args.get('min_price', type=float)
    max_price = request.args.get('max_price', type=float)
    condition = request.args.get('condition', '')
    sort = request.args.get('sort', 'newest')
    page = request.args.get('page', 1, type=int)

    # 构建查询
    query = Product.query.filter_by(status=ProductStatus.ON_SALE).options(selectinload(Product.images))

    using_es = bool(keyword and is_search_enabled())
    if using_es:
        ids = search_product_ids(
            keyword,
            category_id=category_id,
            min_price=min_price,
            max_price=max_price,
            condition=condition,
            status=ProductStatus.ON_SALE,
        )
        # 默认仍按页面 sort 排序；如需相关性排序，可在这里保留 ES 顺序
        query = apply_search_ids_to_query(query, ids)
    elif keyword:
        query = query.filter(
            Product.title.contains(keyword) |
            Product.description.contains(keyword)
        )

    if category_id and not using_es:
        query = query.filter_by(category_id=category_id)

    if min_price is not None and not using_es:
        query = query.filter(Product.price >= min_price)

    if max_price is not None and not using_es:
        query = query.filter(Product.price <= max_price)

    if condition and not using_es:
        query = query.filter_by(condition=condition)

    # 排序
    if sort == 'newest':
        query = query.order_by(Product.created_at.desc())
    elif sort == 'price_asc':
        query = query.order_by(Product.price.asc())
    elif sort == 'price_desc':
        query = query.order_by(Product.price.desc())
    elif sort == 'popular':
        query = query.order_by(Product.view_count.desc())

    # 分页
    from flask import current_app
    per_page = current_app.config.get('PRODUCTS_PER_PAGE', 12)
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)

    # 获取分类列表
    categories = get_root_categories()

    return render_template('main/search.html',
                           products=pagination.items,
                           pagination=pagination,
                           keyword=keyword,
                           category_id=category_id,
                           min_price=min_price,
                           max_price=max_price,
                           condition=condition,
                           sort=sort,
                           categories=categories)


@main_bp.route('/about')
def about():
    """关于我们"""
    return render_template('main/about.html')


@main_bp.route('/contact')
def contact():
    """联系我们"""
    return render_template('main/contact.html')


@main_bp.route('/terms')
def terms():
    """服务条款"""
    return render_template('main/terms.html')


@main_bp.route('/privacy')
def privacy():
    """隐私政策"""
    return render_template('main/privacy.html')
