"""
收藏模型
"""
from datetime import datetime
from ..extensions import db


class Favorite(db.Model):
    """收藏"""
    __tablename__ = 'favorites'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id'), nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # 唯一约束
    __table_args__ = (
        db.UniqueConstraint('user_id', 'product_id', name='unique_user_product'),
    )

    @staticmethod
    def toggle(user_id, product_id):
        """切换收藏状态"""
        from .product import Product

        favorite = Favorite.query.filter_by(
            user_id=user_id,
            product_id=product_id
        ).first()

        product = Product.query.get(product_id)
        if product is None:
            return None, False

        if favorite:
            db.session.delete(favorite)
            product.favorite_count = max(0, product.favorite_count - 1)
            db.session.commit()
            return favorite, False
        else:
            favorite = Favorite(user_id=user_id, product_id=product_id)
            db.session.add(favorite)
            product.favorite_count += 1
            db.session.commit()
            return favorite, True

    def __repr__(self):
        return f'<Favorite user={self.user_id} product={self.product_id}>'
