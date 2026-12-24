import json,logging,unittest
from config.logging_config import JsonFormatter,configure_logging
class LoggingTests(unittest.TestCase):
    def test_json_format(self):
        rec=logging.LogRecord("vaidh.test",logging.INFO,"",0,"startup_complete",(),None); out=json.loads(JsonFormatter().format(rec))
        self.assertEqual(out["message"],"startup_complete"); self.assertIn("timestamp",out)
    def test_setup_idempotent(self):
        logger=logging.getLogger("vaidh"); old=logger.handlers[:]
        try:
            logger.handlers.clear(); first=configure_logging(); count=len(first.handlers); second=configure_logging("DEBUG")
            self.assertIs(first,second); self.assertEqual(count,len(second.handlers))
        finally: logger.handlers.clear(); logger.handlers.extend(old)
