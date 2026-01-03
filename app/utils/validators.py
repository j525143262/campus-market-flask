"""
验证器
"""
import re


def validate_username(username):
    """
    验证用户名

    规则：
    - 长度 2-20 个字符
    - 只能包含字母、数字、下划线和中文
    """
    if not username or len(username) < 2 or len(username) > 20:
        return False, '用户名长度为2-20个字符'

    pattern = r'^[\w\u4e00-\u9fa5]+$'
    if not re.match(pattern, username):
        return False, '用户名只能包含字母、数字、下划线和中文'

    return True, ''


def validate_price(price):
    """验证价格"""
    try:
        price = float(price)
        if price < 0.01 or price > 999999.99:
            return False, '价格范围为0.01-999999.99'
        return True, ''
    except (TypeError, ValueError):
        return False, '请输入有效的价格'


def validate_image_file(file):
    """验证图片文件"""
    if not file:
        return False, '请选择图片'

    allowed_extensions = {'png', 'jpg', 'jpeg', 'gif', 'webp'}
    filename = file.filename

    if not filename:
        return False, '文件名无效'

    ext = filename.rsplit('.', 1)[1].lower() if '.' in filename else ''
    if ext not in allowed_extensions:
        return False, '只允许上传 PNG、JPG、GIF、WebP 格式的图片'

    # 检查文件大小（最大 5MB）
    file.seek(0, 2)
    size = file.tell()
    file.seek(0)

    if size > 5 * 1024 * 1024:
        return False, '图片大小不能超过 5MB'

    return True, ''
