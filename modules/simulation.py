import math

import cv2
import numpy as np


class GestureSimulation:
    """Generate a camera-free hand-tracking preview for the desktop dashboard."""

    gestures = (
        "pinch_index",
        "pinch_middle",
        "pinch_ring",
        "pinch_pinky",
        "double_pinch_index",
        "fist",
        "victory",
        "open_palm",
        "thumb_up",
        "l_shape",
        "three_fingers",
        "rock_on",
        "clutch",
        "swipe_left",
        "swipe_right",
        "swipe_up",
        "swipe_down",
        "poke_forward",
        "pull_back",
    )

    def __init__(self, callback=None, frame_width=960, frame_height=540):
        self.callback = callback
        self.frame_width = frame_width
        self.frame_height = frame_height
        self.running = False
        self.frame_number = 0
        self.current_gesture = "open_palm"

    def start(self):
        self.running = True
        if self.callback:
            self.callback("SIMULATION_STARTED: CAMERA_AND_SYSTEM_INPUT_DISABLED")

    def stop(self):
        self.running = False
        if self.callback:
            self.callback("SIMULATION_STOPPED")

    def simulate_gesture(self, gesture):
        if not self.running:
            return
        if gesture not in self.gestures:
            raise ValueError(f"Unsupported simulated gesture: {gesture}")
        self.current_gesture = gesture
        if self.callback:
            self.callback(f"SIMULATED_GESTURE: {gesture.upper()} (NO ACTION EXECUTED)")

    def get_frame(self):
        if not self.running:
            return None

        self.frame_number += 1
        frame = np.full(
            (self.frame_height, self.frame_width, 3),
            (12, 16, 20),
            dtype=np.uint8,
        )
        self._draw_grid(frame)
        self._draw_hand(frame)
        self._draw_status(frame)
        return frame

    def _draw_grid(self, frame):
        color = (28, 35, 40)
        for x in range(0, self.frame_width, 48):
            cv2.line(frame, (x, 0), (x, self.frame_height), color, 1)
        for y in range(0, self.frame_height, 48):
            cv2.line(frame, (0, y), (self.frame_width, y), color, 1)

    def _draw_hand(self, frame):
        center_x = self.frame_width // 2
        center_y = self.frame_height // 2 + 35
        sway = int(math.sin(self.frame_number / 30) * 18)
        palm = (center_x + sway, center_y)
        fingers_up = {
            "open_palm": (True, True, True, True, True),
            "fist": (False, False, False, False, False),
            "victory": (False, True, True, False, False),
            "pinch_index": (True, False, False, False, True),
            "pinch_middle": (False, True, False, False, True),
            "pinch_ring": (False, False, True, False, True),
            "pinch_pinky": (False, False, False, True, True),
            "double_pinch_index": (True, False, False, False, True),
            "thumb_up": (True, False, False, False, False),
            "l_shape": (True, True, False, False, False),
            "three_fingers": (False, True, True, True, False),
            "rock_on": (False, True, False, False, True),
            "clutch": (False, True, True, True, True),
            "swipe_left": (True, True, True, True, True),
            "swipe_right": (True, True, True, True, True),
            "swipe_up": (True, True, True, True, True),
            "swipe_down": (True, True, True, True, True),
            "poke_forward": (False, True, False, False, False),
            "pull_back": (False, True, False, False, False),
        }[self.current_gesture]

        bases = [
            (center_x - 74, center_y - 10),
            (center_x - 42, center_y - 48),
            (center_x - 5, center_y - 58),
            (center_x + 32, center_y - 48),
            (center_x + 67, center_y - 25),
        ]
        lengths = (74, 112, 128, 112, 82)
        accent = (176, 195, 168)

        cv2.ellipse(frame, palm, (84, 66), 0, 0, 360, accent, 3)
        for index, (base, length, raised) in enumerate(zip(bases, lengths, fingers_up)):
            bx, by = base
            if raised:
                tip = (bx + sway, by - length)
            else:
                tip = (center_x + (index - 2) * 25 + sway, center_y - 4)
            cv2.line(frame, palm, base, accent, 3, cv2.LINE_AA)
            cv2.line(frame, base, tip, accent, 4, cv2.LINE_AA)
            cv2.circle(frame, tip, 7, (255, 255, 255), -1, cv2.LINE_AA)

        cv2.circle(frame, palm, 8, (212, 163, 115), -1, cv2.LINE_AA)
        cursor_x = int(center_x + math.sin(self.frame_number / 24) * 180)
        cursor_y = int(center_y + math.cos(self.frame_number / 36) * 90)
        cv2.circle(frame, (cursor_x, cursor_y), 10, (115, 163, 212), 2)
        cv2.circle(frame, (cursor_x, cursor_y), 3, (255, 255, 255), -1)

    def _draw_status(self, frame):
        cv2.putText(
            frame,
            "SIMULATED SENSOR FEED",
            (24, 38),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.65,
            (176, 195, 168),
            2,
            cv2.LINE_AA,
        )
        cv2.putText(
            frame,
            "CAMERA OFF  |  SYSTEM INPUT OFF",
            (24, self.frame_height - 22),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.48,
            (150, 160, 170),
            1,
            cv2.LINE_AA,
        )
        label = self.current_gesture.replace("_", " ").upper()
        cv2.putText(
            frame,
            f"GESTURE: {label}",
            (self.frame_width - 300, 38),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (212, 163, 115),
            2,
            cv2.LINE_AA,
        )
