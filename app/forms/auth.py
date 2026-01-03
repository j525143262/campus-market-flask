"""
认证表单
"""
from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileAllowed
from wtforms import StringField, PasswordField, BooleanField, TextAreaField
from wtforms.validators import DataRequired, Email, Length, EqualTo, ValidationError, Optional
from ..models.user import User
from ..utils.security import validate_password_strength


class LoginForm(FlaskForm):
    """登录表单"""
    account = StringField('账号', validators=[
        DataRequired(message='请输入邮箱或用户名')
    ])
    password = PasswordField('密码', validators=[
        DataRequired(message='请输入密码')
    ])
    remember = BooleanField('记住我')


class RegisterForm(FlaskForm):
    """注册表单"""
    username = StringField('用户名', validators=[
        DataRequired(message='请输入用户名'),
        Length(min=2, max=20, message='用户名长度为2-20个字符')
    ])
    email = StringField('邮箱', validators=[
        DataRequired(message='请输入邮箱'),
        Email(message='请输入有效的邮箱地址')
    ])
    password = PasswordField('密码', validators=[
        DataRequired(message='请输入密码'),
        Length(min=8, max=64, message='密码长度为8-64个字符')
    ])
    confirm_password = PasswordField('确认密码', validators=[
        DataRequired(message='请确认密码'),
        EqualTo('password', message='两次密码不一致')
    ])

    def validate_password(self, field):
        ok, message = validate_password_strength(field.data or '')
        if not ok:
            raise ValidationError(message)

    def validate_username(self, field):
        if User.query.filter_by(username=field.data).first():
            raise ValidationError('该用户名已被注册')

    def validate_email(self, field):
        if User.query.filter_by(email=field.data).first():
            raise ValidationError('该邮箱已被注册')


class ForgotPasswordForm(FlaskForm):
    """忘记密码表单"""
    email = StringField('邮箱', validators=[
        DataRequired(message='请输入邮箱'),
        Email(message='请输入有效的邮箱地址')
    ])


class ResetPasswordForm(FlaskForm):
    """重置密码表单"""
    password = PasswordField('新密码', validators=[
        DataRequired(message='请输入新密码'),
        Length(min=8, max=64, message='密码长度为8-64个字符')
    ])
    confirm_password = PasswordField('确认密码', validators=[
        DataRequired(message='请确认密码'),
        EqualTo('password', message='两次密码不一致')
    ])

    def validate_password(self, field):
        ok, message = validate_password_strength(field.data or '')
        if not ok:
            raise ValidationError(message)


class ChangePasswordForm(FlaskForm):
    """修改密码表单"""
    old_password = PasswordField('原密码', validators=[
        DataRequired(message='请输入原密码')
    ])
    new_password = PasswordField('新密码', validators=[
        DataRequired(message='请输入新密码'),
        Length(min=8, max=64, message='密码长度为8-64个字符')
    ])
    confirm_password = PasswordField('确认密码', validators=[
        DataRequired(message='请确认密码'),
        EqualTo('new_password', message='两次密码不一致')
    ])

    def validate_new_password(self, field):
        ok, message = validate_password_strength(field.data or '')
        if not ok:
            raise ValidationError(message)


class ProfileForm(FlaskForm):
    """个人资料表单"""
    username = StringField('用户名', validators=[
        DataRequired(message='请输入用户名'),
        Length(min=2, max=20, message='用户名长度为2-20个字符')
    ])
    phone = StringField('手机号', validators=[
        Optional(),
        Length(max=20, message='手机号长度不超过20个字符')
    ])
    student_id = StringField('学号', validators=[
        Optional(),
        Length(max=20, message='学号长度不超过20个字符')
    ])
    campus = StringField('校区', validators=[
        Optional(),
        Length(max=50, message='校区名称不超过50个字符')
    ])
    bio = TextAreaField('个人简介', validators=[
        Optional(),
        Length(max=200, message='个人简介不超过200个字符')
    ])
    avatar = FileField('头像', validators=[
        Optional(),
        FileAllowed(['jpg', 'jpeg', 'png', 'gif'], '只允许上传图片文件')
    ])


class RealNameVerifyForm(FlaskForm):
    """实名认证表单"""
    real_name = StringField('真实姓名', validators=[
        DataRequired(message='请输入真实姓名'),
        Length(min=2, max=20, message='姓名长度为2-20个字符')
    ])
    id_card = StringField('身份证号', validators=[
        DataRequired(message='请输入身份证号'),
        Length(min=18, max=18, message='请输入18位身份证号')
    ])
    id_card_front = FileField('身份证正面照', validators=[
        DataRequired(message='请上传身份证正面照'),
        FileAllowed(['jpg', 'jpeg', 'png'], '只允许上传JPG/PNG图片')
    ])
    id_card_back = FileField('身份证背面照', validators=[
        DataRequired(message='请上传身份证背面照'),
        FileAllowed(['jpg', 'jpeg', 'png'], '只允许上传JPG/PNG图片')
    ])

    def validate_id_card(self, field):
        from ..models.user import User
        if not User.validate_id_card(field.data):
            raise ValidationError('身份证号格式不正确')
