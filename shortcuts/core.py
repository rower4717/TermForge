"""Version 1 of the interface shared by all keyboard modules."""
from dataclasses import dataclass
from typing import Callable, Protocol

API_VERSION = 1

class Context(Protocol):
    def selected_text(self) -> str | None: ...
    def copy_to_clipboard(self, text: str) -> None: ...
    def clipboard_text(self) -> str | None: ...
    def send_interrupt(self) -> None: ...
    def paste_text(self, text: str) -> None: ...

@dataclass(frozen=True)
class Shortcut:
    id: str
    key: str
    run: Callable[[Context], None]
    api_version: int = API_VERSION

class Registry:
    """Register or replace one module without changing any other module."""
    def __init__(self):
        self._modules: dict[str, Shortcut] = {}
        self._disabled: set[str] = set()

    def register(self, module: Shortcut) -> None:
        if module.api_version != API_VERSION:
            raise ValueError("Unsupported shortcut API version")
        if not module.id or not module.key or not callable(module.run):
            raise ValueError("Invalid shortcut module")
        if any(m.key == module.key and m.id != module.id
               for m in self._modules.values()):
            raise ValueError("Shortcut key already registered")
        self._modules[module.id] = module

    def enable(self, module_id: str, enabled: bool = True) -> None:
        if module_id not in self._modules:
            raise KeyError(module_id)
        if enabled:
            self._disabled.discard(module_id)
        else:
            self._disabled.add(module_id)

    def unregister(self, module_id: str) -> None:
        del self._modules[module_id]
        self._disabled.discard(module_id)

    def dispatch(self, key: str, context: Context) -> bool:
        """Return False for an unhandled key. Adapter must normalize key names."""
        for module in self._modules.values():
            if module.key == key and module.id not in self._disabled:
                module.run(context)
                return True
        return False
