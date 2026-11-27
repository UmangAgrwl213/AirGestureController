import unittest
from unittest.mock import patch

from modules.controller import SystemController


class SystemControllerTests(unittest.TestCase):
    @staticmethod
    def landmarks(pinching=False):
        landmarks = [[index, 0, 0, 0.5, 0.5, 0.0] for index in range(21)]
        landmarks[0][3:5] = [0.0, 0.0]
        landmarks[9][3:5] = [0.5, 0.0]
        landmarks[4][3:5] = [0.2, 0.2]
        landmarks[8][3:5] = [0.21, 0.2] if pinching else [0.5, 0.5]
        return landmarks

    @patch("modules.controller.pyautogui.size", return_value=(1920, 1080))
    def test_smoothing_setting_updates_one_euro_cutoff(self, _screen_size):
        controller = SystemController(smoothing=7)
        controller.set_smoothing(7)

        self.assertEqual(controller.filter_x.min_cutoff, 0.5)
        controller.set_smoothing(14)

        self.assertEqual(controller.smoothing, 14)
        self.assertEqual(controller.filter_x.min_cutoff, 0.25)
        self.assertEqual(controller.filter_y.min_cutoff, 0.25)

    @patch("modules.controller.pyautogui.size", return_value=(1920, 1080))
    @patch("modules.controller.pyautogui.click")
    def test_shape_mapping_triggers_once_until_shape_changes(
        self, click, _screen_size
    ):
        controller = SystemController()
        controller.config = {"rock_on_left": {"action": "click", "button": "left"}}
        landmarks = self.landmarks()

        controller.process_gestures(landmarks, [], "Left", "rock_on")
        controller.process_gestures(landmarks, [], "Left", "rock_on")
        controller.process_gestures(landmarks, [], "Left", "open_palm")
        controller.process_gestures(landmarks, [], "Left", "rock_on")

        self.assertEqual(click.call_count, 2)

    @patch("modules.controller.pyautogui.size", return_value=(1920, 1080))
    @patch("modules.controller.pyautogui.click")
    def test_pinch_index_can_use_legacy_ok_sign_mapping(self, click, _screen_size):
        controller = SystemController()
        controller.config = {
            "ok_sign_right": {"action": "click", "button": "left"}
        }

        triggered = controller.process_gestures(
            self.landmarks(pinching=True), [], "Right", "pinch_index"
        )

        self.assertEqual(triggered, "ok_sign_right")
        click.assert_called_once_with(button="left", clicks=1)

    @patch("modules.controller.pyautogui.size", return_value=(1920, 1080))
    @patch("modules.controller.pyautogui.mouseUp")
    @patch("modules.controller.pyautogui.mouseDown")
    def test_missing_hand_releases_drag_and_resets_gesture_state(
        self, mouse_down, mouse_up, _screen_size
    ):
        controller = SystemController()
        controller.execute_action({"action": "drag", "button": "right"})
        controller.clutch_mode = True
        controller.last_pinch_time = 1
        controller.states["fist"]["active"] = True

        controller.process_gestures([], [])

        mouse_down.assert_called_once_with(button="right")
        mouse_up.assert_called_once_with(button="right")
        self.assertFalse(controller.is_dragging)
        self.assertFalse(controller.clutch_mode)
        self.assertEqual(controller.last_pinch_time, 0)
        self.assertFalse(controller.states["fist"]["active"])
        self.assertEqual(controller.history, [])
        self.assertEqual(controller.depth_history, [])


if __name__ == "__main__":
    unittest.main()
