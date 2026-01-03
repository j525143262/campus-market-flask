# Enterprise Integrations

This project intentionally keeps enterprise/vendor SDK code out of the core repository.
Integrations are provided via *pluggable resolvers* configured by environment variables.

## Payments (WeChat/Alipay/etc.)

- Core interface: `app/utils/payments.py` `PaymentProvider`
- Resolver env var: `PAYMENT_PROVIDER_RESOLVER`
- Format: `"yourpkg.payments:resolve_provider"`

Example in this repo: `company_integration/payments.py` with resolver `"company_integration.payments:resolve_provider"`.

Your resolver should be a callable:

```python
def resolve_provider(method: str):
    # return a PaymentProvider instance or None
    ...
```

The core app will call `resolve_provider(method)` for each payment method; if it returns `None`,
the built-in fallback providers are used (`mock`, `wechat`, `alipay`).

Notes:
- In production, unsigned callbacks should stay blocked (`PAYMENT_INSECURE_CALLBACKS=False`).
- Implement signature verification and parsing inside your provider's `verify_and_parse_callback`.

## Logistics / Shipping (SF Express/etc.)

- Core interface: `app/utils/logistics.py` `LogisticsProvider`
- Webhook endpoint: `POST /logistics/<provider>/notify`
- Resolver env var: `LOGISTICS_PROVIDER_RESOLVER`
- Format: `"yourpkg.logistics:resolve_provider"`

Example in this repo: `company_integration/logistics.py` with resolver `"company_integration.logistics:resolve_provider"`.

Your resolver should be a callable:

```python
def resolve_provider(name: str):
    # return a LogisticsProvider instance or None
    ...
```

The core app provides a `shipments` table (`app/models/shipment.py`) for storing tracking state.

## Security toggles for dev/staging only

- `PAYMENT_INSECURE_CALLBACKS=True` allows accepting normalized JSON callbacks without signature verification.
- `LOGISTICS_INSECURE_CALLBACKS=True` allows accepting simplified logistics callbacks without verification.

These must remain `False` in production.
