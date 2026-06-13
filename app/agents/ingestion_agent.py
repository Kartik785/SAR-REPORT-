from __future__ import annotations

import re
import shutil
from dataclasses import dataclass
from pathlib import Path

from langchain_community.document_loaders import DirectoryLoader, PyPDFLoader
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_chroma import Chroma
from langchain_text_splitters import RecursiveCharacterTextSplitter


PROJECT_ROOT = Path(__file__).resolve().parents[2]
PDF_DIRECTORY = PROJECT_ROOT / "data" / "customer_profiles"
CHROMA_DIRECTORY = PROJECT_ROOT / "chroma_db" / "customer_profiles"
COLLECTION_NAME = "customer_profiles"
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"


@dataclass(slots=True)
class IngestionResult:
    pdf_count: int
    document_count: int
    chunk_count: int
    collection_name: str
    persist_directory: str


def ensure_directory(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def clear_directory(path: Path) -> None:
    if path.exists():
        shutil.rmtree(path)
    path.mkdir(parents=True, exist_ok=True)


def discover_customer_pdfs(pdf_directory: Path = PDF_DIRECTORY) -> list[Path]:
    if not pdf_directory.exists():
        return []
    return sorted(pdf_directory.glob("customer_*.pdf"))


def load_customer_documents(pdf_directory: Path = PDF_DIRECTORY) -> list:
    if not pdf_directory.exists():
        return []

    loader = DirectoryLoader(
        str(pdf_directory),
        glob="customer_*.pdf",
        loader_cls=PyPDFLoader,
        show_progress=True,
        use_multithreading=True,
    )
    return loader.load()


def extract_customer_id(source: str | None) -> str | None:
    if not source:
        return None
    match = re.search(r"customer_(\d+)\.pdf$", Path(source).name, re.IGNORECASE)
    if match:
        return match.group(1)
    return None


def enrich_documents(documents: list) -> list:
    enriched_documents = []
    for document in documents:
        metadata = dict(document.metadata or {})
        customer_id = extract_customer_id(str(metadata.get("source")))
        if customer_id is not None:
            metadata["customer_id"] = customer_id
        metadata["document_type"] = "customer_profile"
        document.metadata = metadata
        enriched_documents.append(document)
    return enriched_documents


def chunk_documents(documents: list) -> list:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=150,
        separators=["\n\n", "\n", " ", ""],
    )
    return splitter.split_documents(documents)


def get_embedding_function(model_name: str = EMBEDDING_MODEL) -> HuggingFaceEmbeddings:
    return HuggingFaceEmbeddings(model_name=model_name)


def build_vector_store(
    documents: list,
    persist_directory: Path = CHROMA_DIRECTORY,
    collection_name: str = COLLECTION_NAME,
) -> Chroma:
    ensure_directory(persist_directory)
    embeddings = get_embedding_function()
    return Chroma.from_documents(
        documents=documents,
        embedding=embeddings,
        persist_directory=str(persist_directory),
        collection_name=collection_name,
    )


class IngestionAgent:
    def __init__(
        self,
        pdf_directory: Path = PDF_DIRECTORY,
        chroma_directory: Path = CHROMA_DIRECTORY,
        collection_name: str = COLLECTION_NAME,
    ) -> None:
        self.pdf_directory = pdf_directory
        self.chroma_directory = chroma_directory
        self.collection_name = collection_name

    def ingest(self, reset_index: bool = True) -> IngestionResult:
        pdf_files = discover_customer_pdfs(self.pdf_directory)
        if reset_index:
            clear_directory(self.chroma_directory)
        else:
            ensure_directory(self.chroma_directory)

        documents = enrich_documents(load_customer_documents(self.pdf_directory))
        chunks = chunk_documents(documents)
        build_vector_store(chunks, self.chroma_directory, self.collection_name)

        return IngestionResult(
            pdf_count=len(pdf_files),
            document_count=len(documents),
            chunk_count=len(chunks),
            collection_name=self.collection_name,
            persist_directory=str(self.chroma_directory),
        )


def ingest_customer_profiles(reset_index: bool = True) -> IngestionResult:
    agent = IngestionAgent()
    return agent.ingest(reset_index=reset_index)
