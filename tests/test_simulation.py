import unittest

from modules.simulation import GestureSimulation


class GestureSimulationTests(unittest.TestCase):
    def test_running_simulation_renders_frame(self):
        simulation = GestureSimulation(frame_width=320, frame_height=240)

        self.assertIsNone(simulation.get_frame())
        simulation.start()
        frame = simulation.get_frame()

        self.assertEqual(frame.shape, (240, 320, 3))
        simulation.stop()
        self.assertIsNone(simulation.get_frame())

    def test_simulated_gesture_updates_state_and_callback(self):
        events = []
        simulation = GestureSimulation(callback=events.append)
        simulation.start()

        simulation.simulate_gesture("victory")

        self.assertEqual(simulation.current_gesture, "victory")
        self.assertEqual(
            events[-1],
            "SIMULATED_GESTURE: VICTORY (NO ACTION EXECUTED)",
        )

    def test_rejects_unknown_gesture(self):
        simulation = GestureSimulation()
        simulation.start()

        with self.assertRaises(ValueError):
            simulation.simulate_gesture("unknown")

    def test_every_supported_gesture_renders(self):
        simulation = GestureSimulation(frame_width=320, frame_height=240)
        simulation.start()

        for gesture in GestureSimulation.gestures:
            with self.subTest(gesture=gesture):
                simulation.simulate_gesture(gesture)
                self.assertEqual(simulation.get_frame().shape, (240, 320, 3))


if __name__ == "__main__":
    unittest.main()
