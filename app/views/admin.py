"""
管理后台视图
使用独立的 session 认证，与前台用户登录分离
"""
import os
from io import BytesIO
from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify, session, g, current_app, send_from_directory, send_file
from functools import wraps
from sqlalchemy.orm import selectinload
from ..extensions import db, limiter
from ..models.user import User
from ..models.product import Product, ProductStatus
from ..models.category import Category
from ..models.order import Order
from ..models.report import Report, ReportStatus
from sqlalchemy import func
from datetime import datetime, timedelta
from ..utils.helpers import invalidate_root_categories_cache
from ..utils.search import enqueue_index_product
from ..utils.audit import log_admin_action
from ..models.audit_log import AdminActionLog

admin_bp = Blueprint('admin', __name__)

# 管理员 session key（独立于前台用户登录）
ADMIN_SESSION_KEY = 'admin_user_id'


def get_admin_user():
    """获取当前管理员用户"""
    admin_id = session.get(ADMIN_SESSION_KEY)
    if admin_id:
        return db.session.get(User, admin_id)
    return None


@admin_bp.before_request
def load_admin_user():
    """在每个请求前加载管理员用户"""
    g.admin_user = get_admin_user()


@admin_bp.context_processor
def inject_admin_user():
    """注入管理员用户到模板"""
    return {'admin_user': g.admin_user}


def admin_required(f):
    """管理员权限装饰器 - 使用独立session"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not g.admin_user or not g.admin_user.is_admin:
            flash('请先登录管理后台', 'warning')
            return redirect(url_for('admin.login'))
        return f(*args, **kwargs)
    return decorated_function


@admin_bp.route('/private/idcards/<path:filename>')
@admin_required
def idcard_file(filename):
    """受保护的身份证图片访问（避免公开暴露在 /static 下）"""
    base_dir = current_app.config.get('PRIVATE_UPLOAD_FOLDER', 'instance/private_uploads')
    directory = os.path.join(base_dir, 'idcards')

    if filename.endswith('.enc'):
        from ..utils.crypto import decrypt_bytes
        from werkzeug.utils import safe_join

        file_path = safe_join(directory, filename)
        if not file_path:
            return ('Not Found', 404)
        if not os.path.exists(file_path):
            return ('Not Found', 404)
        with open(file_path, 'rb') as f:
            token = f.read()
        data = decrypt_bytes(token)
        if data is None:
            return ('Not Found', 404)

        original_name = filename[:-4]  # strip .enc
        ext = original_name.rsplit('.', 1)[-1].lower() if '.' in original_name else ''
        mimetype_map = {
            'jpg': 'image/jpeg',
            'jpeg': 'image/jpeg',
            'png': 'image/png',
            'gif': 'image/gif',
            'webp': 'image/webp',
        }
        mimetype = mimetype_map.get(ext, 'application/octet-stream')
        response = send_file(BytesIO(data), mimetype=mimetype, download_name=original_name, conditional=True)
    else:
        response = send_from_directory(directory, filename, conditional=True)

    response.headers['Cache-Control'] = 'no-store'
    return response


@admin_bp.route('/login', methods=['GET', 'POST'])
@limiter.limit("10 per minute")
def login():
    """管理员登录"""
    # 如果已登录管理员，直接跳转
    if g.admin_user and g.admin_user.is_admin:
        return redirect(url_for('admin.dashboard'))

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')

        if not username or not password:
            flash('请输入用户名和密码', 'danger')
            return render_template('admin/login.html')

        user = User.query.filter(
            (User.username == username) | (User.email == username)
        ).first()

        if user and user.check_password(password):
            if not user.is_admin:
                flash('您不是管理员，无法登录后台', 'danger')
                return render_template('admin/login.html')

            if not user.is_active:
                flash('您的账号已被禁用', 'danger')
                return render_template('admin/login.html')

            # 设置管理员 session（独立于前台）
            session[ADMIN_SESSION_KEY] = user.id
            flash(f'欢迎回来，{user.username}！', 'success')
            return redirect(url_for('admin.dashboard'))
        else:
            flash('用户名或密码错误', 'danger')

    return render_template('admin/login.html')


@admin_bp.route('/logout')
def logout():
    """管理员登出（不影响前台登录状态）"""
    session.pop(ADMIN_SESSION_KEY, None)
    flash('已退出管理后台', 'info')
    return redirect(url_for('admin.login'))


@admin_bp.route('/')
@admin_required
def dashboard():
    """控制台"""
    # 统计数据
    today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    stats = {
        'user_count': User.query.count(),
        'product_count': Product.query.count(),
        'order_count': Order.query.count(),
        'today_orders': Order.query.filter(
            Order.created_at >= today_start
        ).count(),
    }

    # 待处理事项
    pending = {
        'reports': Report.query.filter_by(status=ReportStatus.PENDING).count(),
        'products': Product.query.filter_by(status=ProductStatus.PENDING).count(),
        'verifications': User.query.filter_by(real_verify_status='pending').count(),
    }

    # 最近7天订单趋势
    today = datetime.utcnow().date()
    order_trend = []
    for i in range(6, -1, -1):
        date = today - timedelta(days=i)
        count = Order.query.filter(
            func.date(Order.created_at) == date
        ).count()
        order_trend.append({
            'date': date.strftime('%m-%d'),
            'count': count
        })

    # 最新用户
    recent_users = User.query.order_by(User.created_at.desc()).limit(5).all()

    # 最新订单
    recent_orders = Order.query.order_by(Order.created_at.desc()).limit(5).all()

    return render_template('admin/dashboard.html',
                           stats=stats,
                           pending=pending,
                           order_trend=order_trend,
                           recent_users=recent_users,
                           recent_orders=recent_orders)


@admin_bp.route('/users')
@admin_required
def users():
    """用户管理"""
    page = request.args.get('page', 1, type=int)
    keyword = request.args.get('keyword', '')

    query = User.query

    if keyword:
        query = query.filter(
            User.username.contains(keyword) |
            User.email.contains(keyword)
        )

    pagination = query.order_by(User.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False
    )

    return render_template('admin/users.html',
                           users=pagination.items,
                           pagination=pagination,
                           keyword=keyword)


@admin_bp.route('/users/<int:id>/toggle-status', methods=['POST'])
@admin_required
def toggle_user_status(id):
    """切换用户状态"""
    user = User.query.get_or_404(id)

    if user.id == g.admin_user.id:
        return jsonify({'success': False, 'message': '不能禁用自己'}), 400

    user.is_active = not user.is_active
    log_admin_action('toggle_user_status', target_type='user', target_id=user.id, meta={'is_active': user.is_active})
    db.session.commit()

    return jsonify({
        'success': True,
        'is_active': user.is_active,
        'message': '用户已启用' if user.is_active else '用户已禁用'
    })


@admin_bp.route('/products')
@admin_required
def products():
    """商品管理"""
    page = request.args.get('page', 1, type=int)
    status = request.args.get('status', '')
    keyword = request.args.get('keyword', '')

    query = Product.query.options(selectinload(Product.images))

    if status:
        query = query.filter_by(status=status)

    if keyword:
        query = query.filter(Product.title.contains(keyword))

    pagination = query.order_by(Product.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False
    )

    return render_template('admin/products.html',
                           products=pagination.items,
                           pagination=pagination,
                           status=status,
                           keyword=keyword)


@admin_bp.route('/products/<int:id>/audit', methods=['POST'])
@admin_required
def audit_product(id):
    """审核商品"""
    product = Product.query.get_or_404(id)
    data = request.get_json(silent=True) or {}
    action = data.get('action')  # approve 或 reject

    if action == 'approve':
        product.status = ProductStatus.ON_SALE
        message = '商品已通过审核'
    elif action == 'reject':
        product.status = ProductStatus.OFF_SHELF
        message = '商品已下架'
    else:
        return jsonify({'success': False, 'message': '无效操作'}), 400

    log_admin_action('audit_product', target_type='product', target_id=product.id, meta={'action': action})
    db.session.commit()
    enqueue_index_product(product.id)
    return jsonify({'success': True, 'message': message})


@admin_bp.route('/categories')
@admin_required
def categories():
    """分类管理"""
    categories = Category.query.filter_by(parent_id=None).order_by(Category.sort_order).all()
    return render_template('admin/categories.html', categories=categories)


@admin_bp.route('/categories/add', methods=['POST'])
@admin_required
def add_category():
    """添加分类"""
    name = request.form.get('name')
    icon = request.form.get('icon', '')
    sort_order = request.form.get('sort_order', 0, type=int)

    if not name:
        flash('分类名称不能为空', 'danger')
        return redirect(url_for('admin.categories'))

    category = Category(name=name, icon=icon, sort_order=sort_order)
    db.session.add(category)
    log_admin_action('add_category', target_type='category', target_id=None, meta={'name': name, 'icon': icon, 'sort_order': sort_order})
    db.session.commit()
    invalidate_root_categories_cache()

    flash('分类添加成功', 'success')
    return redirect(url_for('admin.categories'))


@admin_bp.route('/categories/<int:id>/edit', methods=['POST'])
@admin_required
def edit_category(id):
    """编辑分类"""
    category = Category.query.get_or_404(id)

    category.name = request.form.get('name', category.name)
    category.icon = request.form.get('icon', category.icon)
    category.sort_order = request.form.get('sort_order', category.sort_order, type=int)
    category.is_active = request.form.get('is_active') == 'on'

    log_admin_action('edit_category', target_type='category', target_id=category.id, meta={'name': category.name, 'sort_order': category.sort_order, 'is_active': category.is_active})
    db.session.commit()
    invalidate_root_categories_cache()
    flash('分类更新成功', 'success')
    return redirect(url_for('admin.categories'))


@admin_bp.route('/categories/<int:id>/delete', methods=['POST'])
@admin_required
def delete_category(id):
    """删除分类"""
    category = Category.query.get_or_404(id)

    if category.products.count() > 0:
        return jsonify({'success': False, 'message': '该分类下有商品，无法删除'}), 400

    log_admin_action('delete_category', target_type='category', target_id=category.id, meta={'name': category.name})
    db.session.delete(category)
    db.session.commit()
    invalidate_root_categories_cache()
    return jsonify({'success': True, 'message': '分类已删除'})


@admin_bp.route('/reports')
@admin_required
def reports():
    """举报管理"""
    page = request.args.get('page', 1, type=int)
    status = request.args.get('status', '')

    query = Report.query.options(selectinload(Report.product).selectinload(Product.images))

    if status:
        query = query.filter_by(status=status)

    pagination = query.order_by(Report.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False
    )

    return render_template('admin/reports.html',
                           reports=pagination.items,
                           pagination=pagination,
                           status=status)


@admin_bp.route('/reports/<int:id>/process', methods=['POST'])
@admin_required
def process_report(id):
    """处理举报"""
    report = Report.query.get_or_404(id)
    data = request.get_json(silent=True) or {}
    action = data.get('action')  # process 或 reject
    result = data.get('result', '')

    if action == 'process':
        report.process(g.admin_user.id, result)
        # 可选：下架商品
        if data.get('off_shelf'):
            report.product.status = ProductStatus.OFF_SHELF
        log_admin_action('process_report', target_type='report', target_id=report.id, meta={'action': action, 'result': result, 'off_shelf': bool(data.get('off_shelf'))})
        db.session.commit()
        message = '举报已处理'
    elif action == 'reject':
        report.reject(g.admin_user.id, result)
        log_admin_action('process_report', target_type='report', target_id=report.id, meta={'action': action, 'result': result})
        db.session.commit()
        message = '举报已驳回'
    else:
        return jsonify({'success': False, 'message': '无效操作'}), 400

    return jsonify({'success': True, 'message': message})


@admin_bp.route('/orders')
@admin_required
def orders():
    """订单管理"""
    page = request.args.get('page', 1, type=int)
    status = request.args.get('status', '')

    query = Order.query.options(
        selectinload(Order.product).selectinload(Product.images),
        selectinload(Order.buyer),
        selectinload(Order.seller),
    )

    if status:
        query = query.filter_by(status=status)

    pagination = query.order_by(Order.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False
    )

    return render_template('admin/orders.html',
                           orders=pagination.items,
                           pagination=pagination,
                           status=status)


@admin_bp.route('/orders/<int:id>/detail')
@admin_required
def order_detail_api(id):
    """订单详情（供后台弹窗使用）"""
    order = Order.query.options(
        selectinload(Order.product).selectinload(Product.images),
        selectinload(Order.buyer),
        selectinload(Order.seller),
    ).get_or_404(id)

    return jsonify({
        'success': True,
        'order': {
            'id': order.id,
            'order_no': order.order_no,
            'status': order.status,
            'status_text': order.status_text,
            'amount': str(order.amount),
            'pay_method': order.pay_method,
            'pay_time': order.pay_time.strftime('%Y-%m-%d %H:%M:%S') if order.pay_time else None,
            'created_at': order.created_at.strftime('%Y-%m-%d %H:%M:%S') if order.created_at else None,
            'buyer_phone': order.buyer_phone,
            'buyer_address': order.buyer_address,
            'remark': order.remark,
            'buyer': {'id': order.buyer.id, 'username': order.buyer.username, 'email': order.buyer.email} if order.buyer else None,
            'seller': {'id': order.seller.id, 'username': order.seller.username, 'email': order.seller.email} if order.seller else None,
            'product': {
                'id': order.product.id,
                'title': order.product.title,
                'cover_image': order.product.cover_image,
            } if order.product else None,
        }
    })


@admin_bp.route('/orders/<int:id>/refund', methods=['POST'])
@admin_required
def refund_order(id):
    """后台手动退款（仅更新本地状态，不对接第三方支付）"""
    from ..models.order import Payment, PaymentStatus

    order = Order.query.get_or_404(id)

    if order.status != 'paid':
        return jsonify({'success': False, 'message': '仅已付款订单可退款'}), 400

    order.status = 'refunded'
    if order.product and order.product.status == ProductStatus.RESERVED:
        order.product.status = ProductStatus.ON_SALE

    payment = Payment(
        order_id=order.id,
        trade_no=f'manual_refund_{order.order_no}',
        amount=order.amount,
        pay_method=order.pay_method or 'unknown',
        status=PaymentStatus.REFUNDED,
        callback_data='manual_refund',
    )
    db.session.add(payment)
    log_admin_action('refund_order', target_type='order', target_id=order.id, meta={'order_no': order.order_no})
    db.session.commit()

    return jsonify({'success': True, 'message': '已标记为退款（本地）'})


@admin_bp.route('/audit-logs')
@admin_required
def audit_logs():
    """管理员审计日志"""
    page = request.args.get('page', 1, type=int)
    action = request.args.get('action', '')
    keyword = request.args.get('keyword', '')

    query = AdminActionLog.query.options(selectinload(AdminActionLog.admin))

    if action:
        query = query.filter_by(action=action)
    if keyword:
        query = query.filter(
            (AdminActionLog.action.contains(keyword)) |
            (AdminActionLog.target_type.contains(keyword)) |
            (AdminActionLog.ip.contains(keyword))
        )

    pagination = query.order_by(AdminActionLog.created_at.desc()).paginate(
        page=page, per_page=30, error_out=False
    )

    return render_template(
        'admin/audit_logs.html',
        logs=pagination.items,
        pagination=pagination,
        action=action,
        keyword=keyword,
    )


@admin_bp.route('/verifications')
@admin_required
def verifications():
    """实名认证审核列表"""
    page = request.args.get('page', 1, type=int)
    status = request.args.get('status', 'pending')  # 默认显示待审核

    query = User.query

    if status == 'pending':
        query = query.filter_by(real_verify_status='pending')
    elif status == 'approved':
        query = query.filter_by(real_verify_status='approved')
    elif status == 'rejected':
        query = query.filter_by(real_verify_status='rejected')
    elif status == 'all':
        query = query.filter(User.real_verify_status.in_(['pending', 'approved', 'rejected']))

    pagination = query.order_by(User.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False
    )

    # 统计各状态数量
    stats = {
        'pending': User.query.filter_by(real_verify_status='pending').count(),
        'approved': User.query.filter_by(real_verify_status='approved').count(),
        'rejected': User.query.filter_by(real_verify_status='rejected').count(),
    }

    return render_template('admin/verifications.html',
                           users=pagination.items,
                           pagination=pagination,
                           status=status,
                           stats=stats)


@admin_bp.route('/verifications/<int:id>')
@admin_required
def verification_detail(id):
    """实名认证详情"""
    user = User.query.get_or_404(id)

    if not user.real_name or not user.id_card:
        flash('该用户未提交实名认证', 'warning')
        return redirect(url_for('admin.verifications'))

    return render_template('admin/verification_detail.html', user=user)


@admin_bp.route('/verifications/<int:id>/approve', methods=['POST'])
@admin_required
def approve_verification(id):
    """通过实名认证"""
    user = User.query.get_or_404(id)

    if user.real_verify_status != 'pending':
        return jsonify({'success': False, 'message': '该申请不是待审核状态'}), 400

    user.real_verify_status = 'approved'
    user.is_real_verified = True
    user.real_verified_at = datetime.utcnow()
    user.real_verified_by = g.admin_user.id
    user.real_verify_reject_reason = None

    log_admin_action('approve_verification', target_type='user', target_id=user.id)
    db.session.commit()

    return jsonify({'success': True, 'message': '已通过实名认证'})


@admin_bp.route('/verifications/<int:id>/reject', methods=['POST'])
@admin_required
def reject_verification(id):
    """拒绝实名认证"""
    user = User.query.get_or_404(id)

    if user.real_verify_status != 'pending':
        return jsonify({'success': False, 'message': '该申请不是待审核状态'}), 400

    data = request.get_json(silent=True) or {}
    reason = data.get('reason', '信息不符合要求')

    user.real_verify_status = 'rejected'
    user.is_real_verified = False
    user.real_verify_reject_reason = reason
    user.real_verified_by = g.admin_user.id

    log_admin_action('reject_verification', target_type='user', target_id=user.id, meta={'reason': reason})
    db.session.commit()

    return jsonify({'success': True, 'message': '已拒绝实名认证'})
