"""
私信模型
"""
from datetime import datetime
from ..extensions import db


class Message(db.Model):
    """私信消息"""
    __tablename__ = 'messages'

    id = db.Column(db.Integer, primary_key=True)
    sender_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    receiver_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id'), index=True)  # 关联商品
    content = db.Column(db.Text, nullable=False)
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)

    # 关系
    product = db.relationship('Product', backref='messages')

    @staticmethod
    def get_conversation(user1_id, user2_id, limit=50):
        """获取两个用户之间的对话"""
        return Message.query.filter(
            db.or_(
                db.and_(Message.sender_id == user1_id, Message.receiver_id == user2_id),
                db.and_(Message.sender_id == user2_id, Message.receiver_id == user1_id)
            )
        ).order_by(Message.created_at.desc()).limit(limit).all()

    @staticmethod
    def get_conversations(user_id):
        """获取用户的所有会话列表"""
        from sqlalchemy import func, case

        # 子查询：获取每个会话的最新消息ID
        other_user_id = case(
            (Message.sender_id == user_id, Message.receiver_id),
            else_=Message.sender_id
        ).label('other_user_id')

        subq = db.session.query(
            func.max(Message.id).label('max_id'),
            other_user_id
        ).filter(
            db.or_(Message.sender_id == user_id, Message.receiver_id == user_id)
        ).group_by(other_user_id).subquery()

        # 查询最新消息
        messages = Message.query.join(
            subq, Message.id == subq.c.max_id
        ).order_by(Message.created_at.desc()).all()

        return messages

    @staticmethod
    def mark_as_read(sender_id, receiver_id):
        """标记消息为已读"""
        Message.query.filter_by(
            sender_id=sender_id,
            receiver_id=receiver_id,
            is_read=False
        ).update({'is_read': True})
        db.session.commit()

    def __repr__(self):
        return f'<Message {self.id}>'
