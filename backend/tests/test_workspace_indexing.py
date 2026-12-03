import asyncio
from pathlib import Path

from docx import Document
from sqlalchemy.orm import Session as DbSession

from core.config.settings import Settings
from core.db.models import Chat, User, Workspace
from providers.base import ProviderError
from services import ChatService
from services.AgentRunService import provider_tool_definitions
from services.ToolCatalog import TOOLS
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

        first = asyncio.run(
            indexing.index_workspace(
                db, workspace.id, user.id, "ollama:embedding-model", settings
            )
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
        results = asyncio.run(
            indexing.search_workspace(
                db,
                workspace.id,
                user.id,
                "search query",
                "ollama:embedding-model",
                5,
                settings,
            )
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

        second = asyncio.run(
            indexing.index_workspace(
                db, workspace.id, user.id, "ollama:embedding-model", settings
            )
        )

    assert second["files_indexed"] == 0
    assert second["files_unchanged"] == 3
    assert len(provider.inputs) == embed_calls

    with client.app.state.testing_session() as db:
        (root / "page.html").write_text(
            "<html><body>Updated content.</body></html>", encoding="utf-8"
        )
        changed = asyncio.run(
            indexing.index_workspace(
                db, workspace.id, user.id, "ollama:embedding-model", settings
            )
        )
        assert changed["files_indexed"] == 1
        assert changed["chunks_indexed"] == 1

        (root / "page.html").unlink()
        removed = asyncio.run(
            indexing.index_workspace(
                db, workspace.id, user.id, "ollama:embedding-model", settings
            )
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


def test_embedding_works_inside_an_active_event_loop() -> None:
    async def scenario() -> list[list[float]]:
        return await indexing._embed(FakeProvider(), "embedding-model", ["text"])

    assert asyncio.run(scenario()) == [[4.0, 1.0]]


def test_search_documents_tool_is_published_in_the_catalog() -> None:
    spec = TOOLS["search_documents"]

    assert spec.requires_approval is False
    assert "índice" in spec.description
    definition = provider_tool_definitions(["search_documents"])[0]["function"]
    assert definition["name"] == "search_documents"
    assert definition["parameters"]["required"] == ["query"]


def test_search_documents_tool_returns_results_from_an_indexed_workspace(
    client, tmp_path: Path, monkeypatch
) -> None:
    root = tmp_path / "workspace"
    root.mkdir()
    (root / "guia.md").write_text(
        "Contenido indexable de la guía.", encoding="utf-8"
    )
    with client.app.state.testing_session() as db:
        workspace, user = _create_workspace(db, root)
        provider = FakeProvider()
        monkeypatch.setattr(
            indexing,
            "build_provider_registry",
            lambda db, user_id: FakeRegistry(provider),
        )
        settings = Settings(chroma_dir=tmp_path / "chroma")
        monkeypatch.setattr(indexing, "get_settings", lambda: settings)
        asyncio.run(
            indexing.index_workspace(
                db, workspace.id, user.id, "ollama:embedding-model", settings
            )
        )
        chat = Chat(
            user_id=user.id, title="RAG", workspace_id=workspace.id
        )
        db.add(chat)
        db.commit()

        result = asyncio.run(
            ChatService._search_documents(
                db,
                user,
                chat,
                "ollama:embedding-model",
                {"query": "contenido", "limit": 3},
            )
        )

    assert "status" not in result
    documents = result["results"]
    assert [document["path"] for document in documents] == ["guia.md"]
    assert documents[0]["snippet"].startswith("Contenido indexable")
    assert documents[0]["score"] <= 1


def test_search_documents_tool_degrades_without_workspace_index_or_embeddings(
    client, tmp_path: Path, monkeypatch
) -> None:
    with client.app.state.testing_session() as db:
        workspace, user = _create_workspace(db, tmp_path / "workspace")
        without_workspace = Chat(user_id=user.id, title="Sin workspace")
        with_workspace = Chat(
            user_id=user.id, title="Sin índice", workspace_id=workspace.id
        )
        db.add_all([without_workspace, with_workspace])
        db.commit()
        settings = Settings(chroma_dir=tmp_path / "chroma-sin-indice")
        monkeypatch.setattr(indexing, "get_settings", lambda: settings)

        missing = asyncio.run(
            ChatService._search_documents(
                db,
                user,
                without_workspace,
                "ollama:embedding-model",
                {"query": "contenido"},
            )
        )
        no_index = asyncio.run(
            ChatService._search_documents(
                db,
                user,
                with_workspace,
                "ollama:embedding-model",
                {"query": "contenido"},
            )
        )

        monkeypatch.setattr(
            indexing, "workspace_has_index", lambda *args, **kwargs: True
        )

        def broken_registry(db, user_id):
            raise ProviderError("El proveedor no puede generar embeddings.")

        monkeypatch.setattr(indexing, "build_provider_registry", broken_registry)
        no_embeddings = asyncio.run(
            ChatService._search_documents(
                db,
                user,
                with_workspace,
                "ollama:embedding-model",
                {"query": "contenido"},
            )
        )

    assert missing["status"] == "error"
    assert "workspace" in missing["message"]
    assert no_index["status"] == "error"
    assert "indexados" in no_index["message"]
    assert no_embeddings["status"] == "error"
    assert "embeddings" in no_embeddings["message"]
