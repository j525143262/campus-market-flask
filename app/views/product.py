"""
商品视图
"""
from flask import Blueprint, render_template, redirect, url_for, flash, request, current_app, jsonify
from flask_login import login_required, current_user
from sqlalchemy.orm import selectinload
from ..extensions import db, limiter
from ..models.product import Product, ProductImage, ProductStatus
from ..models.category import Category
from ..models.favorite import Favorite
from ..models.report import Report
from ..forms.product import ProductForm, ReportForm
from ..utils.helpers import allowed_file, save_image, get_root_categories
from ..utils.security import sanitize_input
from ..utils.moderation import find_prohibited_keywords
from ..utils.search import enqueue_index_product, enqueue_delete_product

product_bp = Blueprint('product', __name__)


@product_bp.route('/list')
@product_bp.route('/list/<int:category_id>')
def list(category_id=None):
    """商品列表"""
    page = request.args.get('page', 1, type=int)
    sort = request.args.get('sort', 'newest')

    query = Product.query.filter_by(status=ProductStatus.ON_SALE).options(selectinload(Product.images))

    if category_id:
        query = query.filter_by(category_id=category_id)
        category = Category.query.get_or_404(category_id)
    else:
        category = None

    # 排序
    if sort == 'newest':
        query = query.order_by(Product.created_at.desc())
    elif sort == 'price_asc':
        query = query.order_by(Product.price.asc())
    elif sort == 'price_desc':
        query = query.order_by(Product.price.desc())
    elif sort == 'popular':
        query = query.order_by(Product.view_count.desc())

    per_page = current_app.config.get('PRODUCTS_PER_PAGE', 12)
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)

    categories = get_root_categories()

    return render_template('product/list.html',
                           products=pagination.items,
                           pagination=pagination,
                           current_category=category,
                           categories=categories,
                           sort=sort)


@product_bp.route('/<int:id>')
def detail(id):
    """商品详情"""
    product = Product.query.options(selectinload(Product.images)).get_or_404(id)

    # 增加浏览量（排除卖家自己）
    if not current_user.is_authenticated or current_user.id != product.user_id:
        product.increment_view()

    # 获取同类商品推荐
    related_products = Product.query.filter(
        Product.category_id == product.category_id,
        Product.id != product.id,
        Product.status == ProductStatus.ON_SALE
    ).options(selectinload(Product.images)).order_by(Product.created_at.desc()).limit(4).all()

    return render_template('product/detail.html',
                           product=product,
                           related_products=related_products,
                           is_favorited=product.is_favorited_by(current_user))


@product_bp.route('/publish', methods=['GET', 'POST'])
@login_required
@limiter.limit("20 per hour")
def publish():
    """发布商品"""
    if not current_user.is_verified:
        flash('请先验证邮箱后再发布商品', 'warning')
        return redirect(url_for('user.profile'))

    form = ProductForm()
    form.category_id.choices = [
        (c.id, c.name) for c in get_root_categories()
    ]

    if form.validate_on_submit():
        title = sanitize_input(form.title.data)
        description = sanitize_input(form.description.data)
        location = sanitize_input(form.location.data)
        contact_info = sanitize_input(form.contact_info.data)

        hits = []
        hits.extend(find_prohibited_keywords(title))
        hits.extend(find_prohibited_keywords(description))
        hits.extend(find_prohibited_keywords(location))
        hits.extend(find_prohibited_keywords(contact_info))
        hits = sorted(set([h for h in hits if h]))
        if hits:
            flash(f"内容包含敏感关键词：{', '.join(hits[:5])}", 'danger')
            return render_template('product/publish.html', form=form)

        product = Product(
            title=title,
            description=description,
            price=form.price.data,
            original_price=form.original_price.data,
            category_id=form.category_id.data,
            condition=form.condition.data,
            location=location,
            contact_info=contact_info,
            user_id=current_user.id,
            status=ProductStatus.ON_SALE
        )
        db.session.add(product)
        db.session.flush()  # 获取 product.id

        # 处理图片上传
        images = request.files.getlist('images')
        for i, image in enumerate(images):
            if image and allowed_file(image.filename):
                filename = save_image(image, 'products')
                if filename:
                    product_image = ProductImage(
                        product_id=product.id,
                        image_url=filename,
                        is_cover=(i == 0),
                        sort_order=i
                    )
                    db.session.add(product_image)

        db.session.commit()
        enqueue_index_product(product.id)
        flash('商品发布成功！', 'success')
        return redirect(url_for('product.detail', id=product.id))

    return render_template('product/publish.html', form=form)


@product_bp.route('/edit/<int:id>', methods=['GET', 'POST'])
@login_required
@limiter.limit("60 per hour")
def edit(id):
    """编辑商品"""
    product = Product.query.get_or_404(id)

    if product.user_id != current_user.id and not current_user.is_admin:
        flash('您没有权限编辑此商品', 'danger')
        return redirect(url_for('product.detail', id=id))

    form = ProductForm(obj=product)
    form.category_id.choices = [
        (c.id, c.name) for c in get_root_categories()
    ]

    if form.validate_on_submit():
        title = sanitize_input(form.title.data)
        description = sanitize_input(form.description.data)
        location = sanitize_input(form.location.data)
        contact_info = sanitize_input(form.contact_info.data)

        hits = []
        hits.extend(find_prohibited_keywords(title))
        hits.extend(find_prohibited_keywords(description))
        hits.extend(find_prohibited_keywords(location))
        hits.extend(find_prohibited_keywords(contact_info))
        hits = sorted(set([h for h in hits if h]))
        if hits:
            flash(f"内容包含敏感关键词：{', '.join(hits[:5])}", 'danger')
            return render_template('product/edit.html', form=form, product=product)

        product.title = title
        product.description = description
        product.price = form.price.data
        product.original_price = form.original_price.data
        product.category_id = form.category_id.data
        product.condition = form.condition.data
        product.location = location
        product.contact_info = contact_info

        # 处理新上传的图片
        images = request.files.getlist('images')
        has_new_images = any(img and img.filename for img in images)
        if has_new_images:
            # 获取当前最大排序
            max_order = db.session.query(db.func.max(ProductImage.sort_order)).filter_by(product_id=product.id).scalar() or -1

            for i, image in enumerate(images):
                if image and allowed_file(image.filename):
                    filename = save_image(image, 'products')
                    if filename:
                        product_image = ProductImage(
                            product_id=product.id,
                            image_url=filename,
                            is_cover=False,
                            sort_order=max_order + i + 1
                        )
                        db.session.add(product_image)

        db.session.commit()
        enqueue_index_product(product.id)
        flash('商品更新成功！', 'success')
        return redirect(url_for('product.detail', id=product.id))

    return render_template('product/edit.html', form=form, product=product)


@product_bp.route('/delete/<int:id>', methods=['POST'])
@login_required
def delete(id):
    """删除商品"""
    product = Product.query.get_or_404(id)

    if product.user_id != current_user.id and not current_user.is_admin:
        flash('您没有权限删除此商品', 'danger')
        return redirect(url_for('product.detail', id=id))

    db.session.delete(product)
    db.session.commit()
    enqueue_delete_product(product.id)
    flash('商品已删除', 'success')
    return redirect(url_for('user.my_products'))


@product_bp.route('/toggle-status/<int:id>', methods=['POST'])
@login_required
@limiter.limit("60 per hour")
def toggle_status(id):
    """切换商品状态（上架/下架）"""
    product = Product.query.get_or_404(id)

    if product.user_id != current_user.id and not current_user.is_admin:
        return jsonify({'success': False, 'message': '没有权限'}), 403

    if product.status == ProductStatus.ON_SALE:
        product.status = ProductStatus.OFF_SHELF
        message = '商品已下架'
    elif product.status == ProductStatus.OFF_SHELF:
        product.status = ProductStatus.ON_SALE
        message = '商品已上架'
    else:
        return jsonify({'success': False, 'message': '当前状态不允许操作'}), 400

    db.session.commit()
    enqueue_index_product(product.id)
    return jsonify({'success': True, 'message': message, 'status': product.status})


@product_bp.route('/favorite/<int:id>', methods=['POST'])
@login_required
@limiter.limit("120 per hour")
def favorite(id):
    """收藏/取消收藏"""
    product = Product.query.get_or_404(id)

    _, is_favorited = Favorite.toggle(current_user.id, product.id)

    return jsonify({
        'success': True,
        'is_favorited': is_favorited,
        'favorite_count': product.favorite_count
    })


@product_bp.route('/report/<int:id>', methods=['GET', 'POST'])
@login_required
@limiter.limit("10 per day")
def report(id):
    """举报商品"""
    product = Product.query.get_or_404(id)

    if product.user_id == current_user.id:
        flash('不能举报自己的商品', 'warning')
        return redirect(url_for('product.detail', id=id))

    form = ReportForm()
    if form.validate_on_submit():
        hits = sorted(set(find_prohibited_keywords(sanitize_input(form.description.data))))
        if hits:
            flash(f"内容包含敏感关键词：{', '.join(hits[:5])}", 'danger')
            return render_template('product/report.html', form=form, product=product)

        report = Report(
            reporter_id=current_user.id,
            product_id=product.id,
            reason=form.reason.data,
            description=sanitize_input(form.description.data)
        )
        db.session.add(report)
        db.session.commit()
        flash('举报已提交，我们会尽快处理', 'success')
        return redirect(url_for('product.detail', id=id))

    return render_template('product/report.html', form=form, product=product)


@product_bp.route('/delete-image/<int:id>', methods=['POST'])
@login_required
def delete_image(id):
    """删除商品图片"""
    image = ProductImage.query.get_or_404(id)
    product = image.product

    if product.user_id != current_user.id and not current_user.is_admin:
        return jsonify({'success': False, 'message': '没有权限'}), 403

    # 确保至少保留一张图片
    image_count = db.session.query(ProductImage.id).filter_by(product_id=product.id).count()
    if image_count <= 1:
        return jsonify({'success': False, 'message': '至少保留一张图片'}), 400

    # 如果删除的是封面，设置新封面
    was_cover = image.is_cover
    db.session.delete(image)
    db.session.flush()

    if was_cover:
        new_cover = ProductImage.query.filter_by(product_id=product.id).order_by(ProductImage.sort_order).first()
        if new_cover:
            new_cover.is_cover = True

    db.session.commit()
    return jsonify({'success': True})
