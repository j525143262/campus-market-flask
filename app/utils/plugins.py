"""
Plugin loader helpers.

This project supports enterprise-specific integrations (payments/logistics/etc.)
via import-string resolvers to avoid hard-coding third-party SDKs here.

Import string format:
  "package.module:object_name"
"""

from __future__ import annotations

from importlib import import_module


class PluginLoadError(RuntimeError):
    pass


def load_object(spec: str):
    if not spec or not isinstance(spec, str):
        raise PluginLoadError("Empty plugin spec")
    if ":" not in spec:
        raise PluginLoadError("Plugin spec must be in format 'module:object'")

    module_name, attr_name = spec.split(":", 1)
    module_name = module_name.strip()
    attr_name = attr_name.strip()
    if not module_name or not attr_name:
        raise PluginLoadError("Plugin spec must be in format 'module:object'")

    try:
        module = import_module(module_name)
    except Exception as e:
        raise PluginLoadError(f"Failed to import module '{module_name}': {e.__class__.__name__}") from e

    try:
        return getattr(module, attr_name)
    except Exception as e:
        raise PluginLoadError(f"Module '{module_name}' has no attribute '{attr_name}'") from e

