# 校园二手交易平台（演示模板 / 商用二次开发底座）

一个基于 **Flask + Bootstrap** 的校园二手交易平台项目，包含 **用户端（前台）/ 管理后台**，支持本地运行与 Docker 一键部署，并预留“即插即用”的企业集成接口（支付/物流等真实对接需自行接入）。

> 相关文档：
> - `docs/COMMERCIAL_BASELINE.md`（商用交付基线清单）
> - `docs/ENTERPRISE_INTEGRATIONS.md`（支付/物流可插拔集成说明）
> - `SECURITY.md`（生产安全硬规则）

---

## 功能概览

### 用户端（前台）
- 用户注册/登录：邮箱验证、找回密码、个人资料维护
- 商品：发布/编辑/下架、列表/筛选/搜索、详情与推荐、收藏、举报
- 订单：下单、支付（含 mock/预留接口）、卖家发货、买家确认收货、取消与超时关闭
- 私信：WebSocket 实时聊天（会话列表、未读计数）

示例截图：

![用户端示例](Img/1.png)
### 管理后台（Admin）
- 管理员登录（独立 Session，与前台用户登录隔离）
- 仪表盘/数据概览
- 用户管理、商品审核/管理、订单管理
- 举报处理、实名认证审核、操作审计日志

示例截图：

![管理后台示例](Img/2.png)
### 预留能力（企业二开接口）
- 支付（微信/支付宝等）：Provider 机制 + 回调入口（真实签名/验签需二开实现）
- 物流（顺丰等）：Provider 机制 + 回调入口（真实签名/验签需二开实现）

> 说明：本仓库同时包含“可直接演示的能力”和“用于商用二开的预留能力”，以你实际运行时的配置与数据库数据为准。

---

## 技术栈

### 前端
- Bootstrap 5 + Jinja2 Templates
- JavaScript

### 后端
- Python 3.11+（本仓库兼容更高版本）
- Flask 3 + Flask-SQLAlchemy + Flask-Migrate
- Flask-Login（登录）+ Flask-WTF（表单/CSRF）
- Flask-SocketIO（私信）
- Flask-Limiter（限流）

### 部署/运维
- Docker / Docker Compose
- Nginx（反向代理与静态资源托管）
- 健康检查：`GET /healthz`

---

## 项目结构

```
.
├── app/                       # Flask 应用（工厂模式）
│   ├── models/                # 数据模型
│   ├── views/                 # 路由/蓝图（含 admin）
│   ├── sockets/               # WebSocket 事件
│   ├── templates/             # 模板
│   ├── static/                # 静态资源与上传目录
│   └── utils/                 # 工具与可插拔集成点（payments/logistics）
├── company_integration/       # 企业集成示例（可选，按需替换实现）
├── migrations/                # Alembic 迁移
├── nginx/                     # Nginx 配置
├── scripts/                   # 一键部署/辅助脚本
├── tests/                     # Pytest 测试
├── docker-compose.yml         # Docker 一键栈
├── run.py                     # 启动入口（支持 APP_PORT/PORT）
├── DeployLocal.cmd            # Windows 双击：Docker 一键部署
├── StartLocalNoDocker.cmd     # Windows 双击：无 Docker 本地启动（8084 -> 3004）
├── .env.example               # 本地开发环境变量示例
└── .env.docker.example        # Docker 环境变量示例
```

---

## 快速开始（本地开发）

前置要求：
- Windows 10/11
- Python 3.11+（已加入 PATH，命令行可直接运行 `python`）

一键启动（本地开发 + 自动初始化）：
1. 双击仓库根目录的 `OneClickLocal.cmd`
2. 等待自动安装依赖/初始化数据库完成后，浏览器访问：`http://127.0.0.1:8084/`

说明：
- 脚本会自动创建 `venv`、安装依赖、生成/修正 `.env`、初始化数据库、创建演示账号，并启动 `3004`（应用）与 `8084`（本地转发入口）。
- 停止运行：关闭脚本启动的两个窗口（App/Proxy）即可。

---

## 本地一键启动（无 Docker）

如果你本机没有 Docker，直接双击：

- `StartLocalNoDocker.cmd`

它会同时启动：
- 应用：`http://127.0.0.1:3004/`
- 本地转发：`http://127.0.0.1:8084/`（8084 -> 3004）

注意：
- `StartLocalNoDocker.cmd` 会启动一个本地端口转发进程（TCP 级别），用于让你用 `8084` 访问；若你关闭了转发窗口，`8084` 会随之失效，请改用 `3004` 直连。
- Windows 可能会弹出防火墙提示（因为会监听 `8084` 端口），按你的使用场景选择允许/拒绝。

---

## Docker 一键部署（推荐：服务器/生产）

前置要求：安装 Docker 与 Docker Compose。

### 方式 A：脚本一键（最省事）

Windows PowerShell：

```powershell
.\scripts\deploy.ps1
```

Windows 双击运行：

- `DeployLocal.cmd`

Linux/macOS：

```bash
chmod +x scripts/deploy.sh
./scripts/deploy.sh
```

默认端口：
- Nginx 入口：`http://localhost:8084/`
- 直连应用：`http://localhost:3004/`

### 方式 B：手动 docker compose

```bash
cp .env.docker.example .env
docker compose up -d --build
```

---

## HTTPS（反向代理与证书）

本项目的生产部署建议通过 Nginx/Ingress 做统一入口，并在应用侧开启安全配置：

- 反向代理：Docker 默认提供 `nginx/` 配置，入口端口见 `docker-compose.yml`
- 应用侧：生产建议启用 `USE_PROXYFIX=True`、`FORCE_HTTPS=True`（并确保反向代理正确设置 `X-Forwarded-Proto`）
- 证书签发：可使用 Let’s Encrypt/Certbot 或云厂商证书服务（本仓库未内置自动签发脚本）

> Kubernetes 场景可参考：`k8s/README.md`

---

## 环境变量与配置（生产建议）

常用配置示例见：`.env.example`、`.env.docker.example`。

关键建议：
- 生产必须替换 `SECRET_KEY`，并用 Secret 管理（不要提交 `.env`）
- 保持 `PAYMENT_INSECURE_CALLBACKS=False`、`LOGISTICS_INSECURE_CALLBACKS=False`（见 `SECURITY.md`）
- 生产建议启用 `ENCRYPTION_ENABLED=True` 并配置 `DATA_ENCRYPTION_KEY(S)`（敏感字段落库加密）

管理员自动初始化（Docker 场景）：
- 在 `.env` 配置 `ADMIN_USERNAME/ADMIN_EMAIL/ADMIN_PASSWORD`，`init` 容器会调用 `python -m flask create-admin-env`

---

## 支付/物流接口（预留：可即插即用替换实现）

本项目将第三方 SDK 与业务主流程解耦，便于商用二开替换实现：

- 支付 Provider：`app/utils/payments.py`
- 物流 Provider：`app/utils/logistics.py`
- 详细说明：`docs/ENTERPRISE_INTEGRATIONS.md`

本地/测试环境可用的“联调开关”（生产务必关闭）：
- `PAYMENT_INSECURE_CALLBACKS=True`
- `LOGISTICS_INSECURE_CALLBACKS=True`

---

## 安全与商用模板说明

本仓库用于“演示模板 + 可商用二开底座”，正式商用仍建议按企业交付标准补齐：

- 安全基线：见 `docs/COMMERCIAL_BASELINE.md`（HTTPS、密钥管理、依赖扫描、备份等）
- 生产硬规则：见 `SECURITY.md`（禁止不安全回调、禁止默认密钥等）
- 支付/物流真实对接：务必补齐验签、幂等、对账、重试/补偿任务与风控

---

## 默认入口与账号（演示）

入口（推荐使用 8084 入口）：
- 前台：`http://127.0.0.1:8084/auth/login`
- 后台：`http://127.0.0.1:8084/admin/login`

演示账号（生产务必自行替换/重置）：
- 管理员：`admin / Admin12345`（或 `admin@campus.com / Admin12345`）
- 测试用户：`demo / Demo12345`（或 `demo@example.com / Demo12345`）

如果你启动后发现没有演示账号/无法完成邮箱验证（例如未配置 SMTP），可以执行：

```bash
python -m flask seed-demo-users
```

> 也可以通过页面注册用户；管理员可用 `python -m flask create-admin` 创建（交互式）。

---

## 测试

```bash
pip install -r requirements-dev.txt
pytest
```

---

## 常见问题（无法访问/白屏）

1. 本机无 Docker：请使用 `http://127.0.0.1:3004/` 直连，或双击 `StartLocalNoDocker.cmd` 启用 `8084` 入口。
2. 使用 Docker：访问 `http://localhost:8084/`（不是 80/8080）。
3. 健康检查：`http://127.0.0.1:3004/healthz`（直连）或 `http://127.0.0.1:8084/healthz`（反代/转发）。

---

## 停止与清理

无 Docker（本地）：
- 关闭 `StartLocalNoDocker.cmd` 打开的两个窗口（App/Proxy），或在任务管理器结束对应的 `python.exe` 进程。

Docker：
- 停止：`docker compose down`
- 停止并清空数据卷（会删除 MySQL/Redis 数据）：`docker compose down -v`

---

## 许可与声明

本项目可作为学习使用，如需技术支持请联系作者；
如需用于正式商业项目，请联系作者获取商业授权；
邮箱：3946808002@qq.com
QQ：3946808002
