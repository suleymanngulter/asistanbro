"""Cache service — scoped semantic cache (ADR-001 / checklist #6)."""

from __future__ import annotations

import hashlib
from typing import Any, Dict, Optional, Tuple

import chromadb


def normalize_prompt(prompt: str) -> str:
    """Trim + collapse whitespace + lower-case for stable hashing/matching."""
    return " ".join((prompt or "").split()).strip().lower()


def normalize_temperature(temperature: float) -> float:
    """Fixed precision so 0.7 and 0.70 share the same scope."""
    return round(float(temperature), 2)


def normalize_scope_str(value: str) -> str:
    return (value or "default").strip().lower()


class CacheService:
    """ChromaDB read-through semantic cache with metadata-scoped retrieval."""

    def __init__(
        self,
        collection_name: str = "asistan_bro_cache",
        path: str = "./semantic_cache",
    ):
        self.collection_name = collection_name
        self.path = path
        self.client = chromadb.PersistentClient(path=path)
        self.collection = self.client.get_or_create_collection(name=collection_name)

    def _scope_fields(
        self,
        *,
        api_key_id: str,
        provider: str,
        model: str,
        temperature: float,
        agent_name: str,
    ) -> Dict[str, Any]:
        return {
            "api_key_id": normalize_scope_str(api_key_id),
            "provider": normalize_scope_str(provider),
            "model": normalize_scope_str(model),
            "temperature": normalize_temperature(temperature),
            "agent_name": normalize_scope_str(agent_name),
        }

    def _generate_scoped_id(
        self,
        *,
        api_key_id: str,
        provider: str,
        model: str,
        temperature: float,
        agent_name: str,
        prompt: str,
    ) -> str:
        scope = self._scope_fields(
            api_key_id=api_key_id,
            provider=provider,
            model=model,
            temperature=temperature,
            agent_name=agent_name,
        )
        normalized_prompt = normalize_prompt(prompt)
        content = (
            f"{scope['api_key_id']}|{scope['provider']}|{scope['model']}|"
            f"{scope['temperature']:.2f}|{scope['agent_name']}|{normalized_prompt}"
        )
        return hashlib.sha256(content.encode("utf-8")).hexdigest()

    def _where_filter(self, scope: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "$and": [
                {"api_key_id": {"$eq": scope["api_key_id"]}},
                {"provider": {"$eq": scope["provider"]}},
                {"model": {"$eq": scope["model"]}},
                {"temperature": {"$eq": scope["temperature"]}},
                {"agent_name": {"$eq": scope["agent_name"]}},
            ]
        }

    def _clean_metadata(self, metadata: Dict[str, Any]) -> Dict[str, Any]:
        clean: Dict[str, Any] = {}
        for k, v in metadata.items():
            if v is None:
                continue
            if isinstance(v, bool):
                clean[k] = v
            elif isinstance(v, (int, float, str)):
                clean[k] = v
            else:
                clean[k] = str(v)
        return clean

    def query(
        self,
        query_text: str,
        n_results: int = 1,
        threshold: float = 0.3,
        *,
        api_key_id: str = "default",
        provider: str,
        model: str,
        temperature: float,
        agent_name: str = "default",
    ) -> Optional[Tuple[str, float, Dict[str, Any]]]:
        """
        Metadata-scoped semantic query.

        Returns (response, distance, metadata) or None.
        Hit only when distance < threshold within the same scope.
        """
        scope = self._scope_fields(
            api_key_id=api_key_id,
            provider=provider,
            model=model,
            temperature=temperature,
            agent_name=agent_name,
        )
        try:
            results = self.collection.query(
                query_texts=[normalize_prompt(query_text) or query_text],
                n_results=n_results,
                where=self._where_filter(scope),
            )

            distances = results.get("distances") or []
            documents = results.get("documents") or []
            metadatas = results.get("metadatas") or []

            if not distances or not documents:
                return None

            d0 = distances[0]
            doc0 = documents[0]
            meta0 = metadatas[0] if metadatas else {}

            if isinstance(d0, list) and len(d0) == 0:
                return None

            distance = d0[0] if isinstance(d0, list) else d0
            document = doc0[0] if isinstance(doc0, list) and len(doc0) > 0 else doc0
            metadata = (
                meta0[0]
                if isinstance(meta0, list) and len(meta0) > 0
                else (meta0 or {})
            )

            if distance is not None and distance < threshold:
                meta_dict = dict(metadata) if metadata else {}
                # Document is the (normalized) question for embedding;
                # answer lives in metadata["response"].
                answer = meta_dict.get("response")
                if answer is None:
                    answer = document  # legacy entries stored answer as document
                return (answer, distance, meta_dict)
        except Exception as e:
            print(f"Cache query error: {e}")

        return None

    def add(
        self,
        query_text: str,
        response: str,
        metadata: Optional[Dict[str, Any]] = None,
        *,
        api_key_id: str = "default",
        provider: str,
        model: str,
        temperature: float,
        agent_name: str = "default",
    ) -> str:
        """Upsert under a deterministic scoped id; embed the question text."""
        scope = self._scope_fields(
            api_key_id=api_key_id,
            provider=provider,
            model=model,
            temperature=temperature,
            agent_name=agent_name,
        )
        entry_id = self._generate_scoped_id(
            api_key_id=api_key_id,
            provider=provider,
            model=model,
            temperature=temperature,
            agent_name=agent_name,
            prompt=query_text,
        )

        meta = self._clean_metadata(metadata or {})
        meta.update(scope)
        meta["question"] = query_text
        meta["response"] = response

        # Embed the question so similar prompts match; answer is in metadata.
        embed_text = normalize_prompt(query_text) or query_text

        try:
            self.collection.upsert(
                ids=[entry_id],
                documents=[embed_text],
                metadatas=[meta],
            )
        except Exception as e:
            print(f"Cache add error: {e}")

        return entry_id

    def delete(self, entry_id: str) -> bool:
        try:
            self.collection.delete(ids=[entry_id])
            return True
        except Exception as e:
            print(f"Cache delete error: {e}")
            return False

    def clear(self) -> int:
        try:
            all_ids = self.collection.get()["ids"]
            if all_ids:
                self.collection.delete(ids=all_ids)
                return len(all_ids)
            return 0
        except Exception as e:
            print(f"Cache clear error: {e}")
            return 0

    def count(self) -> int:
        try:
            return len(self.collection.get()["ids"] or [])
        except Exception:
            return 0

    def get_stats(self) -> Dict[str, Any]:
        try:
            all_data = self.collection.get()
            count = len(all_data["ids"]) if all_data["ids"] else 0
            return {
                "total_entries": count,
                "collection_name": self.collection_name,
                "path": self.path,
            }
        except Exception as e:
            print(f"Cache stats error: {e}")
            return {
                "total_entries": 0,
                "collection_name": self.collection_name,
                "path": self.path,
                "error": str(e),
            }

    def get_entries(self, limit: int = 100, offset: int = 0) -> Dict[str, Any]:
        try:
            all_data = self.collection.get(limit=limit + offset)
            ids = all_data.get("ids", [])[offset : offset + limit]
            documents = all_data.get("documents", [])[offset : offset + limit]
            metadatas = all_data.get("metadatas", [])[offset : offset + limit]
            entries = []
            for i, doc_id in enumerate(ids):
                meta = metadatas[i] if i < len(metadatas) else {}
                response = ""
                if isinstance(meta, dict) and meta.get("response") is not None:
                    response = meta.get("response", "")
                elif i < len(documents):
                    response = documents[i] or ""
                entries.append(
                    {
                        "id": doc_id,
                        "response": response,
                        "metadata": meta or {},
                    }
                )
            return {
                "entries": entries,
                "total": len(all_data.get("ids", [])),
                "limit": limit,
                "offset": offset,
            }
        except Exception as e:
            print(f"Cache get entries error: {e}")
            return {
                "entries": [],
                "total": 0,
                "limit": limit,
                "offset": offset,
                "error": str(e),
            }
