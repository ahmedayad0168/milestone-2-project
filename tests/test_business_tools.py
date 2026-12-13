from src.tools.business import assess_business_risks_and_guardrails, evaluate_inventory_reorder, search_company_knowledge


def test_inventory_sku_104_uses_sop_formula_and_does_not_invent_30_day_target():
    result = evaluate_inventory_reorder.invoke({
        "product_id": "SKU-104",
        "product_name": "Wireless Mouse",
        "current_stock": 12,
        "reorder_level": 20,
        "daily_sales_rate": 3,
    })
    assert "Estimated stock cover: 4.0 days" in result
    assert "HIGH" in result
    assert "Suggested draft quantity: 51 units" in result
    assert "30-day" not in result
    assert "manager/owner approval is required" in result
    assert "does not change stock" not in result.lower()  # the tool must disclaim side effects explicitly elsewhere
    assert "do not place the order" in result.lower()


def test_inventory_rounds_to_confirmed_pack_size():
    result = evaluate_inventory_reorder.invoke({
        "product_id": "SKU-1", "product_name": "Sample", "current_stock": 0,
        "reorder_level": 5, "daily_sales_rate": 1,
        "lead_time_days": 7, "supplier_pack_size": 12,
    })
    assert "Suggested draft quantity: 24 units" in result


def test_inventory_zero_sales_requires_manager_review():
    result = evaluate_inventory_reorder.invoke({
        "product_id": "SKU-2", "product_name": "Slow item", "current_stock": 0,
        "reorder_level": 3, "daily_sales_rate": 0,
    })
    assert "not calculated" in result.lower()
    assert "manager" in result.lower()


def test_returns_policy_has_correct_retail_and_wholesale_rules():
    result = search_company_knowledge.invoke({"query": "retail wholesale return refund 14 days 7 days damaged"})
    assert "14 calendar days" in result
    assert "7-day" in result
    assert "30-day" not in result


def test_guardrails_retrieve_policy_instead_of_hardcoded_period():
    result = assess_business_risks_and_guardrails.invoke({"proposed_action": "approve customer refund"})
    assert "returns_and_refunds.md" in result
    assert "2,000 EGP" in result
    assert "30-day" not in result


def test_unknown_policy_does_not_invent_answer():
    result = assess_business_risks_and_guardrails.invoke({"proposed_action": "floribundal zqzx unikorn 918273"})
    assert "No relevant internal policy section" in result


def test_inventory_uses_supplier_specific_lead_time_and_minimum_order():
    result = evaluate_inventory_reorder.invoke({
        "product_id": "SKU-3", "product_name": "Paper cups", "current_stock": 0,
        "reorder_level": 20, "daily_sales_rate": 2, "supplier": "PackRight Supplies",
        "unit_cost_egp": 10,
    })
    assert "7 calendar days (supplier policy for PackRight Supplies)" in result
    assert "Supplier minimum order value: 5,000 EGP" in result
