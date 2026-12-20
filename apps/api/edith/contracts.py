from datetime import datetime, timezone
from uuid import uuid4
import hashlib
from pydantic import BaseModel, Field, ConfigDict, field_validator
from typing import Literal
from .retrieval import normalize_url, normalize_excerpt

def utc(): return datetime.now(timezone.utc).isoformat()
def uid(): return str(uuid4())
def digest(token): return hashlib.sha256(token.encode()).hexdigest()

class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=3, max_length=254, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
    password: str = Field(min_length=10, max_length=128)

class ProjectInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=120)
    idea: str = Field(min_length=1, max_length=8000)
    segment: str = Field(default="", max_length=300)
    geography: str = Field(default="", max_length=150)

class HypothesisInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    statement: str = Field(min_length=1, max_length=1000)
    metric: str = Field(min_length=1, max_length=250)
    threshold: str = Field(min_length=1, max_length=250)

class EvidenceInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    title: str = Field(min_length=1,max_length=150)
    url: str = Field(default="", max_length=1500, pattern=r"^(https?://[^\s]+)?$")
    excerpt: str = Field(min_length=1,max_length=4000)


    @field_validator("url")
    @classmethod
    def url_valid(cls, value):
        return normalize_url(value)

    @field_validator("excerpt")
    @classmethod
    def excerpt_valid(cls, value):
        return normalize_excerpt(value)


class RetrievalInput(BaseModel):
    model_config = ConfigDict(extra="forbid",str_strip_whitespace=True)
    query: str = Field(min_length=1,max_length=240)
    k: int = Field(default=5,ge=1,le=10)
    method: Literal["lexical","hash","hybrid"] = "hybrid"
