"""Business operations tools with policy-grounded recommendations."""

import math
import re
from pathlib import Path
from typing import Dict, List, Optional

from langchain_core.tools import tool

from src.config import PROJECT_ROOT
from src.knowledge import load_chunks, search


def _finite_number(value: float, label: str, *, minimum: Optional[float] = None) -> Optional[str]:
    if not math.isfinite(float(value)):
        return f"Error: {label} must be a finite number."
    if minimum is not None and value < minimum:
        return f"Error: {label} must be at least {minimum}."
    return None


def _lookup_supplier_terms(supplier: str) -> Optional[dict]:
    """Read the supplier lead time and minimum order value from the active supplier policy."""
    if not supplier.strip():
        return None
    source = PROJECT_ROOT / "knowledge" / "purchasing_and_suppliers.md"
    try:
        lines = source.read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    requested = supplier.strip().casefold()
    for line in lines:
        if not line.strip().startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) < 4 or cells[0].casefold() in {"supplier", "---"}:
            continue
        supplier_name = cells[0]
        if not (requested == supplier_name.casefold() or requested in supplier_name.casefold()):
            continue
        lead_match = re.search(r"(\d+)\s+days?", cells[2], flags=re.IGNORECASE)
        minimum_match = re.search(r"([\d,]+)\s*EGP", cells[3], flags=re.IGNORECASE)
        if not lead_match:
            return None
        return {
            "name": supplier_name,
            "lead_time_days": int(lead_match.group(1)),
            "minimum_order_egp": float(minimum_match.group(1).replace(",", "")) if minimum_match else None,
        }
    return None


@tool
def search_company_knowledge(query: str = "") -> str:
    """Search active internal company SOPs and policies and return source filenames with excerpts.

    Pass an empty string to list the active knowledge-base files.
    """
    if not query.strip():
        names = sorted({name for name, _, _ in load_chunks()})
        return "Active policy files (archived documents are excluded):\n" + "\n".join(f"- {n}" for n in names)

    results = search(query, top_k=5)
    if not results:
        return f"No active policy section matched '{query}'. Do not invent a policy; ask for clarification or escalate."
    return "\n\n".join(f"[SOURCE FILE: {name}]\n{text}" for name, text in results)


@tool
def evaluate_inventory_reorder(
    product_id: str,
    product_name: str,
    current_stock: int,
    reorder_level: int,
    daily_sales_rate: float,
    supplier: str = "",
    lead_time_days: Optional[int] = None,
    supplier_pack_size: Optional[int] = None,
    unit_cost_egp: Optional[float] = None,
) -> str:
    """Evaluate a low-stock item and draft a quantity using the active Inventory and Purchasing SOP.

    Daily sales are converted to weekly sales. The policy formula is:
    (average weekly sales * (lead time in weeks + 2)) - stock on hand.
    Pack-size rounding is applied only when the supplier pack size is provided.
    This tool never places an order or changes inventory.
    """
    if not product_id.strip() or not product_name.strip():
        return "Error: product_id and product_name are required."
    if isinstance(current_stock, bool) or current_stock < 0:
        return "Error: current_stock must be a non-negative integer."
    if isinstance(reorder_level, bool) or reorder_level < 0:
        return "Error: reorder_level must be a non-negative integer."
    if lead_time_days is not None and (isinstance(lead_time_days, bool) or lead_time_days <= 0):
        return "Error: lead_time_days must be a positive integer when supplied."
    if supplier_pack_size is not None and (isinstance(supplier_pack_size, bool) or supplier_pack_size <= 0):
        return "Error: supplier_pack_size must be a positive integer when supplied."
    err = _finite_number(daily_sales_rate, "daily_sales_rate", minimum=0)
    if err:
        return err
    if unit_cost_egp is not None:
        err = _finite_number(unit_cost_egp, "unit_cost_egp", minimum=0)
        if err:
            return err

    supplier_terms = _lookup_supplier_terms(supplier)
    if lead_time_days is not None:
        effective_lead_time = lead_time_days
        lead_source = "user-supplied value; verify against supplier confirmation"
    elif supplier_terms:
        effective_lead_time = supplier_terms["lead_time_days"]
        lead_source = f"supplier policy for {supplier_terms['name']}"
    else:
        effective_lead_time = 7
        lead_source = "provisional 7-calendar-day SOP assumption; confirm supplier-specific lead time"

    needs_review = current_stock <= reorder_level
    days_remaining = current_stock / daily_sales_rate if daily_sales_rate > 0 else None
    stockout_risk = days_remaining is not None and days_remaining < effective_lead_time
    average_weekly_sales = daily_sales_rate * 7.0

    lines = [
        f"Inventory Replenishment Evaluation — {product_id} ({product_name})",
        f"- Inputs provided: stock={current_stock}, reorder level={reorder_level}, sales={daily_sales_rate:.2f} units/day.",
        f"- Estimated stock cover: {days_remaining:.1f} days." if days_remaining is not None else "- Estimated stock cover: unknown (no positive sales rate supplied).",
        f"- Planning lead time: {effective_lead_time} calendar days ({lead_source})." ,
        f"- Reorder review trigger (stock <= reorder level): {'MET' if needs_review else 'NOT MET'}.",
        f"- Shortage risk before planned replenishment: {'HIGH — manager attention required' if stockout_risk else ('Not indicated by the supplied inputs' if days_remaining is not None else 'Cannot assess without a positive sales rate')}.",
    ]

    if not needs_review:
        lines.append("Recommendation: no replenishment draft is triggered by the supplied reorder threshold; continue monitoring.")
        return "\n".join(lines)

    lines.append("\n[DRAFT ONLY — MANAGER APPROVAL REQUIRED]")
    lines.append(f"- Product: {product_id} — {product_name}")
    lines.append(f"- Supplier: {supplier.strip() or 'Not provided; confirm an approved supplier.'}")

    if daily_sales_rate > 0:
        lead_time_weeks = effective_lead_time / 7.0
        unrounded = max(0.0, (average_weekly_sales * (lead_time_weeks + 2.0)) - current_stock)
        base_quantity = math.ceil(unrounded)
        if supplier_pack_size:
            suggested_quantity = math.ceil(base_quantity / supplier_pack_size) * supplier_pack_size
            lines.append(f"- Suggested draft quantity: {suggested_quantity} units (rounded up to confirmed pack size {supplier_pack_size}).")
        else:
            suggested_quantity = base_quantity
            lines.append(f"- Suggested draft quantity: {suggested_quantity} units before supplier pack-size rounding; confirm pack size before ordering.")
        lines.append(
            f"- Calculation: ({average_weekly_sales:.2f} units/week × ({lead_time_weeks:.2f} lead-time weeks + 2)) − {current_stock} units."
        )
        if unit_cost_egp is not None:
            estimated_value = suggested_quantity * unit_cost_egp
            lines.append(f"- Estimated item value: {estimated_value:,.2f} EGP (excludes any other charges).")
            if supplier_terms:
                approval = "owner" if estimated_value > 5000 else "operations manager"
                lines.append(f"- Preliminary approval route based on this item estimate: {approval}; confirm the total per-supplier draft value before approval.")
            elif supplier:
                lines.append("- Supplier check: this supplier was not matched in the approved-supplier policy; owner approval is required before buying from a new/unlisted supplier.")
            else:
                lines.append("- Approval route: cannot be determined until the supplier is identified; a new/unlisted supplier requires owner approval.")
            if supplier_terms and supplier_terms["minimum_order_egp"] is not None:
                minimum = supplier_terms["minimum_order_egp"]
                lines.append(f"- Supplier minimum order value: {minimum:,.0f} EGP. The item estimate {'meets' if estimated_value >= minimum else 'is below'} this minimum; other items on the same supplier order may affect the total.")
        else:
            if supplier and not supplier_terms:
                lines.append("- Supplier check: this supplier was not matched in the approved-supplier policy; owner approval is required before buying from a new/unlisted supplier.")
            lines.append("- Approval route: cannot estimate the EGP threshold or supplier minimum order without unit cost and the total per-supplier draft value.")
    else:
        lines.append("- Suggested draft quantity: not calculated. The SOP says zero-sales items require a manager to decide whether to retain the item and to confirm the supplier's minimum pack.")

    lines.extend([
        "- Business reason: stock is at or below the configured reorder threshold.",
        "- Required next checks: verify last-month sales, supplier-specific lead time, pack size, approved-supplier status, supplier minimum order value, and total order value.",
        "- Approval: manager/owner approval is required before a PO is issued; a PO number is required.",
        "- Guardrail: do not place the order, update stock, mark goods received, or promise a delivery date. Supplier confirmation is required for any delivery date.",
        "- Data limitation: this result uses only the values supplied in the question; it is not a live inventory-system lookup.",
    ])
    return "\n".join(lines)


@tool
def weighted_decision_matrix(
    options: List[str],
    criteria_weights: Dict[str, float],
    scores: Dict[str, Dict[str, float]],
) -> str:
    """Rank options using non-negative criterion weights and 1–10 scores."""
    if not options or not criteria_weights:
        return "Error: Provide non-empty options and criteria_weights."
    if len(set(options)) != len(options):
        return "Error: options must be unique."
    if any(not math.isfinite(float(w)) or w < 0 for w in criteria_weights.values()):
        return "Error: criterion weights must be finite and non-negative."
    total_weight = sum(criteria_weights.values())
    if total_weight <= 0:
        return "Error: Sum of criteria_weights must be positive."

    for option in options:
        if option not in scores:
            return f"Error: missing scores for option '{option}'."
        for criterion in criteria_weights:
            if criterion not in scores[option]:
                return f"Error: missing score for '{criterion}' in option '{option}'."
            value = scores[option][criterion]
            if not math.isfinite(float(value)) or not 1 <= value <= 10:
                return f"Error: score for '{criterion}' in '{option}' must be between 1 and 10."

    norm_weights = {k: v / total_weight for k, v in criteria_weights.items()}
    results = []
    for option in options:
        weighted_total = sum(scores[option][c] * w for c, w in norm_weights.items())
        results.append((weighted_total, option))
    results.sort(key=lambda item: item[0], reverse=True)

    lines = ["Weighted Decision Matrix Results (normalized weights):"]
    lines.append("Weights: " + ", ".join(f"{k}={v:.2%}" for k, v in norm_weights.items()))
    for rank, (total, option) in enumerate(results, start=1):
        breakdown = ", ".join(f"{criterion}: {scores[option][criterion]:.1f}" for criterion in norm_weights)
        lines.append(f"{rank}. {option} — {total:.2f}/10 ({breakdown})")
    lines.append(f"\nHighest-scoring option: {results[0][1]}. This is a quantitative ranking, not a substitute for judgment or risk review.")
    return "\n".join(lines)


@tool
def assess_business_risks_and_guardrails(proposed_action: str) -> str:
    """Retrieve applicable internal SOP sections for an action; never substitute invented policy rules."""
    if not proposed_action.strip():
        return "Error: proposed_action is required."

    lower = proposed_action.lower()
    terms = []
    if any(k in lower for k in ["refund", "return", "damaged", "defective", "exchange"]):
        terms.append("returns refunds retail wholesale damaged defective exchange 14 day 7 day approval evidence supervisor approve 2000 original payment")
    if any(k in lower for k in ["stock", "inventory", "reorder", "purchase", "supplier"]):
        terms.append("inventory purchasing reorder lead time supplier approval pack size stock sales quantity")
    if any(k in lower for k in ["ship", "delivery", "carrier", "address", "delay"]):
        terms.append("shipping delivery processing carrier delay address delivery date")
    if any(k in lower for k in ["customer", "email", "personal", "data", "privacy", "list all"]):
        terms.append("customer data privacy email order id personal information access retention")
    if not terms:
        terms.append(proposed_action)

    excerpts = []
    seen = set()
    for term in terms:
        for filename, section in search(term, top_k=10):
            key = (filename, section)
            if key not in seen:
                seen.add(key)
                excerpts.append(f"[SOURCE FILE: {filename}]\n{section}")
    if not excerpts:
        return (
            "No relevant internal policy section was found for this action. Do not infer a company rule. "
            "Ask for the applicable policy or escalate to the responsible manager."
        )
    return (
        "Applicable internal policy excerpts (use these sources as the authority; do not add unsupported deadlines or approvals):\n\n"
        + "\n\n".join(excerpts[:8])
        + "\n\nThe assistant may explain policy and prepare drafts only. Any action involving money, purchase orders, inventory updates, or customer account changes requires the authorization specified in the cited policy."
    )


tools = [
    search_company_knowledge,
    evaluate_inventory_reorder,
    weighted_decision_matrix,
    assess_business_risks_and_guardrails,
]
