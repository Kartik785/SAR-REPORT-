from __future__ import annotations

import os
from typing import Any

import httpx
import pandas as pd
import streamlit as st

DEFAULT_API_BASE_URL = os.getenv("SAR_API_BASE_URL", "http://127.0.0.1:8000")

st.set_page_config(
    page_title="SAR Banking Dashboard",
    page_icon="🏦",
    layout="wide",
    initial_sidebar_state="expanded",
)

CUSTOM_CSS = """
<style>
    .stApp {
        background: linear-gradient(180deg, #f5f7fb 0%, #eef3f9 42%, #f9fbfd 100%);
    }
    .hero-card {
        background: linear-gradient(135deg, #0b1f33 0%, #12375b 55%, #1a5a88 100%);
        border-radius: 22px;
        padding: 24px 26px;
        color: white;
        box-shadow: 0 18px 45px rgba(11, 31, 51, 0.16);
    }
    .hero-card h1, .hero-card p { color: white; }
    .metric-panel {
        background: rgba(255, 255, 255, 0.86);
        border: 1px solid rgba(15, 23, 42, 0.08);
        border-radius: 18px;
        padding: 18px 20px;
        box-shadow: 0 10px 28px rgba(15, 23, 42, 0.06);
    }
    .section-label {
        font-size: 0.82rem;
        text-transform: uppercase;
        letter-spacing: 0.12em;
        color: #4b5563;
        font-weight: 700;
        margin-bottom: 0.35rem;
    }
    .customer-title {
        font-size: 1.65rem;
        font-weight: 800;
        color: #0f172a;
        margin-bottom: 0.15rem;
    }
    .customer-subtitle {
        color: #475569;
        margin-bottom: 0;
    }
    .pill {
        display: inline-block;
        padding: 0.35rem 0.7rem;
        border-radius: 999px;
        background: #e2e8f0;
        color: #0f172a;
        font-weight: 700;
        font-size: 0.8rem;
        margin-right: 0.4rem;
        margin-bottom: 0.35rem;
    }
</style>
"""

st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


def format_currency(value: Any) -> str:
    try:
        return f"${float(value):,.2f}"
    except (TypeError, ValueError):
        return "$0.00"


class SARApiClient:
    def __init__(self, base_url: str = DEFAULT_API_BASE_URL) -> None:
        self.base_url = base_url.rstrip("/")

    def _request(self, method: str, path: str) -> dict[str, Any]:
        with httpx.Client(timeout=300.0) as client:
            response = client.request(method, f"{self.base_url}{path}")
            response.raise_for_status()
            return response.json()

    def get_stats(self) -> dict[str, int]:
        payload = self._request("GET", "/stats")
        return {
            "total_customers": int(payload.get("total_customers", 0)),
            "total_transactions": int(payload.get("total_transactions", 0)),
        }

    def get_customer(self, customer_id: int) -> dict[str, Any] | None:
        try:
            payload = self._request("GET", f"/customer/{customer_id}")
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 404:
                return None
            raise
        return payload.get("customer")

    def get_transactions(self, customer_id: int) -> list[dict[str, Any]]:
        payload = self._request("GET", f"/transactions/{customer_id}")
        return payload.get("transactions", [])

    def analyze_customer(self, customer_id: int) -> dict[str, Any]:
        payload = self._request("POST", f"/analyze/{customer_id}")
        return payload.get("analysis_results", {})

    def generate_sar(self, customer_id: int) -> dict[str, Any]:
        payload = self._request("POST", f"/generate-sar/{customer_id}")
        return payload.get("sar_report", {})


@st.cache_data(ttl=60)
def cached_stats(api_base_url: str) -> dict[str, int]:
    try:
        return SARApiClient(api_base_url).get_stats()
    except Exception:
        return {"total_customers": 0, "total_transactions": 0}


def render_stat_card(label: str, value: str, helper: str) -> None:
    st.markdown(
        f"""
        <div class="metric-panel">
            <div class="section-label">{label}</div>
            <div style="font-size: 2rem; font-weight: 800; color: #0f172a; line-height: 1.1;">{value}</div>
            <div style="color: #64748b; margin-top: 0.35rem;">{helper}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_customer_profile(customer: dict[str, Any] | None) -> None:
    if not customer:
        st.warning("No customer record found for the selected ID.")
        return

    left_col, right_col, extra_col = st.columns([2.2, 1.1, 1.1])
    with left_col:
        st.markdown(
            f"""
            <div class="metric-panel">
                <div class="section-label">Customer Details</div>
                <div class="customer-title">{customer.get('name', 'Unknown Customer')}</div>
                <div class="customer-subtitle">Customer ID {customer.get('customer_id')}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with right_col:
        st.markdown(
            f"""
            <div class="metric-panel">
                <div class="section-label">Occupation</div>
                <div style="font-size: 1.15rem; font-weight: 700; color: #0f172a;">{customer.get('occupation', 'Unknown')}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with extra_col:
        st.markdown(
            f"""
            <div class="metric-panel">
                <div class="section-label">Risk Level</div>
                <div style="font-size: 1.15rem; font-weight: 700; color: #0f172a;">{customer.get('risk_level', 'unknown')}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    income_col, history_col = st.columns([1, 2])
    with income_col:
        st.markdown(
            f"""
            <div class="metric-panel" style="height: 100%;">
                <div class="section-label">Annual Income</div>
                <div style="font-size: 1.6rem; font-weight: 800; color: #0f172a;">{format_currency(customer.get('annual_income'))}</div>
                <div style="color: #64748b; margin-top: 0.35rem;">Declared income profile</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with history_col:
        badges = [
            f"Customer ID {customer.get('customer_id')}",
            customer.get("occupation", "Unknown"),
            customer.get("risk_level", "unknown").title(),
        ]
        st.markdown(
            "<div class='metric-panel'><div class='section-label'>Profile Tags</div>"
            + "".join(f"<span class='pill'>{badge}</span>" for badge in badges)
            + "</div>",
            unsafe_allow_html=True,
        )


def render_transaction_history(transactions: list[dict[str, Any]]) -> None:
    st.subheader("Transaction History")
    if not transactions:
        st.info("No transactions found for this customer.")
        return

    frame = pd.DataFrame(transactions)
    if "timestamp" in frame.columns:
        frame["timestamp"] = pd.to_datetime(frame["timestamp"])
        frame = frame.sort_values("timestamp", ascending=False)

    display_frame = frame.copy()
    if "amount" in display_frame.columns:
        display_frame["amount"] = display_frame["amount"].map(format_currency)

    st.dataframe(display_frame, use_container_width=True, hide_index=True)


def render_report(report: dict[str, Any] | None) -> None:
    st.subheader("Generated SAR Report")
    if not report:
        st.info("No SAR report generated yet.")
        return

    st.markdown(
        f"""
        <div class="metric-panel">
            <div class="section-label">Report Title</div>
            <div class="customer-title">{report.get('report_title', 'Suspicious Activity Report')}</div>
            <div class="customer-subtitle">Generated at {report.get('generated_at', 'N/A')}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    report_col, details_col = st.columns([1.1, 1])
    with report_col:
        st.markdown("##### SAR Narrative")
        st.write(report.get("sar_narrative", ""))
        st.markdown("##### Final Recommendation")
        st.success(report.get("final_recommendation", ""))
    with details_col:
        st.markdown("##### Customer Information")
        st.json(report.get("customer_information", {}))
        st.markdown("##### Risk Summary")
        st.write(report.get("risk_summary", ""))

    st.markdown("##### Evidence Summary")
    for item in report.get("evidence_summary", []):
        st.write(f"- {item}")

    st.markdown("##### Suspicious Activity Details")
    for item in report.get("suspicious_activity_details", []):
        st.write(f"- {item}")

    if "analysis_risk_score" in report:
        st.caption(f"Analysis risk score: {report.get('analysis_risk_score')}")


def main() -> None:
    st.markdown(
        """
        <div class="hero-card">
            <h1>Banking SAR Intelligence Dashboard</h1>
            <p>Search customer records, inspect transactions, analyze suspicious activity, and generate a professional SAR report through FastAPI and LangGraph.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    api_base_url = st.sidebar.text_input("FastAPI Base URL", value=DEFAULT_API_BASE_URL)
    client = SARApiClient(api_base_url)

    stats = cached_stats(api_base_url)
    max_customer_id = max(stats.get("total_customers", 0), 1)

    st.write("")
    kpi_col1, kpi_col2, kpi_col3 = st.columns(3)
    with kpi_col1:
        render_stat_card("Total Customers", f"{stats['total_customers']:,}", "Synthetic customer base loaded in SQLite")
    with kpi_col2:
        render_stat_card("Total Transactions", f"{stats['total_transactions']:,}", "Transaction history available through FastAPI")
    with kpi_col3:
        render_stat_card("Customer Profiles", f"{stats['total_customers']:,}", "PDF profiles indexed in ChromaDB")

    with st.sidebar:
        st.header("Customer Search")
        selected_customer_id = st.number_input(
            "Search by customer_id",
            min_value=1,
            max_value=max_customer_id,
            value=1,
            step=1,
        )

        st.caption("Use the buttons below to run analysis or generate a SAR report for the selected customer.")

    if "retrieved_customer" not in st.session_state:
        st.session_state.retrieved_customer = None
    if "analysis_results" not in st.session_state:
        st.session_state.analysis_results = None
    if "sar_report" not in st.session_state:
        st.session_state.sar_report = None

    action_col1, action_col2, action_col3 = st.columns([1, 1, 2])
    with action_col1:
        if st.button("Load Customer", use_container_width=True):
            try:
                customer = client.get_customer(int(selected_customer_id))
                transactions = client.get_transactions(int(selected_customer_id)) if customer else []
                st.session_state.retrieved_customer = {
                    "customer": customer,
                    "transactions": transactions,
                }
                st.session_state.analysis_results = None
                st.session_state.sar_report = None
            except Exception as exc:
                st.error(f"Failed to load customer data: {exc}")
    with action_col2:
        if st.button("Analyze Customer", use_container_width=True):
            try:
                retrieved = st.session_state.retrieved_customer or {
                    "customer": client.get_customer(int(selected_customer_id)),
                    "transactions": client.get_transactions(int(selected_customer_id)),
                }
                st.session_state.retrieved_customer = retrieved
                st.session_state.analysis_results = client.analyze_customer(int(selected_customer_id))
                st.session_state.sar_report = None
            except Exception as exc:
                st.error(f"Failed to analyze customer: {exc}")
    with action_col3:
        if st.button("Generate SAR", type="primary", use_container_width=True):
            try:
                retrieved = st.session_state.retrieved_customer or {
                    "customer": client.get_customer(int(selected_customer_id)),
                    "transactions": client.get_transactions(int(selected_customer_id)),
                }
                st.session_state.retrieved_customer = retrieved
                if st.session_state.analysis_results is None:
                    st.session_state.analysis_results = client.analyze_customer(int(selected_customer_id))
                st.session_state.sar_report = client.generate_sar(int(selected_customer_id))
            except Exception as exc:
                st.error(f"Failed to generate SAR: {exc}")

    retrieved_customer = st.session_state.retrieved_customer
    analysis_results = st.session_state.analysis_results
    sar_report = st.session_state.sar_report

    if retrieved_customer:
        render_customer_profile(retrieved_customer.get("customer"))

        overview_col1, overview_col2 = st.columns([1.1, 1])
        with overview_col1:
            render_transaction_history(retrieved_customer.get("transactions") or [])
        with overview_col2:
            st.subheader("Workflow Status")
            st.write("Streamlit -> FastAPI -> LangGraph")
            st.write("Retrieval Agent -> Analysis Agent -> SAR Agent")
            st.write(f"API Base URL: {api_base_url}")

    if analysis_results:
        st.subheader("Analysis Results")
        summary_col1, summary_col2, summary_col3 = st.columns(3)
        with summary_col1:
            render_stat_card("Risk Score", f"{analysis_results.get('risk_score', 0):.2f}", "LLM or heuristic assessment")
        with summary_col2:
            render_stat_card("Indicators", f"{len(analysis_results.get('suspicious_indicators', []))}", "Detected suspicious signals")
        with summary_col3:
            render_stat_card("Transactions Reviewed", f"{analysis_results.get('computed_metrics', {}).get('transaction_count', 0):,}", "Customer transaction history")

        analysis_tabs = st.tabs(["Risk Summary", "Indicators", "Metrics"])
        with analysis_tabs[0]:
            st.write(analysis_results.get("risk_summary", ""))
            st.write(analysis_results.get("explanation", ""))
        with analysis_tabs[1]:
            for indicator in analysis_results.get("suspicious_indicators", []):
                st.write(f"- {indicator}")
        with analysis_tabs[2]:
            st.json(analysis_results.get("computed_metrics", {}))

    render_report(sar_report)


if __name__ == "__main__":
    main()
