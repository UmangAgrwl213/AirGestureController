import json
import tempfile
import unittest
from pathlib import Path

from modules.config_io import write_json_atomic


class ConfigIoTests(unittest.TestCase):
    def test_atomic_write_replaces_config_and_leaves_no_temporary_file(self):
        with tempfile.TemporaryDirectory() as directory:
            config_path = Path(directory) / "config.json"
            config_path.write_text('{"old": true}', encoding="utf-8")

            write_json_atomic(config_path, {"settings": {"smoothing": 7}})

            self.assertEqual(
                json.loads(config_path.read_text(encoding="utf-8")),
                {"settings": {"smoothing": 7}},
            )
            self.assertEqual(list(config_path.parent.glob(".config.json.*.tmp")), [])


if __name__ == "__main__":
    unittest.main()
