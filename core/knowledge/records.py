"""Typed knowledge records; persistence is provided by the local data layer."""
from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass(slots=True)
class KnowledgeRecord:
    record_id: str
    title: str
    content: str
    source_uri: str = ""
    source_type: str = "user"
    tags: list[str] = field(default_factory=list)
    created_at: str = ""
    updated_at: str = ""

    def __post_init__(self) -> None:
        now = datetime.now(timezone.utc).isoformat()
        self.created_at = self.created_at or now
        self.updated_at = self.updated_at or now
        if not self.record_id or not self.title or len(self.content) > 100_000:
            raise ValueError("Knowledge record requires an ID/title and content <= 100 KB.")
