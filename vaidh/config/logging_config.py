"""Structured JSON logging. Do not pass source text in log context."""
import json,logging
from datetime import datetime,timezone
class JsonFormatter(logging.Formatter):
    def format(self,record):
        item={"timestamp":datetime.fromtimestamp(record.created,timezone.utc).isoformat(),"level":record.levelname,"logger":record.name,"message":record.getMessage()}
        if record.exc_info: item["exception"]=self.formatException(record.exc_info)
        return json.dumps(item,ensure_ascii=False)
def configure_logging(level="INFO"):
    logger=logging.getLogger("vaidh"); logger.setLevel(getattr(logging,level.upper(),logging.INFO)); logger.propagate=False
    if not logger.handlers:
        handler=logging.StreamHandler(); handler.setFormatter(JsonFormatter()); logger.addHandler(handler)
    return logger
