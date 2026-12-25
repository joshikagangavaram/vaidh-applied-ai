import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest


class AppNavigationTests(unittest.TestCase):
    def test_all_navigation_destinations_render_without_errors(self):
        app = Path(__file__).resolve().parents[2] / "app.py"
        test_app = AppTest.from_file(str(app)).run(timeout=30)
        self.assertFalse(test_app.exception)
        self.assertEqual(test_app.radio[0].options, [
            "Dashboard", "Document Intelligence", "Legal Research",
            "Evidence Analysis", "Meeting Intelligence", "System & Performance",
        ])
        for destination in test_app.radio[0].options:
            test_app.radio[0].set_value(destination).run(timeout=30)
            self.assertFalse(test_app.exception, f"Navigation failed for {destination}")


if __name__ == "__main__":
    unittest.main()
