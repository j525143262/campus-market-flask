# Kubernetes 部署（示例）

本项目后端是 Flask（非 Spring Boot）。这里给出最小可用的 Kubernetes 资源示例，便于上云/集群部署。

注意：
- MySQL/Redis 建议使用托管服务或 Helm Chart（不建议把有状态服务随便跑在同一个 YAML 里）。
- 需要你自行创建 `Secret`（`SECRET_KEY`、`DATA_ENCRYPTION_KEY` 等）并配置 `DATABASE_URL`。

快速开始（示例）：

1. 创建 ConfigMap/Secret（按需修改）：

`kubectl apply -f k8s/configmap.yaml`

2. 创建你自己的 Secret（示例仅给模板）：

`kubectl apply -f k8s/secret.example.yaml`

3. 部署应用：

`kubectl apply -f k8s/deployment.yaml`
`kubectl apply -f k8s/service.yaml`
`kubectl apply -f k8s/ingress.yaml`

