# Commercial Baseline Checklist

This checklist is intended for enterprise delivery reviews (security/ops/compliance).

## Security

- Enforce HTTPS end-to-end (Ingress/Nginx + app `FORCE_HTTPS=True`)
- Set production secrets via secret manager (never commit `.env`)
- Keep `PAYMENT_INSECURE_CALLBACKS=False` and `LOGISTICS_INSECURE_CALLBACKS=False`
- Run dependency vulnerability scanning as a release gate
- Enable database backups + restore drills

## Operations

- Centralized logs (app/nginx/db) + retention + alerting
- Metrics + dashboards (latency, error rate, queue depth, DB/Redis)
- Health checks: `/healthz` already exists; integrate with probes
- Upload storage: shared storage or object storage (avoid single-node disks)

## Release Process

- CI: tests + lint + SAST + dependency scan
- Versioned migrations and rollback plan
- Environment separation (dev/staging/prod) with immutable builds

