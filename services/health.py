"""Read-only runtime and module status."""
import importlib.util,os,platform,shutil,sys
from dataclasses import asdict,dataclass
from pathlib import Path
from config.settings import Settings
@dataclass(frozen=True,slots=True)
class HealthReport:
    app:str; environment:str; python_version:str; platform:str; data_directory_exists:bool; disk_free_bytes:int; ai_modules:dict[str,str]
    def to_dict(self): return asdict(self)
def get_health(settings:Settings)->HealthReport:
    root=settings.data_dir
    try: free=shutil.disk_usage(root if root.exists() else root.parent).free
    except OSError: free=0
    pdf_ready = importlib.util.find_spec("pymupdf") is not None
    ocr_ready = bool(shutil.which("tesseract") or (os.getenv("VAIDH_TESSERACT_CMD") and Path(os.environ["VAIDH_TESSERACT_CMD"]).is_file()))
    modules = {"document_processing":"native PDF ready" if pdf_ready else "PyMuPDF unavailable", "OCR":"Tesseract available" if ocr_ready else "Tesseract not installed", "retrieval":"not configured", "reranking":"not configured", "knowledge_graph":"not configured", "evidence_analysis":"not configured", "meeting_intelligence":"not configured", "optimization":"not configured"}
    return HealthReport(settings.app_name,settings.environment,sys.version.split()[0],f"{platform.system()} {platform.machine()}",root.is_dir(),free,modules)

