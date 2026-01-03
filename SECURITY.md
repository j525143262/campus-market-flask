# Security

## Reporting

If you discover a security issue, please report it privately to the project maintainer.
Do not open a public issue for sensitive vulnerabilities.

## Production hard rules

The app enforces the following when `DEBUG=False`:

- `PAYMENT_INSECURE_CALLBACKS` must be `False`
- `LOGISTICS_INSECURE_CALLBACKS` must be `False`
- `SECRET_KEY` must not be the default development key

