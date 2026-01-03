"""
订单相关表单
"""

from flask_wtf import FlaskForm
from wtforms import StringField, TextAreaField, SelectField
from wtforms.validators import DataRequired, Length, Optional

from ..models.order import PaymentMethod


class OrderCreateForm(FlaskForm):
    buyer_phone = StringField('联系电话', validators=[
        DataRequired(message='请输入联系电话'),
        Length(max=50, message='联系电话过长')
    ])
    buyer_address = StringField('收货地址/交易地点', validators=[
        Optional(),
        Length(max=200, message='地址过长')
    ])
    remark = TextAreaField('买家留言', validators=[
        Optional(),
        Length(max=200, message='留言不超过200字')
    ])


class OrderPayForm(FlaskForm):
    pay_method = SelectField('支付方式', choices=[
        (PaymentMethod.WECHAT, '微信支付'),
        (PaymentMethod.ALIPAY, '支付宝'),
        ('mock', '模拟支付（开发）'),
    ], validators=[DataRequired()])

