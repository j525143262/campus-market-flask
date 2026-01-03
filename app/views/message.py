"""
私信视图
"""
from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from sqlalchemy import func
from sqlalchemy.orm import selectinload
from ..extensions import db, limiter
from ..models.message import Message
from ..models.user import User
from ..models.product import Product
from ..utils.security import sanitize_input
from ..utils.moderation import find_prohibited_keywords

message_bp = Blueprint('message', __name__)


@message_bp.route('/')
@login_required
def index():
    """私信列表（会话列表）"""
    conversations = Message.get_conversations(current_user.id)

    # 获取每个会话的对方用户信息
    other_user_ids = {
        (msg.receiver_id if msg.sender_id == current_user.id else msg.sender_id)
        for msg in conversations
    }

    users = User.query.filter(User.id.in_(other_user_ids)).all() if other_user_ids else []
    user_map = {u.id: u for u in users}

    unread_map = {}
    if other_user_ids:
        unread_rows = db.session.query(
            Message.sender_id,
            func.count(Message.id)
        ).filter(
            Message.receiver_id == current_user.id,
            Message.is_read.is_(False),
            Message.sender_id.in_(other_user_ids),
        ).group_by(Message.sender_id).all()
        unread_map = {sender_id: count for sender_id, count in unread_rows}

    conversation_list = []
    for msg in conversations:
        other_user_id = msg.receiver_id if msg.sender_id == current_user.id else msg.sender_id
        other_user = user_map.get(other_user_id)
        if other_user is None:
            continue

        conversation_list.append({
            'user': other_user,
            'last_message': msg,
            'unread_count': unread_map.get(other_user_id, 0)
        })

    return render_template('message/index.html', conversations=conversation_list)


@message_bp.route('/chat/<int:user_id>')
@login_required
def chat(user_id):
    """与某用户的聊天"""
    other_user = User.query.get_or_404(user_id)

    if other_user.id == current_user.id:
        flash('不能与自己聊天', 'warning')
        return redirect(url_for('message.index'))

    # 标记消息为已读
    Message.mark_as_read(user_id, current_user.id)

    # 获取聊天记录
    messages = Message.get_conversation(current_user.id, user_id, limit=100)
    messages.reverse()  # 按时间正序

    # 获取关联商品（如果有）
    product_id = request.args.get('product_id', type=int)
    product = (
        Product.query.options(selectinload(Product.images)).get(product_id)
        if product_id else None
    )

    return render_template('message/chat.html',
                           other_user=other_user,
                           messages=messages,
                           product=product)


@message_bp.route('/send', methods=['POST'])
@login_required
@limiter.limit("60 per minute")
def send():
    """发送消息（API）"""
    data = request.get_json(silent=True) or {}

    receiver_id = data.get('receiver_id')
    content = data.get('content', '').strip()
    product_id = data.get('product_id')

    try:
        receiver_id = int(receiver_id)
    except (TypeError, ValueError):
        receiver_id = None

    if product_id is not None:
        try:
            product_id = int(product_id)
        except (TypeError, ValueError):
            product_id = None

    content = sanitize_input(content)
    if not receiver_id or not content:
        return jsonify({'success': False, 'message': '参数错误'}), 400
    if len(content) > 1000:
        return jsonify({'success': False, 'message': '消息过长'}), 400

    hits = sorted(set(find_prohibited_keywords(content)))
    if hits:
        return jsonify({'success': False, 'message': '消息包含敏感内容'}), 400

    receiver = db.session.get(User, receiver_id)
    if not receiver:
        return jsonify({'success': False, 'message': '用户不存在'}), 404

    if receiver.id == current_user.id:
        return jsonify({'success': False, 'message': '不能发送给自己'}), 400

    message = Message(
        sender_id=current_user.id,
        receiver_id=receiver_id,
        content=content,
        product_id=product_id
    )
    db.session.add(message)
    db.session.commit()

    return jsonify({
        'success': True,
        'message': {
            'id': message.id,
            'content': message.content,
            'created_at': message.created_at.strftime('%Y-%m-%d %H:%M:%S'),
            'sender_id': message.sender_id
        }
    })


@message_bp.route('/unread-count')
@login_required
def unread_count():
    """获取未读消息数量（API）"""
    count = current_user.get_unread_message_count()
    return jsonify({'count': count})


@message_bp.route('/mark-read', methods=['POST'])
@login_required
@limiter.limit("120 per minute")
def mark_read():
    """标记消息为已读（API）"""
    data = request.get_json(silent=True) or {}
    sender_id = data.get('sender_id')
    try:
        sender_id = int(sender_id) if sender_id is not None else None
    except (TypeError, ValueError):
        sender_id = None

    if sender_id:
        Message.mark_as_read(sender_id, current_user.id)

    return jsonify({'success': True})
