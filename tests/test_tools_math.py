"""Unit tests for the financial/math tools in src/tools/math.py."""

import pytest

from src.tools import math as math_tools


def test_calculate_expression_evaluates_arithmetic():
    assert "137" in math_tools.calculate_expression.invoke({"expression": "sqrt(144) + 5**3"})


def test_calculate_expression_solves_an_equation():
    text = math_tools.calculate_expression.invoke({"expression": "2*x + 500 = 2500"})
    assert "x" in text and "1000" in text


def test_calculate_expression_rejects_a_bad_expression():
    assert "Error" in math_tools.calculate_expression.invoke({"expression": "2 +* 3"})


def test_annual_income_matches_hand_calculation():
    text = math_tools.calculate_annual_income.invoke(
        {
            "monthly_revenue": 18_500,
            "monthly_expenses": 9_200,
            "tax_rate_percent": 15,
            "annual_growth_rate_percent": 12,
        }
    )
    # 18,500*12 = 222,000 revenue; (222,000-110,400) = 111,600 pre-tax
    assert "222,000.00" in text
    assert "111,600.00" in text
    assert "94,860.00" in text  # 111,600 - 15%


def test_annual_income_never_produces_a_negative_tax():
    text = math_tools.calculate_annual_income.invoke(
        {"monthly_revenue": 1_000, "monthly_expenses": 2_000, "tax_rate_percent": 20}
    )
    assert "Estimated Tax (20.0%): 0.00" in text


def test_growth_metrics_compute_cagr():
    text = math_tools.calculate_growth_metrics.invoke(
        {"initial_value": 100, "final_value": 200, "periods": 2}
    )
    assert "CAGR" in text
    assert "41.42%" in text


def test_growth_metrics_guard_the_zero_base():
    assert "Error" in math_tools.calculate_growth_metrics.invoke(
        {"initial_value": 0, "final_value": 10}
    )


def test_profit_and_breakeven():
    text = math_tools.calculate_profit_and_breakeven.invoke(
        {"selling_price": 20, "variable_cost_per_unit": 8, "fixed_costs": 1_200, "units_sold": 200}
    )
    assert "Break-Even Point: 100 units" in text
    assert "Net Profit: 1,200.00" in text


def test_profit_and_breakeven_handles_zero_variable_cost():
    text = math_tools.calculate_profit_and_breakeven.invoke(
        {"selling_price": 10, "variable_cost_per_unit": 0, "fixed_costs": 100}
    )
    assert "N/A (0 cost)" in text


def test_profit_and_breakeven_reports_an_impossible_break_even():
    text = math_tools.calculate_profit_and_breakeven.invoke(
        {"selling_price": 5, "variable_cost_per_unit": 5, "fixed_costs": 100}
    )
    assert "Impossible" in text


def test_roi_and_payback():
    text = math_tools.calculate_roi_and_payback.invoke(
        {"investment_cost": 10_000, "total_return": 15_000, "annual_cash_flow": 5_000}
    )
    assert "+50.00%" in text
    assert "2.00 years" in text


def test_npv_and_irr():
    text = math_tools.calculate_npv_and_irr.invoke(
        {"discount_rate_percent": 10, "cash_flows": [-50_000, 15_000, 20_000, 25_000]}
    )
    assert "Net Present Value (NPV): -1,051.84" in text
    assert "8.90%" in text


def test_npv_requires_two_cash_flows():
    assert "Error" in math_tools.calculate_npv_and_irr.invoke(
        {"discount_rate_percent": 10, "cash_flows": [-100]}
    )


def test_loan_payment_zero_interest():
    text = math_tools.calculate_loan_payment.invoke(
        {"principal": 12_000, "annual_interest_rate_percent": 0, "years": 1}
    )
    assert "1,000.00" in text


def test_linear_forecast():
    text = math_tools.forecast_linear_trend.invoke(
        {"historical_values": [10, 20, 30, 40], "periods_ahead": 2}
    )
    assert "R-squared Fit: 1.0000" in text
    assert "[50.0, 60.0]" in text


def test_linear_forecast_needs_two_points():
    assert "Error" in math_tools.forecast_linear_trend.invoke({"historical_values": [1]})


def test_unit_economics():
    text = math_tools.calculate_unit_economics.invoke(
        {
            "marketing_spend": 5_000,
            "new_customers": 50,
            "arpu_monthly": 50,
            "gross_margin_percent": 80,
            "monthly_churn_percent": 4,
        }
    )
    assert "Customer Acquisition Cost (CAC): 100.00" in text
    assert "1,000.00" in text  # LTV = 40 / 0.04
    assert "10.00x" in text


@pytest.mark.parametrize(
    "name",
    [
        "calculate_expression",
        "calculate_annual_income",
        "calculate_growth_metrics",
        "calculate_profit_and_breakeven",
        "calculate_roi_and_payback",
        "calculate_npv_and_irr",
        "calculate_loan_payment",
        "forecast_linear_trend",
        "calculate_unit_economics",
    ],
)
def test_every_math_tool_is_registered(name):
    assert name in {tool.name for tool in math_tools.tools}
