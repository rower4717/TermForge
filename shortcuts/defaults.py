"""Explicit allowlist of built-in modules for packaging and testing."""
from .core import Registry
from .ctrl_c import MODULE as CTRL_C
from .ctrl_v import MODULE as CTRL_V

def build_registry(disabled: tuple[str, ...] = ()) -> Registry:
    registry = Registry()
    for module in (CTRL_C, CTRL_V):
        registry.register(module)
    for module_id in disabled:
        registry.enable(module_id, False)
    return registry
