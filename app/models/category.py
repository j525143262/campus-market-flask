"""
商品分类模型
"""
from datetime import datetime
from ..extensions import db


class Category(db.Model):
    """商品分类"""
    __tablename__ = 'categories'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False)
    icon = db.Column(db.String(50))  # 图标类名
    parent_id = db.Column(db.Integer, db.ForeignKey('categories.id'))
    sort_order = db.Column(db.Integer, default=0)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # 自引用关系
    children = db.relationship('Category', backref=db.backref('parent', remote_side=[id]),
                               lazy='dynamic')
    products = db.relationship('Product', backref='category', lazy='dynamic')

    @staticmethod
    def init_categories():
        """初始化默认分类"""
        categories = [
            {'name': '数码电子', 'icon': 'bi-laptop', 'sort_order': 1},
            {'name': '书籍教材', 'icon': 'bi-book', 'sort_order': 2},
            {'name': '服饰鞋包', 'icon': 'bi-bag', 'sort_order': 3},
            {'name': '生活用品', 'icon': 'bi-house', 'sort_order': 4},
            {'name': '运动健身', 'icon': 'bi-bicycle', 'sort_order': 5},
            {'name': '美妆护肤', 'icon': 'bi-flower1', 'sort_order': 6},
            {'name': '食品零食', 'icon': 'bi-cup-straw', 'sort_order': 7},
            {'name': '票券卡密', 'icon': 'bi-ticket', 'sort_order': 8},
            {'name': '其他', 'icon': 'bi-grid', 'sort_order': 99},
        ]
        for cat_data in categories:
            category = Category.query.filter_by(name=cat_data['name']).first()
            if category is None:
                category = Category(**cat_data)
                db.session.add(category)
        db.session.commit()

    def __repr__(self):
        return f'<Category {self.name}>'
