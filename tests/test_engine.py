import unittest
from unittest.mock import MagicMock, patch


class GestureEngineTests(unittest.TestCase):
    @patch("modules.engine.SystemController")
    @patch("modules.engine.HandDetector")
    def test_each_hand_receives_an_independent_gesture_controller(
        self, _hand_detector, system_controller
    ):
        from modules.engine import GestureEngine

        right_controller = MagicMock()
        left_controller = MagicMock()
        system_controller.side_effect = [right_controller, left_controller]
        engine = GestureEngine()

        self.assertIs(engine.controller_for_hand("Right"), right_controller)
        self.assertIs(engine.controller_for_hand("Left"), left_controller)
        self.assertIs(engine.controller_for_hand("Left"), left_controller)
        self.assertEqual(system_controller.call_count, 2)

    @patch("modules.engine.SystemController")
    @patch("modules.engine.HandDetector")
    @patch("modules.engine.cv2.VideoCapture")
    def test_stop_before_camera_initialization_prevents_engine_start(
        self, video_capture, hand_detector, system_controller
    ):
        from modules.engine import GestureEngine

        capture = MagicMock()
        capture.isOpened.return_value = True
        video_capture.return_value = capture
        events = []
        engine = GestureEngine(callback=events.append)

        engine.stop()
        engine.run()

        self.assertFalse(engine.running)
        self.assertNotIn("ENGINE_CONNECTED_TO_HARDWARE", events)
        self.assertEqual(events[-1], "ENGINE_RESOURCES_RELEASED")
        capture.release.assert_called_once_with()
        hand_detector.return_value.close.assert_called_once_with()
        self.assertEqual(system_controller.return_value.release_drag.call_count, 2)


if __name__ == "__main__":
    unittest.main()
