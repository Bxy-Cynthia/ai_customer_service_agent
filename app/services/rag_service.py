from functools import lru_cache
from pathlib import Path
from typing import Any

from langchain_community.document_loaders import DirectoryLoader, TextLoader
from langchain_community.vectorstores import Chroma
from langchain_core.documents import Document
from langchain_core.prompts import ChatPromptTemplate
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.core.config import DOCS_DIR, settings
from app.core.models import get_ali_embeddings, get_ali_model_client


POLICY_COLLECTION_NAME = "after_sales_policy"
POLICY_VECTOR_DIR = Path(settings.vector_store_path) / "policies"


def _load_policy_documents() -> list[Document]:
    if not DOCS_DIR.exists():
        raise FileNotFoundError(f"knowledge docs directory not found: {DOCS_DIR}")

    loader = DirectoryLoader(
        str(DOCS_DIR),
        glob="**/*.md",
        loader_cls=TextLoader,
        loader_kwargs={"encoding": "utf-8"},
        show_progress=False,
    )
    documents = loader.load()
    if not documents:
        raise RuntimeError(f"no markdown documents found in {DOCS_DIR}")
    return documents


def _split_documents(documents: list[Document]) -> list[Document]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=500,
        chunk_overlap=100,
        separators=["\n## ", "\n### ", "\n\n", "\n", "。", "，", " "],
    )
    chunks = splitter.split_documents(documents)
    if not chunks:
        raise RuntimeError("no document chunks were created")
    return chunks


def rebuild_policy_vector_store() -> dict[str, Any]:
    documents = _load_policy_documents()
    chunks = _split_documents(documents)
    POLICY_VECTOR_DIR.mkdir(parents=True, exist_ok=True)

    vector_store = Chroma.from_documents(
        documents=chunks,
        embedding=get_ali_embeddings(),
        collection_name=POLICY_COLLECTION_NAME,
        persist_directory=str(POLICY_VECTOR_DIR),
    )
    vector_store.persist()
    get_policy_vector_store.cache_clear()

    return {
        "success": True,
        "document_count": len(documents),
        "chunk_count": len(chunks),
        "vector_store_path": str(POLICY_VECTOR_DIR),
    }


@lru_cache(maxsize=1)
def get_policy_vector_store() -> Chroma:
    if not POLICY_VECTOR_DIR.exists() or not any(POLICY_VECTOR_DIR.iterdir()):
        rebuild_policy_vector_store()

    return Chroma(
        collection_name=POLICY_COLLECTION_NAME,
        embedding_function=get_ali_embeddings(),
        persist_directory=str(POLICY_VECTOR_DIR),
    )


def _format_sources(documents: list[Document]) -> list[dict[str, Any]]:
    sources = []
    for index, document in enumerate(documents, start=1):
        source = document.metadata.get("source", "")
        sources.append(
            {
                "index": index,
                "source": source,
                "preview": document.page_content[:160],
            }
        )
    return sources


def list_knowledge_sources() -> list[dict[str, Any]]:
    if not DOCS_DIR.exists():
        return []

    sources = []
    for path in sorted(DOCS_DIR.glob("**/*.md")):
        stat = path.stat()
        sources.append(
            {
                "name": path.name,
                "path": str(path),
                "size": stat.st_size,
                "updated_at": stat.st_mtime,
            }
        )
    return sources


def get_knowledge_status() -> dict[str, Any]:
    documents = _load_policy_documents() if DOCS_DIR.exists() else []
    chunks = _split_documents(documents) if documents else []
    vector_exists = POLICY_VECTOR_DIR.exists() and any(POLICY_VECTOR_DIR.iterdir())
    return {
        "success": True,
        "docs_dir": str(DOCS_DIR),
        "vector_store_path": str(POLICY_VECTOR_DIR),
        "vector_store_ready": vector_exists,
        "document_count": len(documents),
        "chunk_count": len(chunks),
        "sources": list_knowledge_sources(),
    }


def answer_policy_question(question: str, top_k: int = 4) -> dict[str, Any]:
    if not question or not question.strip():
        raise ValueError("question cannot be empty")

    vector_store = get_policy_vector_store()
    retriever = vector_store.as_retriever(search_kwargs={"k": top_k})
    documents = retriever.invoke(question.strip())
    context = "\n\n".join(doc.page_content for doc in documents)

    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                """你是电商售后政策客服助手。
只能根据给定知识库内容回答客户问题。
如果知识库没有明确答案，请说“根据当前知识库无法确定”，并建议转人工客服。

知识库内容：
{context}
""",
            ),
            ("human", "{question}"),
        ]
    )
    chain = prompt | get_ali_model_client(temperature=0.2)
    response = chain.invoke({"context": context, "question": question.strip()})
    answer = getattr(response, "content", str(response)).strip()

    return {
        "success": True,
        "answer": answer,
        "sources": _format_sources(documents),
    }
