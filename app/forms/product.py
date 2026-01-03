"""
商品表单
"""
from flask_wtf import FlaskForm
from wtforms import StringField, TextAreaField, DecimalField, SelectField
from wtforms.validators import DataRequired, Length, NumberRange, Optional
from ..models.product import ProductCondition
from ..models.report import ReportReason


class ProductForm(FlaskForm):
    """商品表单"""
    title = StringField('商品标题', validators=[
        DataRequired(message='请输入商品标题'),
        Length(min=2, max=100, message='标题长度为2-100个字符')
    ])
    description = TextAreaField('商品描述', validators=[
        Optional(),
        Length(max=2000, message='描述不超过2000个字符')
    ])
    price = DecimalField('价格', validators=[
        DataRequired(message='请输入价格'),
        NumberRange(min=0.01, max=999999.99, message='价格范围为0.01-999999.99')
    ], places=2)
    original_price = DecimalField('原价', validators=[
        Optional(),
        NumberRange(min=0.01, max=999999.99, message='价格范围为0.01-999999.99')
    ], places=2)
    category_id = SelectField('分类', coerce=int, validators=[
        DataRequired(message='请选择分类')
    ])
    condition = SelectField('新旧程度', choices=ProductCondition.CHOICES, validators=[
        DataRequired(message='请选择新旧程度')
    ])
    location = StringField('交易地点', validators=[
        Optional(),
        Length(max=100, message='交易地点不超过100个字符')
    ])
    contact_info = StringField('联系方式', validators=[
        Optional(),
        Length(max=100, message='联系方式不超过100个字符')
    ])


class ReportForm(FlaskForm):
    """举报表单"""
    reason = SelectField('举报原因', choices=ReportReason.CHOICES, validators=[
        DataRequired(message='请选择举报原因')
    ])
    description = TextAreaField('详细描述', validators=[
        Optional(),
        Length(max=500, message='描述不超过500个字符')
    ])
