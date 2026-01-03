"""
聊天 WebSocket 事件处理
"""
from collections import defaultdict
from flask import request
from flask_login import current_user
from flask_socketio import emit, join_room, leave_room
from ..extensions import socketio, db
from ..models.message import Message
from ..models.user import User
from ..utils.security import sanitize_input

# 在线用户字典 {user_id: set[sid]}
online_users = defaultdict(set)


@socketio.on('connect')
def handle_connect():
    """连接事件"""
    if current_user.is_authenticated:
        was_online = bool(online_users[current_user.id])
        online_users[current_user.id].add(request.sid)
        # 加入个人房间
        join_room(f'user_{current_user.id}')
        # 广播用户上线（首次连接才广播）
        if not was_online:
            emit('user_online', {'user_id': current_user.id}, broadcast=True)


@socketio.on('disconnect')
def handle_disconnect():
    """断开连接事件"""
    if current_user.is_authenticated:
        online_users[current_user.id].discard(request.sid)
        if not online_users[current_user.id]:
            online_users.pop(current_user.id, None)
        leave_room(f'user_{current_user.id}')
        # 广播用户下线（最后一个连接断开才广播）
        if current_user.id not in online_users:
            emit('user_offline', {'user_id': current_user.id}, broadcast=True)


@socketio.on('join')
def handle_join(data):
    """加入房间"""
    if not current_user.is_authenticated:
        return

    user_id = data.get('user_id')
    try:
        user_id = int(user_id)
    except (TypeError, ValueError):
        return

    room = f'chat_{min(current_user.id, user_id)}_{max(current_user.id, user_id)}'
    join_room(room)


@socketio.on('leave')
def handle_leave(data):
    """离开房间"""
    if not current_user.is_authenticated:
        return

    user_id = data.get('user_id')
    try:
        user_id = int(user_id)
    except (TypeError, ValueError):
        return

    room = f'chat_{min(current_user.id, user_id)}_{max(current_user.id, user_id)}'
    leave_room(room)


@socketio.on('message')
def handle_message(data):
    """发送消息"""
    if not current_user.is_authenticated:
        emit('error', {'message': '请先登录'})
        return

    receiver_id = data.get('receiver_id')
    try:
        receiver_id = int(receiver_id)
    except (TypeError, ValueError):
        emit('error', {'message': '参数错误'})
        return

    content = data.get('content', '').strip()
    product_id = data.get('product_id')
    if product_id is not None:
        try:
            product_id = int(product_id)
        except (TypeError, ValueError):
            product_id = None

    content = sanitize_input(content)
    if not receiver_id or not content:
        emit('error', {'message': '参数错误'})
        return
    if len(content) > 1000:
        emit('error', {'message': '消息过长'})
        return

    receiver = db.session.get(User, receiver_id)
    if not receiver:
        emit('error', {'message': '用户不存在'})
        return

    # 保存消息到数据库
    message = Message(
        sender_id=current_user.id,
        receiver_id=receiver_id,
        content=content,
        product_id=product_id
    )
    db.session.add(message)
    db.session.commit()

    # 消息数据
    message_data = {
        'id': message.id,
        'sender_id': current_user.id,
        'sender_name': current_user.username,
        'sender_avatar': current_user.avatar_url,
        'receiver_id': receiver_id,
        'content': content,
        'product_id': product_id,
        'created_at': message.created_at.strftime('%Y-%m-%d %H:%M:%S')
    }

    # 发送到聊天房间
    room = f'chat_{min(current_user.id, receiver_id)}_{max(current_user.id, receiver_id)}'
    emit('new_message', message_data, room=room)

    # 同时发送到接收者的个人房间（用于通知）
    emit('new_message', message_data, room=f'user_{receiver_id}')

    # 更新未读数
    unread_count = Message.query.filter_by(
        receiver_id=receiver_id,
        is_read=False
    ).count()
    emit('unread_count', {'count': unread_count}, room=f'user_{receiver_id}')


@socketio.on('typing')
def handle_typing(data):
    """正在输入提示"""
    if not current_user.is_authenticated:
        return

    receiver_id = data.get('receiver_id')
    if receiver_id:
        emit('typing', {
            'user_id': current_user.id,
            'username': current_user.username
        }, room=f'user_{receiver_id}')


@socketio.on('read')
def handle_read(data):
    """标记消息已读"""
    if not current_user.is_authenticated:
        return

    sender_id = data.get('sender_id')

    if sender_id:
        # 标记来自某用户的所有消息为已读
        Message.query.filter(
            Message.sender_id == sender_id,
            Message.receiver_id == current_user.id,
            Message.is_read == False
        ).update({'is_read': True})
        db.session.commit()

        # 通知发送者消息已读
        emit('message_read', {
            'reader_id': current_user.id
        }, room=f'user_{sender_id}')


def is_user_online(user_id):
    """检查用户是否在线"""
    return bool(online_users.get(user_id))


def get_online_users():
    """获取所有在线用户ID"""
    return list(online_users.keys())
