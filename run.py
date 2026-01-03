"""
应用启动入口
"""
import os
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

from app import create_app, db
from app.extensions import socketio
from app.models import User, Product, Category, Message, Order

# 创建应用
app = create_app()


@app.shell_context_processor
def make_shell_context():
    """Flask shell 上下文"""
    return {
        'db': db,
        'User': User,
        'Product': Product,
        'Category': Category,
        'Message': Message,
        'Order': Order
    }


@app.cli.command()
def init_db():
    """初始化数据库"""
    db.create_all()
    print('数据库表创建成功！')


@app.cli.command()
def init_categories():
    """初始化默认分类"""
    Category.init_categories()
    print('默认分类初始化成功！')


@app.cli.command()
def create_admin():
    """创建管理员账号"""
    import getpass

    print('创建管理员账号')
    username = input('用户名: ')
    email = input('邮箱: ')
    password = getpass.getpass('密码: ')

    if User.query.filter_by(username=username).first():
        print('错误：用户名已存在')
        return

    if User.query.filter_by(email=email).first():
        print('错误：邮箱已被注册')
        return

    admin = User(
        username=username,
        email=email,
        is_admin=True,
        is_verified=True,
        is_active=True
    )
    admin.set_password(password)

    db.session.add(admin)
    db.session.commit()

    print(f'管理员账号 {username} 创建成功！')


@app.cli.command()
def create_admin_env():
    """从环境变量创建管理员账号（用于 Docker 一键部署）

    需要设置：ADMIN_USERNAME / ADMIN_EMAIL / ADMIN_PASSWORD
    可选：ADMIN_FORCE_RESET=True（若已存在则重置密码）
    """
    import os

    username = (os.environ.get('ADMIN_USERNAME') or '').strip()
    email = (os.environ.get('ADMIN_EMAIL') or '').strip()
    password = os.environ.get('ADMIN_PASSWORD') or ''
    force_reset = (os.environ.get('ADMIN_FORCE_RESET', 'False').lower() == 'true')

    if not username or not email or not password:
        print('跳过创建管理员：未配置 ADMIN_USERNAME/ADMIN_EMAIL/ADMIN_PASSWORD')
        return

    user = User.query.filter((User.username == username) | (User.email == email)).first()
    if user:
        if not user.is_admin:
            user.is_admin = True
        user.is_verified = True
        user.is_active = True
        if force_reset:
            user.set_password(password)
            print(f'管理员已存在，已重置密码：{user.username}')
        else:
            print(f'管理员已存在：{user.username}（未重置密码）')
        db.session.commit()
        return

    admin = User(
        username=username,
        email=email,
        is_admin=True,
        is_verified=True,
        is_active=True
    )
    admin.set_password(password)

    db.session.add(admin)
    db.session.commit()
    print(f'管理员账号 {username} 创建成功！')


@app.cli.command()
def seed_demo_users():
    """创建/重置演示账号（用于本地演示/联调）"""
    import os

    admin_username = (os.environ.get('DEMO_ADMIN_USERNAME') or 'admin').strip()
    admin_email = (os.environ.get('DEMO_ADMIN_EMAIL') or 'admin@campus.com').strip()
    admin_password = os.environ.get('DEMO_ADMIN_PASSWORD') or 'Admin12345'

    demo_username = (os.environ.get('DEMO_USER_USERNAME') or 'demo').strip()
    demo_email = (os.environ.get('DEMO_USER_EMAIL') or 'demo@example.com').strip()
    demo_password = os.environ.get('DEMO_USER_PASSWORD') or 'Demo12345'

    def _upsert(username: str, email: str, password: str, *, is_admin: bool):
        user = User.query.filter((User.username == username) | (User.email == email)).first()
        created = False
        if not user:
            user = User(username=username, email=email)
            db.session.add(user)
            created = True

        user.is_admin = bool(is_admin)
        user.is_verified = True
        user.is_active = True
        user.set_password(password)
        db.session.commit()
        return user, created

    admin, admin_created = _upsert(admin_username, admin_email, admin_password, is_admin=True)
    demo, demo_created = _upsert(demo_username, demo_email, demo_password, is_admin=False)

    print('OK')
    print(f'admin: {admin.username} / {admin_password} ({admin.email}) created={admin_created}')
    print(f'demo : {demo.username} / {demo_password} ({demo.email}) created={demo_created}')


@app.cli.command()
def generate_encryption_key():
    """生成字段加密密钥（DATA_ENCRYPTION_KEY）"""
    from app.utils.crypto import generate_encryption_key as _gen
    print(_gen())


@app.cli.command()
def print_encryption_schema_sql():
    """打印 MySQL 建议的字段加密前置 SQL（需要手动执行）"""
    print("-- 建议在启用 ENCRYPTION_ENABLED 之前，先把相关字段改为 TEXT，避免密文被截断")
    print("ALTER TABLE users MODIFY phone TEXT NULL;")
    print("ALTER TABLE users MODIFY student_id TEXT NULL;")
    print("ALTER TABLE users MODIFY real_name TEXT NULL;")
    print("ALTER TABLE users MODIFY id_card TEXT NULL;")
    print("ALTER TABLE orders MODIFY buyer_phone TEXT NULL;")
    print("ALTER TABLE orders MODIFY buyer_address TEXT NULL;")


@app.cli.command()
def encrypt_existing_pii():
    """将现有敏感字段从明文迁移为加密存储（需要 ENCRYPTION_ENABLED=True）"""
    if not app.config.get('ENCRYPTION_ENABLED'):
        print('ENCRYPTION_ENABLED 未开启，跳过。请先配置并开启 ENCRYPTION_ENABLED=True')
        return

    from sqlalchemy import text
    from app.utils.crypto import encrypt_str, is_encrypted

    updated = 0
    with db.engine.begin() as conn:
        user_rows = conn.execute(
            text("SELECT id, phone, student_id, real_name, id_card FROM users")
        ).mappings()
        for row in user_rows:
            updates = {}
            for col in ('phone', 'student_id', 'real_name', 'id_card'):
                val = row.get(col)
                if val and isinstance(val, str) and not is_encrypted(val):
                    updates[col] = encrypt_str(val)
            if updates:
                set_clause = ", ".join([f"{k} = :{k}" for k in updates.keys()])
                conn.execute(
                    text(f"UPDATE users SET {set_clause} WHERE id = :id"),
                    {'id': row['id'], **updates}
                )
                updated += 1
        order_rows = conn.execute(
            text("SELECT id, buyer_phone, buyer_address FROM orders")
        ).mappings()
        for row in order_rows:
            updates = {}
            for col in ('buyer_phone', 'buyer_address'):
                val = row.get(col)
                if val and isinstance(val, str) and not is_encrypted(val):
                    updates[col] = encrypt_str(val)
            if updates:
                set_clause = ", ".join([f"{k} = :{k}" for k in updates.keys()])
                conn.execute(
                    text(f"UPDATE orders SET {set_clause} WHERE id = :id"),
                    {'id': row['id'], **updates}
                )
                updated += 1

    print(f'迁移完成，更新记录数：{updated}')


@app.cli.command()
def expire_orders():
    """取消超时未支付订单并释放锁定商品"""
    from app.utils.order_ops import expire_pending_orders
    count = expire_pending_orders()
    print(f'已取消超时未支付订单：{count} 条')


@app.cli.command()
def search_init():
    """初始化 Elasticsearch 索引（可选）"""
    from app.utils.search import ensure_index, is_search_enabled
    if not is_search_enabled():
        print('ELASTICSEARCH_URL 未配置，跳过。')
        return
    ok = ensure_index()
    print('ok' if ok else 'failed')


@app.cli.command()
def search_reindex():
    """重建 Elasticsearch 索引（可选，可能耗时）"""
    from app.utils.search import is_search_enabled
    if not is_search_enabled():
        print('ELASTICSEARCH_URL 未配置，跳过。')
        return

    celery = app.extensions.get('celery')
    if celery:
        celery.send_task('search.reindex_all')
        print('已提交到 Celery：search.reindex_all')
        return

    from app.utils.search import reindex_all_products
    reindex_all_products()
    print('done')


if __name__ == '__main__':
    # 使用 SocketIO 运行
    port = int(os.environ.get('APP_PORT') or os.environ.get('PORT') or 3000)
    use_reloader = (os.environ.get('SOCKETIO_USE_RELOADER', 'False').lower() == 'true')
    socketio.run(
        app,
        host='0.0.0.0',
        port=port,
        debug=app.config['DEBUG'],
        use_reloader=use_reloader,
    )
