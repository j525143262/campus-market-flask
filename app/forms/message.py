"""
私信表单
"""
from flask_wtf import FlaskForm
from wtforms import TextAreaField, HiddenField
from wtforms.validators import DataRequired, Length


class MessageForm(FlaskForm):
    """私信表单"""
    receiver_id = HiddenField('接收者ID', validators=[DataRequired()])
    product_id = HiddenField('商品ID')
    content = TextAreaField('消息内容', validators=[
        DataRequired(message='请输入消息内容'),
        Length(max=1000, message='消息不超过1000个字符')
    ])
