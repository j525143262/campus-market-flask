"""
订单与支付流程（最小可用商业模板实现）
"""

from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from sqlalchemy.orm import selectinload

from ..extensions import db, limiter
from ..forms.order import OrderCreateForm, OrderPayForm
from ..models.order import Order, OrderStatus
from ..models.product import Product, ProductStatus
from ..utils.security import sanitize_input
from ..utils.payments import get_provider, create_payment, mark_payment_success


order_bp = Blueprint('order', __name__)


def _get_order_for_current_user(order_id: int) -> Order:
    order = Order.query.options(
        selectinload(Order.product).selectinload(Product.images),
        selectinload(Order.buyer),
        selectinload(Order.seller),
    ).get_or_404(order_id)

    if order.buyer_id != current_user.id and order.seller_id != current_user.id and not current_user.is_admin:
        return None
    return order


@order_bp.route('/create/<int:product_id>', methods=['GET', 'POST'])
@login_required
@limiter.limit("20 per hour")
def create(product_id):
    product = Product.query.options(selectinload(Product.images)).get_or_404(product_id)

    if product.user_id == current_user.id:
        flash('不能购买自己的商品', 'warning')
        return redirect(url_for('product.detail', id=product.id))

    if product.status != ProductStatus.ON_SALE:
        flash('该商品当前不可购买', 'warning')
        return redirect(url_for('product.detail', id=product.id))

    form = OrderCreateForm()
    if form.validate_on_submit():
        # 并发保护：仅当商品仍是 on_sale 时才原子性锁定为 reserved
        updated = Product.query.filter(
            Product.id == product.id,
            Product.status == ProductStatus.ON_SALE,
        ).update(
            {Product.status: ProductStatus.RESERVED},
            synchronize_session=False,
        )
        if updated != 1:
            db.session.rollback()
            flash('该商品已被其他用户下单，请刷新后重试', 'warning')
            return redirect(url_for('product.detail', id=product.id))

        order = Order(
            order_no=Order.generate_order_no(),
            product_id=product.id,
            buyer_id=current_user.id,
            seller_id=product.user_id,
            amount=product.price,
            status=OrderStatus.PENDING,
            buyer_phone=sanitize_input(form.buyer_phone.data),
            buyer_address=sanitize_input(form.buyer_address.data),
            remark=sanitize_input(form.remark.data),
        )
        db.session.add(order)

        db.session.commit()
        flash('订单已创建，请完成支付', 'success')
        return redirect(url_for('order.pay', id=order.id))

    return render_template('order/create.html', product=product, form=form)


@order_bp.route('/<int:id>')
@login_required
def detail(id):
    order = _get_order_for_current_user(id)
    if order is None:
        flash('您没有权限查看此订单', 'danger')
        return redirect(url_for('user.my_orders'))
    return render_template('order/detail.html', order=order)


@order_bp.route('/<int:id>/pay', methods=['GET', 'POST'])
@login_required
@limiter.limit("60 per hour")
def pay(id):
    order = _get_order_for_current_user(id)
    if order is None or order.buyer_id != current_user.id:
        flash('您没有权限支付此订单', 'danger')
        return redirect(url_for('user.my_orders'))

    if not order.can_pay:
        flash('该订单当前不可支付', 'warning')
        return redirect(url_for('order.detail', id=order.id))

    form = OrderPayForm()
    if form.validate_on_submit():
        pay_method = form.pay_method.data
        provider = get_provider(pay_method)

        if pay_method == 'mock' and not provider.is_configured():
            flash('模拟支付未启用', 'danger')
            return redirect(url_for('order.pay', id=order.id))

        payment = create_payment(order, pay_method=pay_method)
        db.session.commit()

        init = provider.init_payment(order, payment)

        # 模拟支付：直接标记成功
        if pay_method == 'mock':
            mark_payment_success(order, payment, trade_no=f"mock_{order.order_no}", raw={"mock": True})
            flash('模拟支付成功', 'success')
            return redirect(url_for('order.detail', id=order.id))

        if init.pay_url:
            return redirect(init.pay_url)

        flash(init.message or '支付初始化失败', 'danger')

    return render_template('order/pay.html', order=order, form=form)


@order_bp.route('/<int:id>/cancel', methods=['POST'])
@login_required
@limiter.limit("60 per hour")
def cancel(id):
    order = _get_order_for_current_user(id)
    if order is None or order.buyer_id != current_user.id:
        return jsonify({'success': False, 'message': '没有权限'}), 403

    if order.status != OrderStatus.PENDING:
        return jsonify({'success': False, 'message': '该订单不可取消'}), 400

    order.status = OrderStatus.CANCELLED
    # 释放商品锁
    if order.product and order.product.status == ProductStatus.RESERVED:
        order.product.status = ProductStatus.ON_SALE
    db.session.commit()
    return jsonify({'success': True, 'message': '订单已取消'})


@order_bp.route('/<int:id>/confirm', methods=['POST'])
@login_required
@limiter.limit("30 per hour")
def confirm(id):
    order = _get_order_for_current_user(id)
    if order is None or order.buyer_id != current_user.id:
        return jsonify({'success': False, 'message': '没有权限'}), 403

    if order.status != OrderStatus.SHIPPED:
        return jsonify({'success': False, 'message': '该订单当前不可确认完成'}), 400

    order.complete()
    return jsonify({'success': True, 'message': '订单已完成'})


@order_bp.route('/<int:id>/ship', methods=['POST'])
@login_required
@limiter.limit("30 per hour")
def ship(id):
    order = _get_order_for_current_user(id)
    if order is None or order.seller_id != current_user.id:
        return jsonify({'success': False, 'message': '没有权限'}), 403

    if order.status != OrderStatus.PAID:
        return jsonify({'success': False, 'message': '该订单当前不可交付/发货'}), 400

    data = request.get_json(silent=True) if request.is_json else (request.form or {})
    provider_name = (data.get('provider') or data.get('logistics_provider') or 'manual').strip()
    tracking_no = (data.get('tracking_no') or data.get('tracking') or '').strip()

    if provider_name and provider_name != 'manual':
        from ..models.shipment import Shipment, ShipmentStatus
        from ..utils.logistics import get_logistics_provider

        provider = get_logistics_provider(provider_name)
        if tracking_no:
            db.session.add(
                Shipment(
                    order_id=order.id,
                    provider=provider.name,
                    tracking_no=tracking_no,
                    status=ShipmentStatus.CREATED,
                )
            )
        else:
            tmp = Shipment(
                order_id=order.id,
                provider=provider.name,
                tracking_no='__pending__',
                status=ShipmentStatus.PENDING,
            )
            db.session.add(tmp)
            db.session.flush()
            init = provider.create_shipment(tmp)
            if init.tracking_no:
                tmp.tracking_no = init.tracking_no
                tmp.status = ShipmentStatus.CREATED
            else:
                db.session.rollback()
                return jsonify({'success': False, 'message': init.message or '未获取快递单号'}), 400

    order.status = OrderStatus.SHIPPED
    db.session.commit()
    return jsonify({'success': True, 'message': '已标记为已交付/发货'})
