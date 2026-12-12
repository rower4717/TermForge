import unittest
from unittest.mock import Mock
from shortcuts.core import Context, Shortcut
from shortcuts.defaults import build_registry

class RegistryTests(unittest.TestCase):
    def setUp(self):
        self.registry = build_registry()
        self.context = Mock(spec=Context)
        self.context.selected_text.return_value = "selection"
        self.context.clipboard_text.return_value = "paste"

    def test_disable_and_enable_independently(self):
        self.registry.enable("ctrl_c", False)
        self.assertFalse(self.registry.dispatch("Ctrl+C", self.context))
        self.context.copy_to_clipboard.assert_not_called()
        self.assertTrue(self.registry.dispatch("Ctrl+V", self.context))
        self.context.paste_text.assert_called_once_with("paste")
        self.registry.enable("ctrl_c")
        self.assertTrue(self.registry.dispatch("Ctrl+C", self.context))
        self.context.copy_to_clipboard.assert_called_once_with("selection")

    def test_replace_one_module(self):
        replacement = Mock()
        self.registry.register(Shortcut("ctrl_c", "Ctrl+C", replacement))
        self.assertTrue(self.registry.dispatch("Ctrl+C", self.context))
        replacement.assert_called_once_with(self.context)
        self.context.copy_to_clipboard.assert_not_called()
        self.assertTrue(self.registry.dispatch("Ctrl+V", self.context))
        self.context.paste_text.assert_called_once_with("paste")

    def test_unregister_and_unknown_key(self):
        self.registry.unregister("ctrl_v")
        self.assertFalse(self.registry.dispatch("Ctrl+V", self.context))
        self.assertFalse(self.registry.dispatch("Ctrl+F", self.context))
        self.assertTrue(self.registry.dispatch("Ctrl+C", self.context))

    def test_reject_conflicts_and_incompatible_api(self):
        with self.assertRaises(ValueError):
            self.registry.register(Shortcut("other", "Ctrl+C", Mock()))
        with self.assertRaises(ValueError):
            self.registry.register(Shortcut("other", "Ctrl+F", Mock(), 999))
        self.assertTrue(self.registry.dispatch("Ctrl+C", self.context))

    def test_module_exception_does_not_replace_other_modules(self):
        self.registry.register(Shortcut("ctrl_c", "Ctrl+C", Mock(side_effect=RuntimeError)))
        with self.assertRaises(RuntimeError):
            self.registry.dispatch("Ctrl+C", self.context)
        self.assertTrue(self.registry.dispatch("Ctrl+V", self.context))

    def test_initial_disabled_configuration(self):
        registry = build_registry(("ctrl_v",))
        self.assertFalse(registry.dispatch("Ctrl+V", self.context))
        self.assertTrue(registry.dispatch("Ctrl+C", self.context))

if __name__ == "__main__":
    unittest.main()
