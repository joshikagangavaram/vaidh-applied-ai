import tempfile,unittest
from pathlib import Path
from config.settings import Settings
from services.health import get_health
class HealthTests(unittest.TestCase):
    def test_missing_modules_reported_honestly(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp); s=Settings(data_dir=root/"missing",artifacts_dir=root,logs_dir=root); report=get_health(s)
        self.assertFalse(report.data_directory_exists); self.assertEqual(report.ai_modules["reranking"],"not configured"); self.assertGreater(report.disk_free_bytes,0)

