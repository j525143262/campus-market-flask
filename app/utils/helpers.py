"""
辅助函数
"""
import os
import time
import uuid
from flask import current_app
from io import BytesIO
from PIL import Image, ImageOps, UnidentifiedImageError


_root_categories_cache = {
    'expires_at': 0.0,
    'value': None,
}


def get_root_categories():
    """获取顶级分类列表（带简单 TTL 缓存）"""
    ttl = current_app.config.get('CATEGORY_CACHE_TTL', 60)
    if ttl is None:
        ttl = 60

    try:
        ttl = int(ttl)
    except (TypeError, ValueError):
        ttl = 60

    if ttl <= 0:
        from ..models.category import Category
        return Category.query.filter_by(parent_id=None, is_active=True).order_by(Category.sort_order).all()

    now = time.monotonic()
    if _root_categories_cache['value'] is not None and now < _root_categories_cache['expires_at']:
        return _root_categories_cache['value']

    from ..models.category import Category
    categories = Category.query.filter_by(parent_id=None, is_active=True).order_by(Category.sort_order).all()
    _root_categories_cache['value'] = categories
    _root_categories_cache['expires_at'] = now + ttl
    return categories


def invalidate_root_categories_cache():
    """手动失效分类缓存（可在后台修改分类后调用）"""
    _root_categories_cache['value'] = None
    _root_categories_cache['expires_at'] = 0.0


def allowed_file(filename):
    """检查文件扩展名是否允许"""
    if not filename:
        return False
    allowed = current_app.config.get('ALLOWED_EXTENSIONS', {'png', 'jpg', 'jpeg', 'gif', 'webp'})
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in allowed


def save_image(file, subfolder='', max_size=(800, 800)):
    """
    保存上传的图片

    Args:
        file: 上传的文件对象
        subfolder: 子文件夹名称
        max_size: 最大尺寸 (width, height)

    Returns:
        保存后的文件名，失败返回 None
    """
    if not file or not allowed_file(file.filename):
        return None

    # 生成安全的唯一文件名
    ext = file.filename.rsplit('.', 1)[1].lower()

    private_root = current_app.config.get('PRIVATE_UPLOAD_FOLDER')
    private_subs = set(current_app.config.get('PRIVATE_UPLOAD_SUBFOLDERS', set()))
    use_private_root = bool(subfolder and private_root and subfolder in private_subs)
    encrypt_private_files = bool(use_private_root and subfolder == 'idcards' and current_app.config.get('ENCRYPTION_ENABLED'))

    if encrypt_private_files:
        filename = f"{uuid.uuid4().hex}.{ext}.enc"
    else:
        filename = f"{uuid.uuid4().hex}.{ext}"

    # 确定保存路径
    upload_folder = current_app.config.get('UPLOAD_FOLDER', 'app/static/uploads')
    if use_private_root:
        upload_folder = private_root
    if subfolder:
        save_path = os.path.join(upload_folder, subfolder)
    else:
        save_path = upload_folder

    # 确保目录存在
    if not os.path.exists(save_path):
        os.makedirs(save_path, exist_ok=True)

    filepath = os.path.join(save_path, filename)

    try:
        max_pixels = int(current_app.config.get('IMAGE_MAX_PIXELS', 20_000_000))

        # 使用 Pillow 验证并处理图片
        img = Image.open(file)
        img.verify()  # 校验文件头，防止伪造图片

        try:
            file.stream.seek(0)
        except Exception:
            pass
        img = Image.open(file)

        if img.width * img.height > max_pixels:
            current_app.logger.warning(f"图片像素过大: {img.width}x{img.height}")
            return None

        if img.format not in {'JPEG', 'PNG', 'GIF', 'WEBP'}:
            current_app.logger.warning(f"不支持的图片格式: {img.format}")
            return None

        img = ImageOps.exif_transpose(img)

        # 转换为 RGB（处理 PNG 透明背景等）
        if img.mode in ('RGBA', 'P'):
            img = img.convert('RGB')

        # 调整尺寸
        img.thumbnail(max_size, Image.Resampling.LANCZOS)

        # 保存（按扩展名选择格式）
        ext_to_format = {
            'jpg': 'JPEG',
            'jpeg': 'JPEG',
            'png': 'PNG',
            'gif': 'GIF',
            'webp': 'WEBP',
        }
        save_format = ext_to_format.get(ext, img.format or 'JPEG')

        save_kwargs = {'optimize': True}
        if save_format == 'JPEG':
            save_kwargs.update({'quality': 85, 'progressive': True})
        elif save_format == 'WEBP':
            save_kwargs.update({'quality': 85, 'method': 6})

        if encrypt_private_files:
            from .crypto import encrypt_bytes
            buf = BytesIO()
            img.save(buf, format=save_format, **save_kwargs)
            encrypted = encrypt_bytes(buf.getvalue())
            with open(filepath, 'wb') as f:
                f.write(encrypted)
        else:
            img.save(filepath, format=save_format, **save_kwargs)

        return filename
    except (UnidentifiedImageError, OSError, ValueError) as e:
        current_app.logger.error(f"保存图片失败: {e}")
        return None


def delete_file(filename, subfolder=''):
    """删除文件"""
    if not filename:
        return

    upload_folder = current_app.config.get('UPLOAD_FOLDER', 'app/static/uploads')
    private_root = current_app.config.get('PRIVATE_UPLOAD_FOLDER')
    private_subs = set(current_app.config.get('PRIVATE_UPLOAD_SUBFOLDERS', set()))
    if subfolder and private_root and subfolder in private_subs:
        upload_folder = private_root
    if subfolder:
        filepath = os.path.join(upload_folder, subfolder, filename)
    else:
        filepath = os.path.join(upload_folder, filename)

    try:
        if os.path.exists(filepath):
            os.remove(filepath)
    except Exception as e:
        current_app.logger.error(f"删除文件失败: {e}")


def format_price(price):
    """格式化价格"""
    if price is None:
        return '0.00'
    return f"{float(price):.2f}"


def format_datetime(dt, format='%Y-%m-%d %H:%M'):
    """格式化日期时间"""
    if dt is None:
        return ''
    return dt.strftime(format)


def truncate_text(text, length=100, suffix='...'):
    """截断文本"""
    if not text:
        return ''
    if len(text) <= length:
        return text
    return text[:length].rsplit(' ', 1)[0] + suffix
