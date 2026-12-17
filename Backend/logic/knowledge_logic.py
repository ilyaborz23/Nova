import logging
import numpy as np
from services.ai_usage import track_usage
from services.llm_service import LLMService
from utils.app_config import AppConfig
from utils.text_tools import extract_text, split_into_chunks

logger = logging.getLogger("nova.knowledge")

MAX_CHUNKS_PER_DOCUMENT = 500


class KnowledgeLogic:
    """The business's knowledge base (RAG): uploaded documents, cut into embedded chunks."""

    def __init__(self, dal, llm=None):
        self.dal = dal
        self.llm = llm or LLMService()

    def add_document(self, business_id, filename, data):
        """Reads the file, cuts it into chunks, embeds them and saves them. Raises ValueError."""
        with track_usage(self.dal, business_id, "document"):
            chunks = split_into_chunks(extract_text(filename, data))
            if not chunks:
                raise ValueError("No text found in the file (a scanned PDF has no text layer)")
            if len(chunks) > MAX_CHUNKS_PER_DOCUMENT:
                raise ValueError("The document is too long. Split it into smaller files.")

            # Embed first: if Gemini fails, nothing is saved
            vectors = self.llm.embed(chunks, "RETRIEVAL_DOCUMENT")

            document_id = self.dal.execute(
                "INSERT INTO documents (business_id, filename, chunk_count) VALUES (%s, %s, %s)",
                (business_id, filename[:255], len(chunks)),
            )
            self.dal.execute_many(
                "INSERT INTO document_chunks (document_id, business_id, chunk_index, content, embedding) "
                "VALUES (%s, %s, %s, %s, %s)",
                [(document_id, business_id, i, chunk, vectors[i].tobytes()) for i, chunk in enumerate(chunks)],
            )
            return self.get_document(business_id, document_id)

    def get_documents(self, business_id):
        return self.dal.get_table(
            "SELECT id, filename, chunk_count, created_at FROM documents "
            "WHERE business_id = %s ORDER BY created_at DESC",
            (business_id,),
        )

    def get_document(self, business_id, document_id):
        return self.dal.get_scalar(
            "SELECT id, filename, chunk_count, created_at FROM documents WHERE id = %s AND business_id = %s",
            (document_id, business_id),
        )

    def delete_document(self, business_id, document_id):
        """True if deleted. Its chunks go with it (ON DELETE CASCADE)."""
        return self.dal.execute(
            "DELETE FROM documents WHERE id = %s AND business_id = %s", (document_id, business_id)
        ) > 0

    def search(self, business_id, query, top_k=AppConfig.rag_top_k, min_score=AppConfig.rag_min_score):
        """The chunks of the business's documents closest in meaning to `query`."""
        with track_usage(self.dal, business_id, "knowledge_search"):
            rows = self.dal.get_table(
                "SELECT id, embedding FROM document_chunks WHERE business_id = %s", (business_id,)
            )
            if not rows:
                return []  # no knowledge base: skip the embedding call

            matrix = np.vstack([np.frombuffer(r["embedding"], dtype=np.float32) for r in rows])
            try:
                query_vector = self.llm.embed([query], "RETRIEVAL_QUERY")[0]
            except Exception:
                # Gemini busy (e.g. over the per-minute limit): the bot answers without the knowledge base
                logger.warning("Knowledge search skipped: the embedding call failed", exc_info=True)
                return []
            scores = matrix @ query_vector  # cosine similarity (all vectors are normalized)

            best = [i for i in np.argsort(scores)[::-1][:top_k] if scores[i] >= min_score]
            if not best:
                return []
            ids = [rows[i]["id"] for i in best]
            placeholders = ", ".join(["%s"] * len(ids))
            found = self.dal.get_table(
                f"SELECT id, content FROM document_chunks WHERE id IN ({placeholders})", ids
            )
            content_by_id = {r["id"]: r["content"] for r in found}
            return [content_by_id[i] for i in ids]  # most similar first
