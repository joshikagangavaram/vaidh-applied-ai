"""Contracts between UI and future independently testable modules."""
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol,Sequence
@dataclass(frozen=True,slots=True)
class SourceRef:
    source_id:str; version_id:str|None; scope:str; path:Path|None=None
@dataclass(frozen=True,slots=True)
class Passage:
    source:SourceRef; text:str; start:int; end:int
@dataclass(frozen=True,slots=True)
class SearchRequest:
    question:str; scope:str; court:str|None=None; decision_date_to:str|None=None; document_type:str|None=None
class DocumentProcessor(Protocol):
    def extract(self,source:SourceRef,page_numbers:Sequence[int]|None=None)->Sequence[Passage]: ...
class LegalRetriever(Protocol):
    def search(self,request:SearchRequest,limit:int=5)->Sequence[Passage]: ...
class EvidenceChecker(Protocol):
    def check(self,claim:str,evidence:Passage,scope:str)->str: ...
class MeetingRolePredictor(Protocol):
    def predict(self,meeting_id:str,span_id:str,context:str)->str: ...
