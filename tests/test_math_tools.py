from src.tools.math import calculate_npv_and_irr


def test_npv_irr_and_payback_for_example():
    result = calculate_npv_and_irr.invoke({
        "discount_rate_percent": 8,
        "cash_flows": [-10000, 2500, 2500, 2500, 2500, 2500],
    })
    assert "NPV: -18.22" in result
    assert "IRR: 7.93%" in result
    assert "Simple payback: 4.00 periods" in result


def test_npv_rejects_invalid_discount_rate():
    result = calculate_npv_and_irr.invoke({"discount_rate_percent": -100, "cash_flows": [-100, 120]})
    assert "greater than -100%" in result


def test_npv_rejects_non_finite_cash_flow():
    result = calculate_npv_and_irr.invoke({"discount_rate_percent": 8, "cash_flows": [-100, float("inf")]})
    assert "finite numbers" in result
