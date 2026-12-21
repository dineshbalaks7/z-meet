"""SQLite manifests, source evidence, BM25 and isolated persistent caches.

Only a fully upserted cloud revision becomes locally visible. Qdrant queries are
restricted to these active manifest keys, so partially written revisions stay hidden.
"""

import json
import sqlite3
import threading
import time
from contextlib import closing, contextmanager
from pathlib import Path

from app.rag.keyword_search import encoded_terms, match_expression
from app.rag.metadata import check_filters, check_scope, digest
from app.schemas.meeting_rag import AccessScope, IndexJob, KnowledgeChunk, MeetingMetadata, RagFilters, SearchHit
from app.schemas.meeting_intelligence import JobStatus
from app.schemas.transcript import TranscriptSegment


class RagRepository:
    def __init__(self, directory: Path):
        self.directory = directory
        self.path = directory / "knowledge.sqlite3"
        self._initialized = False
        self._lock = threading.Lock()

    def initialize(self):
        with self._lock:
            if self._initialized:
                return
            self.directory.mkdir(parents=True, exist_ok=True)
            with closing(sqlite3.connect(self.path)) as db:
                db.execute("PRAGMA journal_mode=WAL")
                db.executescript("""
                    CREATE TABLE IF NOT EXISTS meetings (
                        bot_id TEXT PRIMARY KEY, revision TEXT NOT NULL, metadata TEXT NOT NULL,
                        active INTEGER NOT NULL, chunk_count INTEGER NOT NULL, indexed_at REAL NOT NULL
                    );
                    CREATE TABLE IF NOT EXISTS chunks (
                        chunk_id TEXT PRIMARY KEY, bot_id TEXT NOT NULL, revision TEXT NOT NULL,
                        source_type TEXT NOT NULL, source_item_id TEXT, language TEXT,
                        payload TEXT NOT NULL
                    );
                    CREATE INDEX IF NOT EXISTS chunks_meeting ON chunks(bot_id,revision);
                    CREATE VIRTUAL TABLE IF NOT EXISTS keyword_index USING fts5(chunk_id UNINDEXED,terms);
                    CREATE TABLE IF NOT EXISTS segments (
                        bot_id TEXT NOT NULL, segment_id TEXT NOT NULL, payload TEXT NOT NULL,
                        PRIMARY KEY(bot_id,segment_id)
                    );
                    CREATE TABLE IF NOT EXISTS jobs (bot_id TEXT PRIMARY KEY,payload TEXT NOT NULL);
                    CREATE TABLE IF NOT EXISTS embeddings (
                        cache_key TEXT PRIMARY KEY, vector TEXT NOT NULL, expires REAL NOT NULL
                    );
                    CREATE TABLE IF NOT EXISTS embedding_owners (
                        cache_key TEXT NOT NULL, bot_id TEXT NOT NULL, PRIMARY KEY(cache_key,bot_id)
                    );
                    CREATE TABLE IF NOT EXISTS cache (
                        namespace TEXT NOT NULL, cache_key TEXT NOT NULL, payload TEXT NOT NULL,
                        expires REAL NOT NULL, PRIMARY KEY(namespace,cache_key)
                    );
                """)
                if "source_hash" not in {row[1] for row in db.execute("PRAGMA table_info(meetings)")}:
                    db.execute("ALTER TABLE meetings ADD COLUMN source_hash TEXT NOT NULL DEFAULT ''")
                db.commit()
            self._initialized = True

    @contextmanager
    def connection(self):
        self.initialize()
        with closing(sqlite3.connect(self.path, timeout=30)) as db:
            db.row_factory = sqlite3.Row
            with db:
                yield db

    def _metadata_matches(self, metadata, scope, filters):
        check_scope(metadata, scope)
        return not (
            (filters.organization_id and metadata.organization_id != filters.organization_id)
            or (filters.project_id and metadata.project_id != filters.project_id)
            or (filters.meeting_ids and metadata.meeting_id not in filters.meeting_ids)
            or (filters.bot_ids and metadata.bot_id not in {str(value) for value in filters.bot_ids})
            or (filters.date_from and (metadata.meeting_date is None or metadata.meeting_date < filters.date_from))
            or (filters.date_to and (metadata.meeting_date is None or metadata.meeting_date > filters.date_to))
        )

    def meetings(self, scope: AccessScope, filters: RagFilters, offset=0, limit=100):
        check_filters(filters, scope)
        selected = []
        with self.connection() as db:
            # Stream metadata, not transcript content. Bound public pagination separately.
            for row in db.execute("SELECT * FROM meetings WHERE active=1 ORDER BY bot_id"):
                metadata = MeetingMetadata.model_validate_json(row["metadata"])
                try:
                    matches = self._metadata_matches(metadata, scope, filters)
                except PermissionError:
                    continue
                if matches:
                    selected.append({"metadata": metadata, "revision": row["revision"], "indexed_chunks": row["chunk_count"], "indexed_at": row["indexed_at"]})
        if filters.latest_meeting and selected:
            # Meeting date, not file mtime/indexing order; absent dates cannot prove "latest".
            dated = [entry for entry in selected if entry["metadata"].meeting_date]
            latest = max((entry["metadata"].meeting_date for entry in dated), default=None)
            selected = [entry for entry in dated if entry["metadata"].meeting_date == latest]
        return selected[offset:] if limit is None else selected[offset:offset + limit]

    def manifest_keys(self, scope, filters):
        return [entry["metadata"].bot_id + ":" + entry["revision"] for entry in self.meetings(scope, filters, limit=None)]

    def revise_metadata(self, bot_id, old_revision, revision, metadata, source_hash):
        """Keep existing text, chunk IDs and embeddings when only metadata changes."""
        with self.connection() as db:
            current = db.execute("SELECT revision FROM meetings WHERE bot_id=? AND active=1", (bot_id,)).fetchone()
            if current is None or current["revision"] != old_revision:
                raise ValueError("Meeting index changed during metadata synchronization")
            payload = metadata.model_dump(mode="json")
            for row in db.execute("SELECT chunk_id,payload FROM chunks WHERE bot_id=? AND revision=?", (bot_id, old_revision)).fetchall():
                chunk = json.loads(row["payload"])
                chunk.update(payload, revision=revision)
                db.execute("UPDATE chunks SET revision=?,payload=? WHERE chunk_id=?", (revision, json.dumps(chunk, ensure_ascii=False), row["chunk_id"]))
            db.execute("UPDATE meetings SET revision=?,metadata=?,source_hash=? WHERE bot_id=?", (revision, json.dumps(payload, ensure_ascii=False), source_hash, bot_id))

    def version(self, scope, filters):
        return digest(self.manifest_keys(scope, filters))

    def manifest(self, bot_id, scope, active_only=True):
        with self.connection() as db:
            row = db.execute("SELECT * FROM meetings WHERE bot_id=?" + (" AND active=1" if active_only else ""), (bot_id,)).fetchone()
        if row:
            check_scope(MeetingMetadata.model_validate_json(row["metadata"]), scope)
            return dict(row)
        return None

    @staticmethod
    def chunk_matches(chunk: KnowledgeChunk, filters: RagFilters):
        return not (
            (filters.source_types and chunk.source_type not in filters.source_types)
            or (filters.language and chunk.language != filters.language)
            or (filters.speakers and not set(filters.speakers).intersection(chunk.speakers))
            or (filters.requirement_id and (chunk.source_type != "requirement" or chunk.source_item_id != filters.requirement_id))
            or (filters.action_item_id and (chunk.source_type != "action_item" or chunk.source_item_id != filters.action_item_id))
        )

    def get_chunks(self, chunk_ids, scope, filters):
        if not chunk_ids:
            return {}
        active = set(self.manifest_keys(scope, filters))
        result = {}
        with self.connection() as db:
            for chunk_id in chunk_ids:
                row = db.execute("SELECT payload,bot_id,revision FROM chunks WHERE chunk_id=?", (chunk_id,)).fetchone()
                if not row or row["bot_id"] + ":" + row["revision"] not in active:
                    continue
                chunk = KnowledgeChunk.model_validate_json(row["payload"])
                if self.chunk_matches(chunk, filters):
                    result[chunk_id] = chunk
        return result

    def keyword_search(self, question, scope, filters, limit):
        expression = match_expression(question)
        manifests = self.manifest_keys(scope, filters)
        if not expression or not manifests:
            return []
        # Filter permitted active meetings and all payload predicates BEFORE BM25
        # ranking/limit. No unrelated transcript payload enters Python or context.
        with self.connection() as db:
            db.execute("CREATE TEMP TABLE allowed_manifests (key TEXT PRIMARY KEY)")
            db.executemany("INSERT INTO allowed_manifests VALUES (?)", [(key,) for key in manifests])
            db.execute("CREATE TEMP TABLE eligible_chunks (chunk_id TEXT PRIMARY KEY)")
            conditions, values = [], []
            if filters.source_types:
                conditions.append("c.source_type IN (" + ",".join("?" for _ in filters.source_types) + ")")
                values.extend(str(value) for value in filters.source_types)
            if filters.language:
                conditions.append("c.language=?")
                values.append(filters.language)
            if filters.speakers:
                conditions.append("EXISTS (SELECT 1 FROM json_each(c.payload,'$.speakers') s WHERE s.value IN (" + ",".join("?" for _ in filters.speakers) + "))")
                values.extend(filters.speakers)
            for source_type, item_id in (("requirement", filters.requirement_id), ("action_item", filters.action_item_id)):
                if item_id:
                    conditions.append("(c.source_type=? AND c.source_item_id=?)")
                    values.extend((source_type, item_id))
            where = " WHERE " + " AND ".join(conditions) if conditions else ""
            db.execute("""INSERT INTO eligible_chunks SELECT c.chunk_id FROM chunks c
                JOIN allowed_manifests a ON a.key=c.bot_id||':'||c.revision""" + where, values)
            hits = db.execute("""SELECT c.payload,bm25(keyword_index) score FROM keyword_index
                JOIN eligible_chunks e ON e.chunk_id=keyword_index.chunk_id
                JOIN chunks c ON c.chunk_id=keyword_index.chunk_id
                WHERE keyword_index MATCH ? ORDER BY score, c.chunk_id LIMIT ?""", (expression, limit)).fetchall()
        return [SearchHit(chunk=KnowledgeChunk.model_validate_json(row["payload"]), keyword_score=-row["score"]) for row in hits]

    def activate(self, metadata, revision, chunks, segments, source_hash=""):
        with self.connection() as db:
            previous = db.execute("SELECT chunk_id FROM chunks WHERE bot_id=?", (metadata.bot_id,)).fetchall()
            db.executemany("DELETE FROM keyword_index WHERE chunk_id=?", [(row[0],) for row in previous])
            db.execute("DELETE FROM chunks WHERE bot_id=?", (metadata.bot_id,))
            db.execute("DELETE FROM segments WHERE bot_id=?", (metadata.bot_id,))
            db.executemany("INSERT INTO segments VALUES (?,?,?)", [(metadata.bot_id, segment.segment_id, segment.model_dump_json()) for segment in segments])
            for chunk in chunks:
                db.execute("INSERT INTO chunks VALUES (?,?,?,?,?,?,?)", (chunk.chunk_id, chunk.bot_id, revision, chunk.source_type, chunk.source_item_id, chunk.language, chunk.model_dump_json()))
                lexical = " ".join([chunk.content, chunk.source_item_id or "", *chunk.speakers, chunk.project_id or "", chunk.meeting_id])
                db.execute("INSERT INTO keyword_index VALUES (?,?)", (chunk.chunk_id, encoded_terms(lexical)))
            db.execute("INSERT OR REPLACE INTO meetings (bot_id,revision,metadata,active,chunk_count,indexed_at,source_hash) VALUES (?,?,?,?,?,?,?)", (metadata.bot_id, revision, metadata.model_dump_json(), 1, len(chunks), time.time(), source_hash))
            # Scoped manifest hashes make old answer/retrieval keys unreachable.
            # Preserve other projects' still-valid caches to avoid repeat API calls.

    def hide(self, bot_id, scope):
        self.manifest(bot_id, scope, active_only=False)
        with self.connection() as db:
            db.execute("UPDATE meetings SET active=0 WHERE bot_id=?", (bot_id,))
            self._purge_meeting_caches(db, bot_id)

    def delete(self, bot_id):
        with self.connection() as db:
            ids = db.execute("SELECT chunk_id FROM chunks WHERE bot_id=?", (bot_id,)).fetchall()
            db.executemany("DELETE FROM keyword_index WHERE chunk_id=?", [(row[0],) for row in ids])
            for table in ("chunks", "segments", "meetings", "jobs", "embedding_owners"):
                db.execute(f"DELETE FROM {table} WHERE bot_id=?", (bot_id,))
            db.execute("DELETE FROM embeddings WHERE cache_key NOT IN (SELECT cache_key FROM embedding_owners)")
            self._purge_meeting_caches(db, bot_id)

    @staticmethod
    def _purge_meeting_caches(db, bot_id):
        db.execute("""DELETE FROM cache WHERE namespace IN ('answer','retrieval')
            AND EXISTS (SELECT 1 FROM json_tree(cache.payload) j WHERE j.key='bot_id' AND j.value=?)""", (bot_id,))
        db.execute("DELETE FROM cache WHERE namespace='query_embedding'")

    def segment(self, bot_id, segment_id):
        with self.connection() as db:
            row = db.execute("SELECT payload FROM segments WHERE bot_id=? AND segment_id=?", (bot_id, segment_id)).fetchone()
        return TranscriptSegment.model_validate_json(row[0]) if row else None

    def embedding(self, key, bot_id, ttl):
        with self.connection() as db:
            row = db.execute("SELECT vector FROM embeddings WHERE cache_key=? AND expires>?", (key, time.time())).fetchone()
            if row and bot_id:
                db.execute("INSERT OR IGNORE INTO embedding_owners VALUES (?,?)", (key, bot_id))
        return json.loads(row[0]) if row else None

    def save_embedding(self, key, vector, bot_id, ttl):
        with self.connection() as db:
            db.execute("INSERT OR REPLACE INTO embeddings VALUES (?,?,?)", (key, json.dumps(vector), time.time() + ttl))
            if bot_id:
                db.execute("INSERT OR IGNORE INTO embedding_owners VALUES (?,?)", (key, bot_id))

    def cache_get(self, namespace, key):
        with self.connection() as db:
            row = db.execute("SELECT payload FROM cache WHERE namespace=? AND cache_key=? AND expires>?", (namespace, key, time.time())).fetchone()
        return json.loads(row[0]) if row else None

    def cache_put(self, namespace, key, payload, ttl):
        with self.connection() as db:
            db.execute("DELETE FROM cache WHERE expires<?", (time.time(),))
            db.execute("INSERT OR REPLACE INTO cache VALUES (?,?,?,?)", (namespace, key, json.dumps(payload, ensure_ascii=False), time.time() + ttl))

    def save_job(self, job: IndexJob):
        with self.connection() as db:
            db.execute("INSERT OR REPLACE INTO jobs VALUES (?,?)", (job.bot_id, job.model_dump_json()))

    def job(self, bot_id):
        with self.connection() as db:
            row = db.execute("SELECT payload FROM jobs WHERE bot_id=?", (bot_id,)).fetchone()
        return IndexJob.model_validate_json(row[0]) if row else None

    def recover(self):
        with self.connection() as db:
            rows = db.execute("SELECT payload FROM jobs").fetchall()
        for row in rows:
            job = IndexJob.model_validate_json(row[0])
            if job.status in (JobStatus.pending, JobStatus.processing):
                job.status = JobStatus.failed
                job.error = "Indexing interrupted by server restart; resubmit to resume cached work."
                self.save_job(job)
