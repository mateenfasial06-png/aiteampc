"""Persistent local knowledge library with source metadata and archive controls."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from urllib.parse import urlparse
from uuid import uuid4

try:
    from app.database import get_connection, record_audit_event
except ModuleNotFoundError:
    from apps.backend.app.database import get_connection, record_audit_event

from core.memory.store import MemoryStore


class KnowledgeStore:
    def create(self, *, title: str, content: str, source_uri: str = "",
               source_type: str = "user", tags: list[str] | None = None) -> dict:
        clean_title = title.strip()
        clean_content = content.strip()
        clean_source = source_uri.strip()
        clean_type = source_type.strip()
        clean_tags = self._validate_tags(tags or [])
        if not clean_title or len(clean_title) > 240:
            raise ValueError("Knowledge title must contain 1-240 characters.")
        if not clean_content or len(clean_content) > 100000:
            raise ValueError("Knowledge content must contain 1-100000 characters.")
        if len(clean_source) > 2000 or len(clean_type) > 80:
            raise ValueError("Knowledge source metadata is too long.")
        if clean_source:
            parsed = urlparse(clean_source)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                raise ValueError("Knowledge source must be an absolute HTTP or HTTPS URL.")
        MemoryStore._reject_secrets(clean_content)
        record_id = str(uuid4())
        now = datetime.now(timezone.utc).isoformat()
        with get_connection() as connection:
            connection.execute(
                """INSERT INTO knowledge_records
                   (id,title,content,source_uri,source_type,tags_json,version,created_at,updated_at,archived_at)
                   VALUES (?,?,?,?,?,?,1,?,?,NULL)""",
                (record_id, clean_title, clean_content, clean_source, clean_type,
                 json.dumps(clean_tags, ensure_ascii=False), now, now),
            )
        record_audit_event("knowledge_record_created", actor="local_user", target=record_id,
                           outcome="success", metadata={"source_type": clean_type, "tag_count": len(clean_tags)})
        return self.get(record_id)

    def list(self, *, search: str = "", tag: str | None = None, include_archived: bool = False,
             limit: int = 100) -> list[dict]:
        if not 1 <= limit <= 500:
            raise ValueError("Knowledge limit must be between 1 and 500.")
        query = search.strip().casefold()
        if len(query) > 200:
            raise ValueError("Knowledge search text is limited to 200 characters.")
        if tag is not None and (not tag.strip() or len(tag) > 60):
            raise ValueError("Invalid knowledge tag filter.")
        with get_connection() as connection:
            rows = connection.execute(
                """SELECT * FROM knowledge_records
                   WHERE (?=1 OR archived_at IS NULL)
                   ORDER BY updated_at DESC LIMIT 1000""",
                (1 if include_archived else 0,),
            ).fetchall()
        results = []
        for row in rows:
            tags = json.loads(row["tags_json"] or "[]")
            if query and query not in (row["title"] + " " + row["content"] + " " + row["source_uri"]).casefold():
                continue
            if tag and tag.casefold() not in {item.casefold() for item in tags}:
                continue
            item = dict(row)
            item["tags"] = tags
            item.pop("tags_json", None)
            results.append(item)
            if len(results) >= limit:
                break
        return results

    def search_relevant(self, query: str, *, limit: int = 5) -> list[dict]:
        """Return a small relevance-ranked set of non-archived local reference records."""
        if not 1 <= limit <= 10:
            raise ValueError("Knowledge relevance limit must be between 1 and 10.")
        terms = {
            token for token in "".join(ch.lower() if ch.isalnum() else " " for ch in query).split()
            if len(token) >= 3
        }
        if not terms:
            return []
        candidates = self.list(limit=300)
        ranked = []
        for item in candidates:
            title = item["title"].casefold()
            content = item["content"].casefold()
            tags = " ".join(item["tags"]).casefold()
            score = sum(4 for term in terms if term in title)
            score += sum(2 for term in terms if term in tags)
            score += sum(1 for term in terms if term in content)
            if score:
                ranked.append((score, item))
        ranked.sort(key=lambda pair: (pair[0], pair[1]["updated_at"]), reverse=True)
        return [item for _, item in ranked[:limit]]

    def get(self, record_id: str) -> dict:
        with get_connection() as connection:
            row = connection.execute("SELECT * FROM knowledge_records WHERE id=?", (record_id,)).fetchone()
        if row is None:
            raise KeyError("Knowledge record not found.")
        result = dict(row)
        result["tags"] = json.loads(result.pop("tags_json") or "[]")
        return result

    def update(self, record_id: str, *, title: str, content: str,
               source_uri: str = "", source_type: str = "user",
               tags: list[str] | None = None, expected_version: int | None = None) -> dict:
        current = self.get(record_id)
        if current.get("archived_at"):
            raise RuntimeError("Archived knowledge records must be restored before editing.")
        if expected_version is not None and expected_version != current["version"]:
            raise RuntimeError("Knowledge record changed since it was opened; refresh before editing.")
        clean_title, clean_content = title.strip(), content.strip()
        clean_source, clean_type = source_uri.strip(), source_type.strip()
        clean_tags = self._validate_tags(tags or [])
        if not clean_title or len(clean_title) > 240 or not clean_content or len(clean_content) > 100000:
            raise ValueError("Knowledge title/content length is invalid.")
        if len(clean_source) > 2000 or len(clean_type) > 80:
            raise ValueError("Knowledge source metadata is too long.")
        if clean_source:
            parsed = urlparse(clean_source)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                raise ValueError("Knowledge source must be an absolute HTTP or HTTPS URL.")
        MemoryStore._reject_secrets(clean_content)
        now = datetime.now(timezone.utc).isoformat()
        with get_connection() as connection:
            connection.execute(
                """INSERT OR IGNORE INTO knowledge_record_versions
                   (record_id,version,snapshot_json,created_at,change_type)
                   VALUES(?,?,?,?,?)""",
                (record_id, current["version"], json.dumps(current, ensure_ascii=False, default=str),
                 now, "before_update"),
            )
            cursor = connection.execute(
                """UPDATE knowledge_records SET title=?,content=?,source_uri=?,source_type=?,
                   tags_json=?,version=version+1,updated_at=? WHERE id=? AND archived_at IS NULL AND version=?""",
                (clean_title, clean_content, clean_source, clean_type,
                 json.dumps(clean_tags, ensure_ascii=False), now, record_id, current["version"]),
            )
            if cursor.rowcount != 1:
                raise RuntimeError("Knowledge record changed before update.")
        record_audit_event("knowledge_record_updated", actor="local_user", target=record_id,
                           outcome="success", metadata={"version": current["version"] + 1})
        return self.get(record_id)

    def archive(self, record_id: str) -> dict:
        current = self.get(record_id)
        now = datetime.now(timezone.utc).isoformat()
        with get_connection() as connection:
            connection.execute(
                """INSERT OR IGNORE INTO knowledge_record_versions
                   (record_id,version,snapshot_json,created_at,change_type)
                   VALUES(?,?,?,?,?)""",
                (record_id, current["version"], json.dumps(current, ensure_ascii=False, default=str),
                 now, "before_archive"),
            )
            cursor = connection.execute(
                "UPDATE knowledge_records SET archived_at=?,updated_at=?,version=version+1 WHERE id=? AND archived_at IS NULL",
                (now, now, record_id),
            )
        if cursor.rowcount != 1:
            raise RuntimeError("Knowledge record is already archived.")
        record_audit_event("knowledge_record_archived", actor="local_user", target=record_id, outcome="success")
        return self.get(record_id)

    def delete(self, record_id: str) -> bool:
        current = self.get(record_id)
        now = datetime.now(timezone.utc).isoformat()
        with get_connection() as connection:
            connection.execute(
                """INSERT OR IGNORE INTO knowledge_record_versions
                   (record_id,version,snapshot_json,created_at,change_type)
                   VALUES(?,?,?,?,?)""",
                (record_id, current["version"], json.dumps(current, ensure_ascii=False, default=str),
                 now, "before_delete"),
            )
            cursor = connection.execute("DELETE FROM knowledge_records WHERE id=?", (record_id,))
        if cursor.rowcount != 1:
            raise KeyError("Knowledge record not found.")
        record_audit_event("knowledge_record_deleted", actor="local_user", target=record_id, outcome="success")
        return True

    def list_versions(self, record_id: str, *, limit: int = 50) -> list[dict]:
        if not 1 <= limit <= 100:
            raise ValueError("Knowledge revision limit must be between 1 and 100.")
        # Owner-only API may inspect preserved snapshots even after the live record was deleted.
        with get_connection() as connection:
            rows = connection.execute(
                """SELECT version,snapshot_json,created_at,change_type
                   FROM knowledge_record_versions WHERE record_id=?
                   ORDER BY version DESC LIMIT ?""",
                (record_id, limit),
            ).fetchall()
        result = []
        for row in rows:
            try:
                snapshot = json.loads(row["snapshot_json"])
            except (TypeError, ValueError):
                snapshot = {"error": "Revision snapshot is malformed."}
            result.append({
                "record_id": record_id, "version": row["version"], "snapshot": snapshot,
                "created_at": row["created_at"], "change_type": row["change_type"],
            })
        return result


    @staticmethod
    def _validate_tags(tags: list[str]) -> list[str]:
        if not isinstance(tags, list) or len(tags) > 30:
            raise ValueError("Knowledge supports up to 30 tags.")
        result = []
        for tag in tags:
            if not isinstance(tag, str) or not tag.strip() or len(tag.strip()) > 60:
                raise ValueError("Each knowledge tag must contain 1-60 characters.")
            clean = tag.strip()
            if clean.casefold() not in {item.casefold() for item in result}:
                result.append(clean)
        return result
