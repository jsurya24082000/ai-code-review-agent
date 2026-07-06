"""Vector store service for code embeddings (repo memory)."""

import uuid

import structlog
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.embedding import CodeEmbedding
from app.services.gemini_service import GeminiService

logger = structlog.get_logger()
settings = get_settings()


class VectorStoreService:
    """Service for storing and retrieving code embeddings using pgvector."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.gemini = GeminiService()
        self.chunk_size = settings.chunk_size
        self.chunk_overlap = settings.chunk_overlap

    def chunk_code(self, content: str, file_path: str) -> list[dict]:
        """Split code into overlapping chunks with line tracking."""
        lines = content.split("\n")
        chunks = []
        i = 0

        while i < len(lines):
            end = min(i + self.chunk_size, len(lines))
            chunk_lines = lines[i:end]
            chunk_text = "\n".join(chunk_lines)

            if chunk_text.strip():  # Skip empty chunks
                chunks.append({
                    "content": chunk_text,
                    "start_line": i + 1,
                    "end_line": end,
                    "file_path": file_path,
                })

            i += self.chunk_size - self.chunk_overlap

        return chunks

    async def index_file(self, repository_id: uuid.UUID, file_path: str, content: str, language: str | None = None):
        """Index a file by chunking and storing embeddings."""
        chunks = self.chunk_code(content, file_path)

        for i, chunk in enumerate(chunks):
            # Generate embedding
            embedding = await self.gemini.generate_embeddings(
                f"File: {file_path}\n\n{chunk['content']}"
            )

            if not embedding:
                continue

            code_embedding = CodeEmbedding(
                repository_id=repository_id,
                file_path=file_path,
                chunk_index=i,
                content=chunk["content"],
                language=language,
                start_line=chunk["start_line"],
                end_line=chunk["end_line"],
                embedding=embedding,
            )
            self.db.add(code_embedding)

        await self.db.flush()
        logger.info("Indexed file", file=file_path, chunks=len(chunks))

    async def search(
        self, repository_id: uuid.UUID, query: str, top_k: int = 5
    ) -> list[dict]:
        """Search for relevant code chunks using vector similarity."""
        # Generate query embedding
        query_embedding = await self.gemini.generate_embeddings(query)
        if not query_embedding:
            return []

        # Perform cosine similarity search using pgvector
        embedding_str = f"[{','.join(str(x) for x in query_embedding)}]"

        result = await self.db.execute(
            text("""
                SELECT id, file_path, content, start_line, end_line, language,
                       1 - (embedding <=> :embedding::vector) as similarity
                FROM code_embeddings
                WHERE repository_id = :repo_id
                ORDER BY embedding <=> :embedding::vector
                LIMIT :top_k
            """),
            {
                "embedding": embedding_str,
                "repo_id": str(repository_id),
                "top_k": top_k,
            },
        )

        rows = result.fetchall()
        return [
            {
                "id": str(row.id),
                "file_path": row.file_path,
                "content": row.content,
                "start_line": row.start_line,
                "end_line": row.end_line,
                "language": row.language,
                "similarity": float(row.similarity),
            }
            for row in rows
        ]

    async def delete_repo_embeddings(self, repository_id: uuid.UUID):
        """Delete all embeddings for a repository (before re-indexing)."""
        await self.db.execute(
            text("DELETE FROM code_embeddings WHERE repository_id = :repo_id"),
            {"repo_id": str(repository_id)},
        )
        await self.db.flush()
