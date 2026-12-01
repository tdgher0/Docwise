import tempfile
import unittest
from time import monotonic
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import main
from app.services import workspaces
from app.settings import settings


class MemoryCollection:
    def __init__(self):
        self.rows = {}

    @staticmethod
    def _matches(metadata, where):
        if not where:
            return True
        if "$and" in where:
            return all(MemoryCollection._matches(metadata, clause) for clause in where["$and"])
        return all(metadata.get(key) == value for key, value in where.items())

    def get(self, where=None, include=None, limit=None):
        rows = [(key, value) for key, value in self.rows.items() if self._matches(value["metadata"], where)]
        if limit is not None:
            rows = rows[:limit]
        result = {"ids": [key for key, _ in rows]}
        if not include or "metadatas" in include:
            result["metadatas"] = [value["metadata"] for _, value in rows]
        if include and "documents" in include:
            result["documents"] = [value["document"] for _, value in rows]
        return result

    def upsert(self, ids, documents, metadatas, embeddings=None):
        for item_id, document, metadata in zip(ids, documents, metadatas, strict=True):
            self.rows[item_id] = {"document": document, "metadata": metadata}

    def delete(self, where):
        self.rows = {key: value for key, value in self.rows.items() if not self._matches(value["metadata"], where)}

    def count(self, where=None):
        return sum(self._matches(value["metadata"], where) for value in self.rows.values())

    def query(self, query_texts=None, query_embeddings=None, n_results=5, where=None):
        rows = [(key, value) for key, value in self.rows.items() if self._matches(value["metadata"], where)][:n_results]
        return {
            "ids": [[key for key, _ in rows]],
            "documents": [[value["document"] for _, value in rows]],
            "metadatas": [[value["metadata"] for _, value in rows]],
            "distances": [[0.2 for _ in rows]],
        }


class TemporaryWorkspaceApiTests(unittest.TestCase):
    def test_development_workspace_can_answer_document_overview_from_starter_handbook(self):
        collection = MemoryCollection()
        with tempfile.TemporaryDirectory() as storage, patch.multiple(
            settings,
            environment="development",
            temporary_workspaces_enabled=True,
            demo_read_only=False,
            uploads_path=storage,
        ), patch("app.services.vector_store.get_collection", return_value=collection):
            with TestClient(main.app) as client:
                created = client.post("/workspaces").json()
                headers = {"X-Workspace-Token": created["workspace_token"]}
                documents = client.get("/documents", headers=headers).json()
                self.assertEqual(len(documents), 1)
                results = client.post(
                    "/questions/search",
                    headers=headers,
                    json={"question": "What is the document about?", "limit": 5},
                ).json()["results"]
                combined_text = " ".join(result["text"] for result in results).casefold()
                self.assertIn("parental leave", combined_text)
                self.assertIn("software access", combined_text)
                self.assertIn("working remotely", combined_text)

    def test_upload_is_isolated_and_workspace_quotas_are_enforced(self):
        collection = MemoryCollection()
        with tempfile.TemporaryDirectory() as storage, patch.multiple(
            settings,
            environment="test",
            temporary_workspaces_enabled=True,
            demo_read_only=False,
            uploads_path=storage,
            max_documents_per_workspace=1,
            max_upload_bytes=64,
            max_workspace_storage_bytes=1024 * 1024,
        ), patch("app.services.vector_store.get_collection", return_value=collection):
            with TestClient(main.app) as client:
                self.assertEqual(client.get("/documents").status_code, 401)
                first_workspace = client.post("/workspaces").json()
                second_workspace = client.post("/workspaces").json()
                first_headers = {"X-Workspace-Token": first_workspace["workspace_token"]}
                second_headers = {"X-Workspace-Token": second_workspace["workspace_token"]}

                uploaded = client.post(
                    "/documents/upload",
                    headers=first_headers,
                    files={"file": ("policy.txt", b"Eligible staff may take twelve weeks of parental leave.", "text/plain")},
                )
                self.assertEqual(uploaded.status_code, 201, uploaded.text)
                self.assertEqual(len(client.get("/documents", headers=first_headers).json()), 1)
                self.assertEqual(client.get("/documents", headers=second_headers).json(), [])
                invalid_delete = client.delete("/documents/not-a-document-digest", headers=first_headers)
                self.assertEqual(invalid_delete.status_code, 422)
                self.assertEqual(len(client.get("/documents", headers=first_headers).json()), 1)
                first_results = client.post(
                    "/questions/search", headers=first_headers,
                    json={"question": "parental leave", "limit": 5},
                ).json()["results"]
                second_results = client.post(
                    "/questions/search", headers=second_headers,
                    json={"question": "parental leave", "limit": 5},
                ).json()["results"]
                self.assertEqual(len(first_results), 1)
                self.assertEqual(second_results, [])
                overview = client.post(
                    "/questions/search",
                    headers=first_headers,
                    json={"question": "What is this document about?", "limit": 5},
                ).json()["results"]
                self.assertEqual(len(overview), 1)
                self.assertIn("parental leave", overview[0]["text"])
                with patch(
                    "app.services.answer_generation.generate_grounded_answer",
                    return_value=(
                        "The handbook covers paid parental leave.",
                        [{"label": "S1", "quote": "Eligible staff may take twelve weeks of parental leave."}],
                    ),
                ) as answer_generator:
                    answer = client.post(
                        "/questions/answer",
                        headers=first_headers,
                        json={"question": "What is this document about?", "limit": 5},
                    )
                self.assertEqual(answer.status_code, 200, answer.text)
                self.assertIn("covers paid parental leave", answer.json()["answer"])
                self.assertIn("twelve weeks", answer.json()["sources"][0]["quote"])
                prompt = answer_generator.call_args.args[1][0]
                self.assertIn("Eligible staff may take twelve weeks", prompt)

                over_limit = client.post(
                    "/documents/upload",
                    headers=first_headers,
                    files={"file": ("second.txt", b"A second document with enough text to process.", "text/plain")},
                )
                self.assertEqual(over_limit.status_code, 413)

                oversized_file = client.post(
                    "/documents/upload",
                    headers=second_headers,
                    files={"file": ("large.txt", b"x" * 65, "text/plain")},
                )
                self.assertEqual(oversized_file.status_code, 413)

                unsupported = client.post(
                    "/documents/upload",
                    headers=second_headers,
                    files={"file": ("script.html", b"<script>alert(1)</script>", "text/html")},
                )
                self.assertEqual(unsupported.status_code, 415)

                chunked_oversized = client.post(
                    "/documents/upload",
                    headers={
                        **second_headers,
                        "Content-Type": "multipart/form-data; boundary=test",
                        "Origin": "http://localhost:3000",
                    },
                    content=iter((b"x" * 40_000, b"x" * 40_000)),
                )
                self.assertEqual(chunked_oversized.status_code, 413, chunked_oversized.text)
                self.assertEqual(chunked_oversized.headers.get("access-control-allow-origin"), "http://localhost:3000")

    def test_expired_workspace_token_is_rejected_and_data_is_removed(self):
        collection = MemoryCollection()
        with tempfile.TemporaryDirectory() as storage, patch.multiple(
            settings,
            environment="test",
            temporary_workspaces_enabled=True,
            demo_read_only=False,
            uploads_path=storage,
        ), patch("app.services.vector_store.get_collection", return_value=collection):
            with TestClient(main.app) as client:
                created = client.post("/workspaces").json()
                token = created["workspace_token"]
                from hashlib import sha256

                workspace = workspaces._workspaces_by_token[sha256(token.encode()).hexdigest()]
                client.post(
                    "/documents/upload",
                    headers={"X-Workspace-Token": token},
                    files={"file": ("policy.txt", b"Eligible staff may take twelve weeks of parental leave.", "text/plain")},
                )
                workspace.last_activity = monotonic() - settings.workspace_idle_seconds - 1
                response = client.get("/documents", headers={"X-Workspace-Token": token})
                self.assertEqual(response.status_code, 401)
                self.assertNotIn(workspace.workspace_id, workspaces._workspaces_by_id)
                self.assertEqual(collection.count(), 0)


if __name__ == "__main__":
    unittest.main()
