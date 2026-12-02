from pathlib import Path

from docx import Document
from sqlalchemy.orm import Session as DbSession

from core.config.settings import Settings
from core.db.models import User, Workspace
from services import WorkspaceIndexService as indexing


class FakeProvider:
    def __init__(self) -> None:
        self.inputs: list[str] = []

    async def embed(self, model: str, inputs: list[str]) -> list[list[float]]:
        self.inputs.extend(inputs)
        return [[float(len(text)), 1.0] for text in inputs]


class FakeRegistry:
    def __init__(self, provider: FakeProvider) -> None:
        self.provider = provider

    def resolve(self, model_id: str) -> tuple[FakeProvider, str]:
        return self.provider, "embedding-model"


def _create_workspace(db: DbSession, root: Path) -> tuple[Workspace, User]:
    user = User(
        username="rag-user",
        email="rag@example.test",
        password_hash="hash",
    )
    workspace = Workspace(name="RAG project", path=str(root))
    db.add_all([user, workspace])
    db.commit()
    return workspace, user


def test_workspace_index_is_incremental_and_honors_config_exclusions(
    client, tmp_path: Path, monkeypatch
) -> None:
    root = tmp_path / "workspace"
    root.mkdir()
    (root / "page.html").write_text(
        "<html><body>Searchable HTML content.</body></html>", encoding="utf-8"
    )
    (root / ".env").write_text("API_KEY=secret", encoding="utf-8")
    (root / "document.pdf").write_bytes(b"PDF fixture")
    document = Document()
    document.add_paragraph("Searchable DOCX content.")
    document.save(root / "document.docx")
    (root / "binary.exe").write_bytes(b"excluded binary")
    with client.app.state.testing_session() as db:
        workspace, user = _create_workspace(db, root)
        provider = FakeProvider()
        monkeypatch.setattr(
            indexing,
            "PdfReader",
            lambda path: type(
                "Reader",
                (),
                {
                    "pages": [
                        type(
                            "Page",
                            (),
                            {"extract_text": lambda self: "Searchable PDF content."},
                        )()
                    ]
                },
            )(),
        )
        monkeypatch.setattr(
            indexing,
            "build_provider_registry",
            lambda db, user_id: FakeRegistry(provider),
        )
        settings = Settings(chroma_dir=tmp_path / "chroma")

        first = indexing.index_workspace(
            db, workspace.id, user.id, "ollama:embedding-model", settings
        )
        chroma = indexing._client(settings)
        for scope, source, path in (
            ("global", "global", "global-note.txt"),
            ("memory", "memory", "model-memory.txt"),
        ):
            collection = chroma.get_or_create_collection(
                name=indexing._collection_name(scope, "ollama:embedding-model"),
                metadata={"hnsw:space": "cosine"},
            )
            collection.upsert(
                ids=[path],
                documents=[f"Searchable {source} content."],
                embeddings=[[12.0, 1.0]],
                metadatas=[{"source": source, "path": path}],
            )
        results = indexing.search_workspace(
            db,
            workspace.id,
            user.id,
            "search query",
            "ollama:embedding-model",
            5,
            settings,
        )
        assert first == {
            "files_indexed": 3,
            "files_unchanged": 0,
            "files_skipped": 0,
            "files_removed": 0,
            "chunks_indexed": 3,
        }
        assert set(provider.inputs) == {
            "Searchable HTML content.",
            "Searchable DOCX content.",
            "Searchable PDF content.",
            "search query",
        }
        assert {result["source"] for result in results} == {
            "workspace",
            "global",
            "memory",
        }
        workspace_results = [
            result for result in results if result["source"] == "workspace"
        ]
        assert {result["path"] for result in workspace_results} == {
            "page.html",
            "document.pdf",
            "document.docx",
        }
        embed_calls = len(provider.inputs)

        second = indexing.index_workspace(
            db, workspace.id, user.id, "ollama:embedding-model", settings
        )

    assert second["files_indexed"] == 0
    assert second["files_unchanged"] == 3
    assert len(provider.inputs) == embed_calls

    with client.app.state.testing_session() as db:
        (root / "page.html").write_text(
            "<html><body>Updated content.</body></html>", encoding="utf-8"
        )
        changed = indexing.index_workspace(
            db, workspace.id, user.id, "ollama:embedding-model", settings
        )
        assert changed["files_indexed"] == 1
        assert changed["chunks_indexed"] == 1

        (root / "page.html").unlink()
        removed = indexing.index_workspace(
            db, workspace.id, user.id, "ollama:embedding-model", settings
        )
        assert removed["files_removed"] == 1


def test_document_extractors_support_pdf_docx_and_html(
    tmp_path: Path, monkeypatch
) -> None:
    pdf = tmp_path / "document.pdf"
    pdf.write_bytes(b"placeholder")
    monkeypatch.setattr(
        indexing,
        "PdfReader",
        lambda path: type(
            "Reader",
            (),
            {
                "pages": [
                    type("Page", (), {"extract_text": lambda self: "PDF text"})()
                ]
            },
        )(),
    )
    assert indexing._read_document(pdf) == "PDF text"

    docx_path = tmp_path / "document.docx"
    document = Document()
    document.add_paragraph("DOCX text")
    document.save(docx_path)
    assert indexing._read_document(docx_path) == "DOCX text"

    html = tmp_path / "document.html"
    html.write_text("<title>Title</title><p>HTML text</p>", encoding="utf-8")
    assert "HTML text" in indexing._read_document(html)


def test_chunk_overlap_preserves_context() -> None:
    text = "a" * indexing.CHUNK_SIZE + "b" * indexing.CHUNK_OVERLAP

    chunks = indexing._chunks(text)

    assert len(chunks) == 2
    assert chunks[0][-indexing.CHUNK_OVERLAP :] == chunks[1][: indexing.CHUNK_OVERLAP]
