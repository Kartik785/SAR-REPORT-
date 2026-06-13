from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from sqlalchemy import select

from app.database.connection import get_session
from app.database.models import Customer, Transaction
from langchain_chroma import Chroma
from langchain_huggingface import HuggingFaceEmbeddings


PROJECT_ROOT = Path(__file__).resolve().parents[2]
CHROMA_DIRECTORY = PROJECT_ROOT / "chroma_db" / "customer_profiles"
COLLECTION_NAME = "customer_profiles"
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"


@dataclass(slots=True)
class RetrievalResult:
    customer_id: int
    customer: dict[str, Any] | None
    transactions: list[dict[str, Any]]
    pdf_context: list[dict[str, Any]]


def normalize_customer_id(customer_id: int | str) -> int:
    try:
        return int(customer_id)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Invalid customer_id: {customer_id!r}") from exc


def serialize_datetime(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.isoformat()
    return value.isoformat()


def customer_to_dict(customer: Customer) -> dict[str, Any]:
    return {
        "customer_id": customer.customer_id,
        "name": customer.name,
        "occupation": customer.occupation,
        "annual_income": customer.annual_income,
        "risk_level": customer.risk_level,
    }


def transaction_to_dict(transaction: Transaction) -> dict[str, Any]:
    return {
        "transaction_id": transaction.transaction_id,
        "customer_id": transaction.customer_id,
        "amount": transaction.amount,
        "transaction_type": transaction.transaction_type,
        "location": transaction.location,
        "timestamp": serialize_datetime(transaction.timestamp),
    }


def get_embeddings(model_name: str = EMBEDDING_MODEL) -> HuggingFaceEmbeddings:
    return HuggingFaceEmbeddings(model_name=model_name)


def get_vector_store() -> Chroma:
    return Chroma(
        collection_name=COLLECTION_NAME,
        persist_directory=str(CHROMA_DIRECTORY),
        embedding_function=get_embeddings(),
    )


def load_customer_record(customer_id: int) -> Customer | None:
    with get_session() as session:
        return session.get(Customer, customer_id)


def load_customer_transactions(customer_id: int) -> list[Transaction]:
    with get_session() as session:
        statement = (
            select(Transaction)
            .where(Transaction.customer_id == customer_id)
            .order_by(Transaction.timestamp.asc(), Transaction.transaction_id.asc())
        )
        return list(session.scalars(statement).all())


def retrieve_pdf_context(customer_id: int, query: str | None = None, k: int = 5) -> list[dict[str, Any]]:
    if not CHROMA_DIRECTORY.exists():
        return []

    vector_store = get_vector_store()
    candidates = [
        {"customer_id": f"{customer_id:04d}"},
        {"customer_id": str(customer_id)},
        {"customer_id": customer_id},
    ]

    for metadata_filter in candidates:
        retrieved = vector_store.get(where=metadata_filter, include=["documents", "metadatas"])
        documents = retrieved.get("documents") or []
        metadatas = retrieved.get("metadatas") or []
        if documents:
            return [
                {
                    "content": document,
                    "metadata": metadata or {},
                }
                for document, metadata in zip(documents, metadatas, strict=False)
            ]

    search_query = query or "customer profile"
    documents_with_scores = vector_store.similarity_search_with_score(
        search_query,
        k=k,
        filter={"customer_id": f"{customer_id:04d}"},
    )

    return [
        {
            "content": document.page_content,
            "metadata": dict(document.metadata or {}),
            "score": score,
        }
        for document, score in documents_with_scores
    ]


class RetrievalAgent:
    def retrieve(self, customer_id: int | str) -> RetrievalResult:
        normalized_customer_id = normalize_customer_id(customer_id)
        customer = load_customer_record(normalized_customer_id)
        transactions = load_customer_transactions(normalized_customer_id)
        pdf_context = retrieve_pdf_context(normalized_customer_id)

        return RetrievalResult(
            customer_id=normalized_customer_id,
            customer=customer_to_dict(customer) if customer is not None else None,
            transactions=[transaction_to_dict(transaction) for transaction in transactions],
            pdf_context=pdf_context,
        )


def retrieve_customer_data(customer_id: int | str) -> dict[str, Any]:
    result = RetrievalAgent().retrieve(customer_id)
    return {
        "customer_id": result.customer_id,
        "customer": result.customer,
        "transactions": result.transactions,
        "pdf_context": result.pdf_context,
        "transaction_count": len(result.transactions),
        "pdf_context_count": len(result.pdf_context),
    }