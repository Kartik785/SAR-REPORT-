from __future__ import annotations

from datetime import datetime, timedelta, timezone
import random
import sys
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Iterable

from sqlalchemy import delete
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

PDF_DIR = PROJECT_ROOT / "data" / "customer_profiles"

from app.database.connection import get_session
from app.database.init_db import init_database
from app.database.models import Alert, Customer, SARReport, Transaction


FIRST_NAMES = [
    "Ava", "Noah", "Mia", "Liam", "Sophia", "Ethan", "Emma", "Olivia", "Lucas", "Amelia",
    "Mason", "Isabella", "Logan", "Harper", "Elijah", "Evelyn", "James", "Ella", "Benjamin", "Abigail",
    "Henry", "Grace", "Sebastian", "Chloe", "Alexander", "Lily", "Daniel", "Zoe", "Jack", "Nora",
]

LAST_NAMES = [
    "Anderson", "Brown", "Clark", "Davis", "Garcia", "Harris", "Jackson", "Johnson", "Jones", "Martinez",
    "Miller", "Moore", "Nguyen", "Robinson", "Smith", "Taylor", "Thomas", "White", "Wilson", "Young",
]

OCCUPATIONS = [
    "Software Engineer", "Teacher", "Nurse", "Accountant", "Sales Manager", "Construction Supervisor",
    "Marketing Specialist", "Operations Analyst", "Small Business Owner", "Consultant", "Electrician",
    "Project Manager", "Financial Analyst", "Restaurant Manager", "Designer", "Driver", "Retail Associate",
    "Research Scientist", "Mechanic", "Administrative Assistant",
]

DOMESTIC_LOCATIONS = [
    "New York, USA", "Chicago, USA", "Dallas, USA", "San Francisco, USA", "Atlanta, USA", "Seattle, USA",
    "Boston, USA", "Denver, USA", "Miami, USA", "Los Angeles, USA",
]

FOREIGN_LOCATIONS = [
    "Toronto, Canada", "London, UK", "Dubai, UAE", "Singapore", "Hong Kong", "Panama City, Panama",
    "Lagos, Nigeria", "Istanbul, Turkey", "Manila, Philippines", "Frankfurt, Germany",
]

TRANSACTION_TYPES = ["deposit", "withdrawal", "transfer", "payment", "cash_withdrawal", "wire_transfer"]


def weighted_choice(pairs: Iterable[tuple[str, float]], rng: random.Random) -> str:
    items = list(pairs)
    threshold = rng.random() * sum(weight for _, weight in items)
    running_total = 0.0
    for value, weight in items:
        running_total += weight
        if running_total >= threshold:
            return value
    return items[-1][0]


def generate_name(rng: random.Random) -> str:
    return f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}"


def generate_income(rng: random.Random, suspicious: bool) -> float:
    if suspicious:
        return round(rng.uniform(35_000, 120_000), 2)
    return round(max(24_000, rng.lognormvariate(11.0, 0.45)), 2)


def generate_risk_level(income: float, suspicious: bool) -> str:
    if suspicious:
        return "high"
    if income >= 150_000:
        return "low"
    if income >= 75_000:
        return "medium"
    return "medium"


def create_transaction(customer_id: int, rng: random.Random, suspicious: bool, income: float) -> Transaction:
    if suspicious:
        amount = round(rng.uniform(max(8_000, income * 0.12), max(25_000, income * 0.6)), 2)
        transaction_type = weighted_choice(
            [("wire_transfer", 4.0), ("transfer", 3.0), ("cash_withdrawal", 2.0), ("payment", 1.0)],
            rng,
        )
        location = rng.choice(FOREIGN_LOCATIONS)
    else:
        amount = round(max(10.0, rng.lognormvariate(4.8, 0.9)), 2)
        transaction_type = weighted_choice(
            [("deposit", 2.0), ("withdrawal", 2.0), ("transfer", 3.0), ("payment", 3.0), ("cash_withdrawal", 1.0)],
            rng,
        )
        location = rng.choice(DOMESTIC_LOCATIONS if rng.random() < 0.9 else FOREIGN_LOCATIONS)

    timestamp = datetime.now(timezone.utc) - timedelta(days=rng.randint(0, 730), hours=rng.randint(0, 23), minutes=rng.randint(0, 59))
    return Transaction(
        customer_id=customer_id,
        amount=amount,
        transaction_type=transaction_type,
        location=location,
        timestamp=timestamp,
    )


def build_customer_transactions(rng: random.Random, customer_id: int, suspicious: bool, income: float) -> list[Transaction]:
    if suspicious:
        transaction_count = rng.randint(18, 40)
    else:
        transaction_count = rng.randint(3, 15)
    return [create_transaction(customer_id, rng, suspicious, income) for _ in range(transaction_count)]


def money(value: float) -> str:
    return f"${Decimal(str(value)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP):,}"


def summarize_transactions(transactions: list[Transaction]) -> dict[str, str]:
    if not transactions:
        return {
            "count": "0",
            "total": money(0),
            "average": money(0),
            "largest": money(0),
            "domestic": "0",
            "foreign": "0",
        }

    total_amount = sum(transaction.amount for transaction in transactions)
    domestic_count = sum(1 for transaction in transactions if transaction.location and transaction.location.endswith("USA"))
    foreign_count = len(transactions) - domestic_count

    return {
        "count": str(len(transactions)),
        "total": money(total_amount),
        "average": money(total_amount / len(transactions)),
        "largest": money(max(transaction.amount for transaction in transactions)),
        "domestic": str(domestic_count),
        "foreign": str(foreign_count),
    }


def build_pdf_profile(customer: Customer, transaction_summary: dict[str, str]) -> None:
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    file_path = PDF_DIR / f"customer_{customer.customer_id:04d}.pdf"

    styles = getSampleStyleSheet()
    title_style = styles["Title"]
    body_style = styles["BodyText"]

    story = [
        Paragraph(f"Customer Profile - {customer.name}", title_style),
        Spacer(1, 0.2 * inch),
        Paragraph(f"Customer ID: {customer.customer_id}", body_style),
        Paragraph(f"Occupation: {customer.occupation or 'Unknown'}", body_style),
        Paragraph(f"Annual Income: {money(customer.annual_income or 0)}", body_style),
        Paragraph(f"Risk Level: {customer.risk_level or 'unknown'}", body_style),
        Spacer(1, 0.2 * inch),
        Paragraph("Transaction Summary", styles["Heading2"]),
    ]

    summary_table = Table(
        [
            ["Metric", "Value"],
            ["Transaction Count", transaction_summary["count"]],
            ["Total Volume", transaction_summary["total"]],
            ["Average Transaction", transaction_summary["average"]],
            ["Largest Transaction", transaction_summary["largest"]],
            ["Domestic Transactions", transaction_summary["domestic"]],
            ["Foreign Transactions", transaction_summary["foreign"]],
        ],
        colWidths=[2.4 * inch, 3.8 * inch],
    )
    summary_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f3c88")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.whitesmoke, colors.HexColor("#eef2ff")]),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(summary_table)

    doc = SimpleDocTemplate(
        str(file_path),
        pagesize=letter,
        rightMargin=0.75 * inch,
        leftMargin=0.75 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
    )
    doc.build(story)


def generate_customer_profiles(customers: list[Customer], transactions: list[Transaction]) -> None:
    grouped_transactions: dict[int, list[Transaction]] = defaultdict(list)
    for transaction in transactions:
        grouped_transactions[transaction.customer_id].append(transaction)

    for customer in customers:
        build_pdf_profile(customer, summarize_transactions(grouped_transactions.get(customer.customer_id, [])))


def main() -> None:
    init_database()
    rng = random.Random(42)
    PDF_DIR.mkdir(parents=True, exist_ok=True)

    for pdf_file in PDF_DIR.glob("*.pdf"):
        pdf_file.unlink()

    with get_session() as session:
        session.execute(delete(SARReport))
        session.execute(delete(Alert))
        session.execute(delete(Transaction))
        session.execute(delete(Customer))
        session.commit()

        suspicious_customer_ids = set(rng.sample(range(1, 1001), 50))
        customers: list[Customer] = []
        all_transactions: list[Transaction] = []
        alerts: list[Alert] = []
        sar_reports: list[SARReport] = []

        for customer_id in range(1, 1001):
            suspicious = customer_id in suspicious_customer_ids
            income = generate_income(rng, suspicious)
            customer = Customer(
                customer_id=customer_id,
                name=generate_name(rng),
                occupation=rng.choice(OCCUPATIONS),
                annual_income=income,
                risk_level=generate_risk_level(income, suspicious),
            )
            customers.append(customer)

            customer_transactions = build_customer_transactions(rng, customer_id, suspicious, income)
            all_transactions.extend(customer_transactions)

            if suspicious:
                risk_score = round(rng.uniform(0.82, 0.99), 2)
                alerts.append(
                    Alert(
                        customer_id=customer_id,
                        risk_score=risk_score,
                        status="open",
                    )
                )
                sar_reports.append(
                    SARReport(
                        customer_id=customer_id,
                        report_text=(
                            f"Customer {customer.name} generated unusually large transaction volumes that exceed declared income, "
                            f"including repeated foreign transfers and high-value movements across multiple jurisdictions."
                        ),
                        generated_at=datetime.now(timezone.utc),
                    )
                )

        transaction_total = len(all_transactions)
        if transaction_total < 10_000:
            shortfall = 10_000 - transaction_total
            eligible_customers = customers[:]
            for _ in range(shortfall):
                customer = rng.choice(eligible_customers)
                is_suspicious = customer.customer_id in suspicious_customer_ids
                all_transactions.append(create_transaction(customer.customer_id, rng, is_suspicious, customer.annual_income or 50_000))
        elif transaction_total > 10_000:
            all_transactions = all_transactions[:10_000]

        generate_customer_profiles(customers, all_transactions)

        session.add_all(customers)
        session.flush()

        session.add_all(all_transactions)
        session.add_all(alerts)
        session.add_all(sar_reports)
        session.commit()

    print("Synthetic banking dataset created in SQLite.")
    print("Customers: 1000")
    print("Transactions: 10000")
    print("Suspicious customers: 50")


if __name__ == "__main__":
    main()