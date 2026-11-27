import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from ui import GesturesPage, MainWindow


class FakeVariable:
    def __init__(self, value=""):
        self.value = value

    def get(self):
        return self.value

    def set(self, value):
        self.value = value


class DesktopMappingTests(unittest.TestCase):
    def make_controller(self, mapping):
        action = FakeVariable(mapping.get("action", "press"))
        value = FakeVariable()
        page = SimpleNamespace(
            ui_elements={"gesture": {"action": action, "value": value}},
            get_config_val=lambda config: GesturesPage.get_config_val(None, config),
        )
        controller = SimpleNamespace(
            mappings={"gesture": mapping},
            pages={"GesturesPage": page},
            save_to_file=Mock(),
        )
        return controller, action, value

    def test_action_change_persists_and_initializes_scroll_parameter(self):
        controller, _action, value = self.make_controller(
            {"action": "click", "button": "left"}
        )

        MainWindow.update_mapping_action(controller, "gesture", "scroll")

        self.assertEqual(controller.mappings["gesture"]["action"], "scroll")
        self.assertEqual(controller.mappings["gesture"]["amount"], 100)
        self.assertEqual(value.get(), "100")
        controller.save_to_file.assert_called_once()

    def test_scroll_and_drag_values_use_action_specific_fields(self):
        controller, action, _value = self.make_controller(
            {"action": "scroll", "amount": 100}
        )

        MainWindow.update_mapping_val(controller, "gesture", "250")
        self.assertEqual(controller.mappings["gesture"]["amount"], 250)
        self.assertNotIn("key", controller.mappings["gesture"])

        action.set("drag")
        MainWindow.update_mapping_val(controller, "gesture", "right")
        self.assertEqual(controller.mappings["gesture"]["button"], "right")

    def test_mapping_switch_adds_and_removes_configuration(self):
        action = FakeVariable("press")
        value = FakeVariable("space")
        controller = SimpleNamespace(
            mappings={},
            pages={
                "GesturesPage": SimpleNamespace(
                    ui_elements={
                        "gesture": {"action": action, "value": value}
                    }
                )
            },
            save_to_file=Mock(),
        )

        MainWindow.set_mapping_enabled(controller, "gesture", True)
        self.assertEqual(
            controller.mappings["gesture"],
            {"action": "press", "key": "space"},
        )

        MainWindow.set_mapping_enabled(controller, "gesture", False)
        self.assertNotIn("gesture", controller.mappings)
        self.assertEqual(controller.save_to_file.call_count, 2)


if __name__ == "__main__":
    unittest.main()
