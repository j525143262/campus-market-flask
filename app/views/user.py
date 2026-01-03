"""
用户中心视图
"""
import json
from io import BytesIO
from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user, logout_user
from sqlalchemy.orm import selectinload
from ..extensions import db
from ..models.user import User
from ..models.product import Product
from ..models.favorite import Favorite
from ..models.order import Order
from ..forms.auth import ChangePasswordForm, ProfileForm, RealNameVerifyForm
from ..utils.helpers import save_image
from ..utils.security import sanitize_input

user_bp = Blueprint('user', __name__)


@user_bp.route('/profile')
@login_required
def profile():
    """个人资料"""
    return render_template('user/profile.html')


@user_bp.route('/edit-profile', methods=['GET', 'POST'])
@login_required
def edit_profile():
    """编辑个人资料"""
    form = ProfileForm(obj=current_user)

    if form.validate_on_submit():
        current_user.username = sanitize_input(form.username.data)
        current_user.phone = sanitize_input(form.phone.data)
        current_user.student_id = sanitize_input(form.student_id.data)
        current_user.campus = sanitize_input(form.campus.data)
        current_user.bio = sanitize_input(form.bio.data)

        # 处理头像上传
        if form.avatar.data:
            filename = save_image(form.avatar.data, 'avatars')
            if filename:
                current_user.avatar = filename

        db.session.commit()
        flash('个人资料已更新', 'success')
        return redirect(url_for('user.profile'))

    return render_template('user/edit_profile.html', form=form)


@user_bp.route('/change-password', methods=['GET', 'POST'])
@login_required
def change_password():
    """修改密码"""
    form = ChangePasswordForm()

    if form.validate_on_submit():
        if current_user.check_password(form.old_password.data):
            current_user.set_password(form.new_password.data)
            db.session.commit()
            flash('密码修改成功', 'success')
            return redirect(url_for('user.profile'))
        else:
            flash('原密码错误', 'danger')

    return render_template('user/change_password.html', form=form)


@user_bp.route('/my-products')
@login_required
def my_products():
    """我发布的商品"""
    page = request.args.get('page', 1, type=int)
    status = request.args.get('status', '')

    query = Product.query.options(selectinload(Product.images)).filter_by(user_id=current_user.id)

    if status:
        query = query.filter_by(status=status)

    pagination = query.order_by(Product.created_at.desc()).paginate(
        page=page, per_page=12, error_out=False
    )

    return render_template('user/my_products.html',
                           products=pagination.items,
                           pagination=pagination,
                           status=status)


@user_bp.route('/my-favorites')
@login_required
def my_favorites():
    """我的收藏"""
    page = request.args.get('page', 1, type=int)

    pagination = Favorite.query.options(
        selectinload(Favorite.product).selectinload(Product.images)
    ).filter_by(user_id=current_user.id).order_by(Favorite.created_at.desc()).paginate(
        page=page, per_page=12, error_out=False
    )

    return render_template('user/my_favorites.html',
                           favorites=pagination.items,
                           pagination=pagination)


@user_bp.route('/my-orders')
@login_required
def my_orders():
    """我的订单"""
    page = request.args.get('page', 1, type=int)
    role = request.args.get('role', 'buyer')  # buyer 或 seller
    status = request.args.get('status', '')

    if role == 'buyer':
        query = Order.query.filter_by(buyer_id=current_user.id)
    else:
        query = Order.query.filter_by(seller_id=current_user.id)

    if status:
        query = query.filter_by(status=status)

    pagination = query.options(
        selectinload(Order.product).selectinload(Product.images),
        selectinload(Order.buyer),
        selectinload(Order.seller),
    ).order_by(Order.created_at.desc()).paginate(
        page=page, per_page=10, error_out=False
    )

    return render_template('user/my_orders.html',
                           orders=pagination.items,
                           pagination=pagination,
                           role=role,
                           status=status)


@user_bp.route('/order/<int:id>')
@login_required
def order_detail(id):
    """订单详情"""
    order = Order.query.options(
        selectinload(Order.product).selectinload(Product.images),
        selectinload(Order.buyer),
        selectinload(Order.seller),
    ).get_or_404(id)

    if order.buyer_id != current_user.id and order.seller_id != current_user.id:
        flash('您没有权限查看此订单', 'danger')
        return redirect(url_for('user.my_orders'))

    return render_template('order/detail.html', order=order)


@user_bp.route('/public/<int:id>')
def public_profile(id):
    """公开个人主页"""
    user = User.query.get_or_404(id)

    if not user.is_active:
        flash('该用户不存在', 'danger')
        return redirect(url_for('main.index'))

    page = request.args.get('page', 1, type=int)
    from ..models.product import ProductStatus

    pagination = Product.query.options(selectinload(Product.images)).filter_by(
        user_id=user.id,
        status=ProductStatus.ON_SALE
    ).order_by(Product.created_at.desc()).paginate(
        page=page, per_page=12, error_out=False
    )

    return render_template('user/public_profile.html',
                           user=user,
                           products=pagination.items,
                           pagination=pagination)


@user_bp.route('/verify', methods=['GET', 'POST'])
@login_required
def real_name_verify():
    """实名认证"""
    # 已认证用户跳转
    if current_user.is_real_verified:
        flash('您已完成实名认证', 'info')
        return redirect(url_for('user.profile'))

    # 待审核状态
    if current_user.real_verify_status == 'pending':
        flash('您的实名认证正在审核中，请耐心等待', 'info')
        return redirect(url_for('user.profile'))

    form = RealNameVerifyForm()

    if form.validate_on_submit():
        # 保存身份证照片
        front_filename = save_image(form.id_card_front.data, 'idcards')
        back_filename = save_image(form.id_card_back.data, 'idcards')

        if front_filename and back_filename:
            current_user.real_name = sanitize_input(form.real_name.data)
            current_user.id_card = sanitize_input(form.id_card.data)
            current_user.id_card_front = front_filename
            current_user.id_card_back = back_filename
            current_user.real_verify_status = 'pending'  # 设置为待审核
            current_user.real_verify_reject_reason = None  # 清除之前的拒绝原因

            db.session.commit()
            flash('实名认证申请已提交，请等待管理员审核', 'success')
            return redirect(url_for('user.profile'))
        else:
            flash('图片上传失败，请重试', 'danger')

    return render_template('user/verify.html', form=form)


@user_bp.route('/data-export')
@login_required
def data_export():
    """个人数据导出（页面）"""
    return render_template('user/data_export.html')


@user_bp.route('/data-export/download')
@login_required
def data_export_download():
    """个人数据导出（下载 JSON）"""
    buy_orders = Order.query.options(
        selectinload(Order.product),
        selectinload(Order.seller),
    ).filter_by(buyer_id=current_user.id).order_by(Order.created_at.desc()).limit(200).all()

    sell_orders = Order.query.options(
        selectinload(Order.product),
        selectinload(Order.buyer),
    ).filter_by(seller_id=current_user.id).order_by(Order.created_at.desc()).limit(200).all()

    favorites = Favorite.query.options(
        selectinload(Favorite.product),
    ).filter_by(user_id=current_user.id).order_by(Favorite.created_at.desc()).limit(500).all()

    data = {
        "user": {
            "id": current_user.id,
            "username": current_user.username,
            "email": current_user.email,
            "phone": current_user.phone,
            "student_id": current_user.student_id,
            "campus": current_user.campus,
            "bio": current_user.bio,
            "is_verified": current_user.is_verified,
            "is_real_verified": current_user.is_real_verified,
            "real_verify_status": current_user.real_verify_status,
            "created_at": current_user.created_at.isoformat() if current_user.created_at else None,
            "last_login": current_user.last_login.isoformat() if current_user.last_login else None,
        },
        "orders": {
            "buy": [
                {
                    "order_no": o.order_no,
                    "status": o.status,
                    "amount": str(o.amount),
                    "pay_method": o.pay_method,
                    "pay_time": o.pay_time.isoformat() if o.pay_time else None,
                    "created_at": o.created_at.isoformat() if o.created_at else None,
                    "product": {"id": o.product.id, "title": o.product.title} if o.product else None,
                    "seller": {"id": o.seller.id, "username": o.seller.username} if o.seller else None,
                }
                for o in buy_orders
            ],
            "sell": [
                {
                    "order_no": o.order_no,
                    "status": o.status,
                    "amount": str(o.amount),
                    "pay_method": o.pay_method,
                    "pay_time": o.pay_time.isoformat() if o.pay_time else None,
                    "created_at": o.created_at.isoformat() if o.created_at else None,
                    "product": {"id": o.product.id, "title": o.product.title} if o.product else None,
                    "buyer": {"id": o.buyer.id, "username": o.buyer.username} if o.buyer else None,
                }
                for o in sell_orders
            ],
        },
        "favorites": [
            {
                "product": {"id": f.product.id, "title": f.product.title} if f.product else None,
                "created_at": f.created_at.isoformat() if f.created_at else None,
            }
            for f in favorites
        ],
    }

    payload = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
    buf = BytesIO(payload)
    filename = f"user_export_{current_user.id}.json"
    return (
        buf.getvalue(),
        200,
        {
            "Content-Type": "application/json; charset=utf-8",
            "Content-Disposition": f'attachment; filename="{filename}"',
        },
    )


@user_bp.route('/deactivate', methods=['GET', 'POST'])
@login_required
def deactivate():
    """账号停用（自助）"""
    if request.method == 'POST':
        current_user.is_active = False
        db.session.commit()
        logout_user()
        flash('账号已停用，如需恢复请联系管理员', 'info')
        return redirect(url_for('main.index'))

    return render_template('user/deactivate.html')
