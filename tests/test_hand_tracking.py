import unittest

from modules.hand_tracking import HandDetector


class HandTrackingTests(unittest.TestCase):
    @staticmethod
    def landmarks(pinched_tip):
        landmarks = [[index, 0, 0, 0.8, 0.8, 0.0] for index in range(21)]
        landmarks[0][3:5] = [0.0, 0.0]
        landmarks[9][3:5] = [0.5, 0.0]
        landmarks[4][3:5] = [0.2, 0.2]
        landmarks[pinched_tip][3:5] = [0.21, 0.2]
        return landmarks

    def test_identifies_each_thumb_to_finger_pinch(self):
        expected_shapes = {
            8: "pinch_index",
            12: "pinch_middle",
            16: "pinch_ring",
            20: "pinch_pinky",
        }

        for tip_id, expected_shape in expected_shapes.items():
            with self.subTest(tip_id=tip_id):
                shape = HandDetector.get_pinch_shape(
                    None, self.landmarks(tip_id)
                )
                self.assertEqual(shape, expected_shape)


if __name__ == "__main__":
    unittest.main()
