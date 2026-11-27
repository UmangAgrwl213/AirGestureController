import unittest

from ui import MainWindow


class DesktopUiSmokeTests(unittest.TestCase):
    def test_main_window_builds_complete_mapping_matrix(self):
        window = MainWindow()
        try:
            window.update_idletasks()
            self.assertEqual(
                len(window.pages["GesturesPage"].ui_elements),
                len(window.pages["DashboardPage"].sim_gesture_menu.cget("values")) * 2,
            )
        finally:
            window.destroy()


if __name__ == "__main__":
    unittest.main()
