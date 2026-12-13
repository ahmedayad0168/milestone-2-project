"""Unit tests for the business/policy tools in src/tools/business.py."""

from pathlib import Path

import pytest

from src.tools import business


@pytest.fixture
def knowledge_dir(tmp_path, monkeypatch):
    directory = tmp_path / "knowledge"
    directory.mkdir()
    (directory / "returns.md").write_text(
        "# Returns and Refunds\n\nReturns are accepted within 14 days of delivery.\n",
        encoding="utf-8",
    )
    (directory / "shipping.md").write_text(
        "# Shipping Policy\n\nStandard dispatch takes 1-2 business days.\n",
        encoding="utf-8",
    )
    (directory / "empty.md").write_text("", encoding="utf-8")
    monkeypatch.setattr(business, "KNOWLEDGE_DIR", directory)
    return directory


def test_empty_query_lists_every_policy(knowledge_dir):
    text = business.search_company_knowledge.invoke({"query": ""})
    assert "Available Company Policies & SOPs" in text
    assert "returns.md: Returns and Refunds" in text
    assert "shipping.md: Shipping Policy" in text


def test_empty_policy_file_does_not_crash_the_catalog(knowledge_dir):
    """Regression: the first line of an empty file used to raise IndexError."""
    text = business.search_company_knowledge.invoke({"query": ""})
    assert "empty.md: empty.md" in text


def test_query_returns_the_matching_policy_body(knowledge_dir):
    text = business.search_company_knowledge.invoke({"query": "returns refunds"})
    assert "=== returns.md ===" in text
    assert "14 days" in text


def test_unknown_query_lists_available_files(knowledge_dir):
    text = business.search_company_knowledge.invoke({"query": "zzz qqq"})
    assert "No direct match" in text
    assert "returns.md" in text


def test_missing_knowledge_dir_is_reported(monkeypatch, tmp_path):
    monkeypatch.setattr(business, "KNOWLEDGE_DIR", tmp_path / "nope")
    assert "not found" in business.search_company_knowledge.invoke({"query": ""}).lower()


def test_inventory_reorder_flags_a_stockout_and_drafts_a_request():
    text = business.evaluate_inventory_reorder.invoke(
        {
            "product_id": "SKU-1",
            "product_name": "Espresso beans 1kg",
            "current_stock": 10,
            "reorder_level": 20,
            "daily_sales_rate": 3.0,
            "supplier": "Nile Roasters",
            "lead_time_days": 7,
        }
    )
    assert "Reorder Trigger Met" in text and "YES" in text
    assert "High-Priority Shortage Risk" in text and "FLAG TO MANAGER" in text
    assert "[DRAFT REPLENISHMENT REQUEST - REQUIRES MANAGER APPROVAL]" in text
    assert "Nile Roasters" in text


def test_inventory_reorder_is_quiet_when_stock_is_healthy():
    text = business.evaluate_inventory_reorder.invoke(
        {
            "product_id": "SKU-2",
            "product_name": "Paper cups",
            "current_stock": 500,
            "reorder_level": 100,
            "daily_sales_rate": 5.0,
        }
    )
    assert "No purchase order needed yet" in text


def test_inventory_reorder_survives_a_zero_sales_rate():
    text = business.evaluate_inventory_reorder.invoke(
        {
            "product_id": "SKU-3",
            "product_name": "Idle stock",
            "current_stock": 5,
            "reorder_level": 5,
            "daily_sales_rate": 0.0,
        }
    )
    assert "inf days" in text


def test_weighted_decision_matrix_ranks_options():
    text = business.weighted_decision_matrix.invoke(
        {
            "options": ["Buy", "Lease"],
            "criteria_weights": {"Cost": 0.6, "Risk": 0.4},
            "scores": {"Buy": {"Cost": 9, "Risk": 4}, "Lease": {"Cost": 5, "Risk": 9}},
        }
    )
    assert "Top Quantitative Choice" in text
    assert text.index("Buy") < text.index("Lease")


def test_weighted_decision_matrix_validates_input():
    assert "Error" in business.weighted_decision_matrix.invoke(
        {"options": [], "criteria_weights": {}, "scores": {}}
    )
    assert "Error" in business.weighted_decision_matrix.invoke(
        {"options": ["A"], "criteria_weights": {"x": 0}, "scores": {}}
    )


@pytest.mark.parametrize(
    "action,expected",
    [
        ("issue a refund for a damaged bag", "Returns/Refunds Guardrail"),
        ("reorder beans from the supplier", "Inventory/Purchasing Guardrail"),
        ("the carrier has a delivery delay", "Shipping Guardrail"),
        ("email the customer their personal data", "Customer Data Guardrail"),
        ("hire a new barista", "General Business Guardrail"),
    ],
)
def test_guardrails_match_the_action(action, expected):
    assert expected in business.assess_business_risks_and_guardrails.invoke(
        {"proposed_action": action}
    )


def test_every_tool_is_registered():
    names = {tool.name for tool in business.tools}
    assert names == {
        "search_company_knowledge",
        "evaluate_inventory_reorder",
        "weighted_decision_matrix",
        "assess_business_risks_and_guardrails",
    }
