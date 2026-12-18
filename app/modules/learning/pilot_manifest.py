"""Offline validation of the editorial pilot manifest; never public or auto-seeded."""
from pathlib import Path
import json
from datetime import date
from typing import Literal
from pydantic import Field,model_validator
from app.modules.learning.question_bank import StrictInput,RevisionInput
from app.modules.learning.planned_topics import find_topic

class PilotItem(StrictInput):
    category_slug:str=Field(min_length=1,max_length=100)
    topic_slug:str=Field(min_length=1,max_length=100)
    question_slug:str=Field(min_length=1,max_length=100,pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    revision:RevisionInput

class PilotManifest(StrictInput):
    schema_version:Literal[1]
    status:Literal["draft_pending_independent_review"]
    source_access_date:str
    batch:str=Field(min_length=1,max_length=100)
    items:list[PilotItem]=Field(min_length=1,max_length=50)
    @model_validator(mode="after")
    def validate_catalog(self):
        if date.fromisoformat(self.source_access_date).isoformat()!=self.source_access_date:
            raise ValueError("Invalid source access date")
        keys=set()
        for item in self.items:
            key=(item.category_slug,item.topic_slug,item.question_slug)
            if key in keys or not find_topic(item.category_slug,item.topic_slug):
                raise ValueError("Duplicate question identity or unknown topic")
            keys.add(key)
        return self

def read_pilot_manifest(path:Path):
    raw=path.read_bytes()
    if len(raw)>256000:raise ValueError("Manifest too large")
    return PilotManifest.model_validate(json.loads(raw))
