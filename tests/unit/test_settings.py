import os,unittest
from unittest.mock import patch
from config.settings import Settings
class SettingsTests(unittest.TestCase):
    def test_defaults_and_absolute_paths(self):
        with patch.dict(os.environ,{},clear=True): s=Settings.from_env()
        self.assertEqual(s.environment,"local"); self.assertEqual(s.log_level,"INFO"); self.assertTrue(s.data_dir.is_absolute())
    def test_overrides(self):
        with patch.dict(os.environ,{"VAIDH_ENV":"test","VAIDH_LOG_LEVEL":"DEBUG"},clear=True): s=Settings.from_env()
        self.assertEqual((s.environment,s.log_level),("test","DEBUG"))
    def test_bad_level_rejected(self):
        with patch.dict(os.environ,{"VAIDH_LOG_LEVEL":"TRACE"},clear=True):
            with self.assertRaises(ValueError): Settings.from_env()
    def test_upload_limit_must_be_positive(self):
        with patch.dict(os.environ,{"VAIDH_MAX_UPLOAD_BYTES":"0"},clear=True):
            with self.assertRaises(ValueError): Settings.from_env()
