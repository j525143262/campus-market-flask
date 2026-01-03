"""
认证视图
"""
from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_user, logout_user, login_required, current_user
from ..extensions import db, limiter
from ..models.user import User
from ..forms.auth import LoginForm, RegisterForm, ForgotPasswordForm, ResetPasswordForm
from ..utils.email import send_verification_email, send_reset_password_email
from ..utils.security import is_safe_url

auth_bp = Blueprint('auth', __name__)


@auth_bp.route('/login', methods=['GET', 'POST'])
@limiter.limit("10 per minute")
def login():
    """登录"""
    if current_user.is_authenticated:
        return redirect(url_for('main.index'))

    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter(
            (User.email == form.account.data) |
            (User.username == form.account.data)
        ).first()

        if user and user.check_password(form.password.data):
            if not user.is_active:
                flash('账号已被禁用，请联系管理员', 'danger')
                return render_template('auth/login.html', form=form)

            login_user(user, remember=form.remember.data)
            user.update_login_info()
            db.session.commit()

            next_page = request.args.get('next')
            if next_page and is_safe_url(next_page):
                return redirect(next_page)
            return redirect(url_for('main.index'))
        else:
            flash('账号或密码错误', 'danger')

    return render_template('auth/login.html', form=form)


@auth_bp.route('/register', methods=['GET', 'POST'])
@limiter.limit("5 per hour")
def register():
    """注册"""
    if current_user.is_authenticated:
        return redirect(url_for('main.index'))

    form = RegisterForm()
    if form.validate_on_submit():
        user = User(
            username=form.username.data,
            email=form.email.data
        )
        user.set_password(form.password.data)

        db.session.add(user)
        db.session.commit()

        # 发送验证邮件
        try:
            send_verification_email(user)
            flash('注册成功！请查收邮件验证您的账号', 'success')
        except Exception:
            flash('注册成功！验证邮件发送失败，请稍后在个人中心重新发送', 'warning')

        return redirect(url_for('auth.login'))

    return render_template('auth/register.html', form=form)


@auth_bp.route('/logout')
@login_required
def logout():
    """登出"""
    logout_user()
    flash('您已成功退出登录', 'info')
    return redirect(url_for('main.index'))


@auth_bp.route('/verify/<token>')
def verify_email(token):
    """验证邮箱"""
    user = User.verify_token(token)
    if user:
        user.is_verified = True
        db.session.commit()
        flash('邮箱验证成功！', 'success')
    else:
        flash('验证链接无效或已过期', 'danger')

    return redirect(url_for('main.index'))


@auth_bp.route('/forgot-password', methods=['GET', 'POST'])
@limiter.limit("5 per hour")
def forgot_password():
    """忘记密码"""
    if current_user.is_authenticated:
        return redirect(url_for('main.index'))

    form = ForgotPasswordForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data).first()
        if user:
            try:
                send_reset_password_email(user)
                flash('重置密码邮件已发送，请查收', 'success')
            except:
                flash('邮件发送失败，请稍后重试', 'danger')
        else:
            # 为安全起见，不提示邮箱是否存在
            flash('如果该邮箱已注册，您将收到重置密码邮件', 'info')

        return redirect(url_for('auth.login'))

    return render_template('auth/forgot_password.html', form=form)


@auth_bp.route('/reset-password/<token>', methods=['GET', 'POST'])
def reset_password(token):
    """重置密码"""
    if current_user.is_authenticated:
        return redirect(url_for('main.index'))

    user = User.verify_reset_token(token)
    if not user:
        flash('重置链接无效或已过期', 'danger')
        return redirect(url_for('auth.forgot_password'))

    form = ResetPasswordForm()
    if form.validate_on_submit():
        user.set_password(form.password.data)
        db.session.commit()
        flash('密码重置成功，请使用新密码登录', 'success')
        return redirect(url_for('auth.login'))

    return render_template('auth/reset_password.html', form=form)


@auth_bp.route('/resend-verification')
@login_required
def resend_verification():
    """重新发送验证邮件"""
    if current_user.is_verified:
        flash('您的邮箱已验证', 'info')
        return redirect(url_for('user.profile'))

    try:
        send_verification_email(current_user)
        flash('验证邮件已发送，请查收', 'success')
    except:
        flash('邮件发送失败，请稍后重试', 'danger')

    return redirect(url_for('user.profile'))
