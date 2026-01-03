"""
商品模型
"""
from datetime import datetime
from ..extensions import db


class ProductStatus:
    """商品状态"""
    ON_SALE = 'on_sale'      # 在售
    SOLD = 'sold'            # 已售
    OFF_SHELF = 'off_shelf'  # 下架
    PENDING = 'pending'      # 待审核
    RESERVED = 'reserved'    # 已被下单锁定


class ProductCondition:
    """商品新旧程度"""
    NEW = 'new'              # 全新
    ALMOST_NEW = 'almost_new'  # 几乎全新
    GOOD = 'good'            # 轻微使用痕迹
    FAIR = 'fair'            # 有使用痕迹
    POOR = 'poor'            # 明显使用痕迹

    CHOICES = [
        (NEW, '全新'),
        (ALMOST_NEW, '几乎全新'),
        (GOOD, '轻微使用痕迹'),
        (FAIR, '有使用痕迹'),
        (POOR, '明显使用痕迹'),
    ]


class Product(db.Model):
    """商品模型"""
    __tablename__ = 'products'

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False, index=True)
    description = db.Column(db.Text)
    price = db.Column(db.Numeric(10, 2), nullable=False)
    original_price = db.Column(db.Numeric(10, 2))
    category_id = db.Column(db.Integer, db.ForeignKey('categories.id'), index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)

    status = db.Column(db.String(20), default=ProductStatus.ON_SALE, index=True)
    condition = db.Column(db.String(20), default=ProductCondition.GOOD)

    view_count = db.Column(db.Integer, default=0)
    favorite_count = db.Column(db.Integer, default=0)

    location = db.Column(db.String(100))  # 交易地点
    contact_info = db.Column(db.String(100))  # 联系方式

    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # 关系
    images = db.relationship(
        'ProductImage',
        backref='product',
        lazy='selectin',
        order_by='ProductImage.sort_order',
        cascade='all, delete-orphan',
    )
    favorites = db.relationship('Favorite', backref='product', lazy='dynamic',
                                cascade='all, delete-orphan')

    @property
    def cover_image(self):
        """获取封面图"""
        cover = next((img for img in self.images if img.is_cover), None)
        if cover is not None:
            return cover.full_url
        if self.images:
            return self.images[0].full_url
        return '/static/images/default_product.svg'

    @property
    def condition_text(self):
        """获取新旧程度文本"""
        for value, text in ProductCondition.CHOICES:
            if value == self.condition:
                return text
        return '未知'

    @property
    def status_text(self):
        """获取状态文本"""
        status_map = {
            ProductStatus.ON_SALE: '在售',
            ProductStatus.SOLD: '已售',
            ProductStatus.OFF_SHELF: '已下架',
            ProductStatus.PENDING: '待审核',
            ProductStatus.RESERVED: '已锁定',
        }
        return status_map.get(self.status, '未知')

    def increment_view(self):
        """增加浏览次数"""
        db.session.query(Product).filter(Product.id == self.id).update(
            {Product.view_count: Product.view_count + 1},
            synchronize_session=False,
        )
        self.view_count = (self.view_count or 0) + 1
        db.session.commit()

    def is_favorited_by(self, user):
        """检查用户是否已收藏"""
        if user is None or not user.is_authenticated:
            return False
        from .favorite import Favorite
        return Favorite.query.filter_by(
            user_id=user.id,
            product_id=self.id
        ).first() is not None

    def __repr__(self):
        return f'<Product {self.title}>'


class ProductImage(db.Model):
    """商品图片"""
    __tablename__ = 'product_images'

    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id'), nullable=False)
    image_url = db.Column(db.String(200), nullable=False)
    is_cover = db.Column(db.Boolean, default=False)
    sort_order = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    @property
    def full_url(self):
        """获取完整 URL"""
        if self.image_url.startswith('http'):
            return self.image_url
        return f'/static/uploads/products/{self.image_url}'

    def __repr__(self):
        return f'<ProductImage {self.id}>'
