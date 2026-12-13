"""Business, financial, and general mathematical calculation tools."""

import math
from typing import List

import numpy as np
import sympy as sp
from langchain_core.tools import tool

from src.security import parse_math


@tool
def calculate_expression(expression: str) -> str:
    """Evaluate a mathematical expression or solve an algebraic equation.

    Examples:
    - '(125000 - 82000) / 125000 * 100'
    - '2*x + 500 = 2500'
    - 'sqrt(144) + 5**3'
    """
    try:
        expr_str = expression.strip()
        if "=" in expr_str:
            parts = expr_str.split("=")
            if len(parts) != 2:
                return "Error: Equation must contain a single '=' sign."
            lhs = parse_math(parts[0])
            rhs = parse_math(parts[1])
            symbols = sorted((lhs - rhs).free_symbols, key=lambda s: s.name)
            if not symbols:
                is_equal = sp.simplify(lhs - rhs) == 0
                return f"Equation identity check: {is_equal}"
            solutions = sp.solve(sp.Eq(lhs, rhs), symbols[0])
            return f"Solved for {symbols[0]}: {solutions}"

        result = parse_math(expr_str)
        numeric = sp.N(result, 10)
        return f"{expr_str} = {numeric}"
    except Exception as exc:
        return f"Error evaluating expression '{expression}': {exc}"


@tool
def calculate_annual_income(
    monthly_revenue: float,
    monthly_expenses: float = 0.0,
    tax_rate_percent: float = 0.0,
    annual_growth_rate_percent: float = 0.0,
) -> str:
    """Calculate annual revenue, expenses, pre-tax profit, net income, and next-year projection."""
    annual_revenue = monthly_revenue * 12
    annual_expenses = monthly_expenses * 12
    pre_tax_profit = annual_revenue - annual_expenses
    tax_amount = max(0.0, pre_tax_profit * (tax_rate_percent / 100.0))
    net_income = pre_tax_profit - tax_amount
    net_margin = (net_income / annual_revenue * 100.0) if annual_revenue else 0.0

    growth_factor = 1.0 + (annual_growth_rate_percent / 100.0)
    projected_revenue = annual_revenue * growth_factor
    projected_net_income = net_income * growth_factor

    return (
        f"Annual Financial Summary:\n"
        f"- Annual Gross Revenue: {annual_revenue:,.2f}\n"
        f"- Annual Expenses: {annual_expenses:,.2f}\n"
        f"- Pre-Tax Profit (EBITDA/Operating): {pre_tax_profit:,.2f}\n"
        f"- Estimated Tax ({tax_rate_percent:.1f}%): {tax_amount:,.2f}\n"
        f"- Net Annual Income: {net_income:,.2f} (Net Margin: {net_margin:.2f}%)\n"
        f"- Next-Year Projected Revenue (@ {annual_growth_rate_percent:.1f}% growth): {projected_revenue:,.2f}\n"
        f"- Next-Year Projected Net Income: {projected_net_income:,.2f}"
    )


@tool
def calculate_growth_metrics(
    initial_value: float,
    final_value: float,
    periods: int = 1,
    project_future_periods: int = 0,
) -> str:
    """Calculate absolute change, total percentage growth, CAGR, and optional future projections."""
    if initial_value == 0:
        return "Error: initial_value cannot be zero when calculating percentage growth."
    if periods <= 0:
        return "Error: periods must be a positive integer."

    diff = final_value - initial_value
    pct_change = (diff / abs(initial_value)) * 100.0

    lines = [
        f"Growth Analysis (Initial: {initial_value:,.2f} -> Final: {final_value:,.2f} over {periods} period(s)):",
        f"- Absolute Change: {diff:+,.2f}",
        f"- Total Percentage Growth: {pct_change:+.2f}%",
    ]

    cagr = None
    if initial_value > 0 and final_value > 0 and periods > 1:
        cagr = ((final_value / initial_value) ** (1.0 / periods) - 1.0) * 100.0
        lines.append(f"- Compound Growth Rate per Period (CAGR): {cagr:+.2f}%")

    if project_future_periods > 0:
        rate = (cagr / 100.0) if cagr is not None else (pct_change / 100.0)
        projected = final_value * ((1.0 + rate) ** project_future_periods)
        lines.append(
            f"- Projected Value after {project_future_periods} more period(s) at {rate*100:.2f}%/period: {projected:,.2f}"
        )

    return "\n".join(lines)


@tool
def calculate_profit_and_breakeven(
    selling_price: float,
    variable_cost_per_unit: float,
    fixed_costs: float,
    units_sold: int = 0,
) -> str:
    """Calculate contribution margin, gross margin %, markup %, break-even units/revenue, and profit."""
    contribution_margin = selling_price - variable_cost_per_unit
    margin_pct = (contribution_margin / selling_price * 100.0) if selling_price else 0.0
    markup_pct = (
        (contribution_margin / variable_cost_per_unit * 100.0)
        if variable_cost_per_unit
        else float("inf")
    )

    lines = [
        "Pricing, Margin & Break-Even Analysis:",
        f"- Selling Price: {selling_price:,.2f}",
        f"- Variable Cost / Unit: {variable_cost_per_unit:,.2f}",
        f"- Contribution Margin / Unit: {contribution_margin:,.2f}",
        f"- Gross/Contribution Margin: {margin_pct:.2f}%",
        f"- Markup on Cost: {markup_pct:.2f}%" if math.isfinite(markup_pct) else "- Markup on Cost: N/A (0 cost)",
    ]

    if contribution_margin <= 0:
        lines.append("- Break-Even: Impossible (contribution margin <= 0; price must exceed variable cost).")
    else:
        breakeven_units = math.ceil(fixed_costs / contribution_margin)
        breakeven_revenue = breakeven_units * selling_price
        lines.append(f"- Break-Even Point: {breakeven_units:,} units ({breakeven_revenue:,.2f} revenue)")

    if units_sold > 0:
        total_rev = units_sold * selling_price
        total_cost = fixed_costs + (units_sold * variable_cost_per_unit)
        net_profit = total_rev - total_cost
        lines.append(
            f"- At {units_sold:,} units sold -> Revenue: {total_rev:,.2f}, Total Cost: {total_cost:,.2f}, Net Profit: {net_profit:,.2f}"
        )

    return "\n".join(lines)


@tool
def calculate_roi_and_payback(
    investment_cost: float,
    total_return: float,
    annual_cash_flow: float = 0.0,
) -> str:
    """Calculate Return on Investment (ROI %), net gain, and payback period."""
    if investment_cost <= 0:
        return "Error: investment_cost must be positive."

    net_gain = total_return - investment_cost
    roi_pct = (net_gain / investment_cost) * 100.0
    lines = [
        "ROI & Payback Analysis:",
        f"- Investment Cost: {investment_cost:,.2f}",
        f"- Total Return: {total_return:,.2f}",
        f"- Net Gain: {net_gain:+,.2f}",
        f"- ROI: {roi_pct:+.2f}%",
    ]
    if annual_cash_flow > 0:
        payback_years = investment_cost / annual_cash_flow
        lines.append(
            f"- Payback Period (at {annual_cash_flow:,.2f}/year): {payback_years:.2f} years ({payback_years * 12:.1f} months)"
        )
    return "\n".join(lines)


@tool
def calculate_npv_and_irr(discount_rate_percent: float, cash_flows: List[float]) -> str:
    """Calculate Net Present Value (NPV) and Internal Rate of Return (IRR) from cash flows.

    cash_flows[0] is typically the initial negative investment (e.g., [-50000, 15000, 20000, 25000]).
    """
    if not cash_flows or len(cash_flows) < 2:
        return "Error: Provide at least 2 cash flows (initial investment + at least 1 period)."

    r = discount_rate_percent / 100.0
    npv = sum(cf / ((1.0 + r) ** t) for t, cf in enumerate(cash_flows))

    # Solve IRR via polynomial roots of cash flows
    irr_text = "Not defined (cash flows do not change sign)"
    if any(cf < 0 for cf in cash_flows) and any(cf > 0 for cf in cash_flows):
        coeffs = cash_flows[::-1]
        roots = np.roots(coeffs)
        real_roots = [rt.real for rt in roots if abs(rt.imag) < 1e-7 and rt.real > 0]
        if real_roots:
            # Pick root closest to 1.0 (reasonable rate)
            best_root = min(real_roots, key=lambda x: abs(x - 1.0))
            irr = (1.0 / best_root - 1.0) * 100.0
            irr_text = f"{irr:.2f}%"

    decision_hint = "Positive NPV (value-creating at this discount rate)" if npv > 0 else "Negative NPV (below target return)"
    return (
        f"Capital Budgeting Analysis (Discount Rate: {discount_rate_percent:.2f}%):\n"
        f"- Cash Flows: {cash_flows}\n"
        f"- Net Present Value (NPV): {npv:,.2f} -> {decision_hint}\n"
        f"- Internal Rate of Return (IRR): {irr_text}"
    )


@tool
def calculate_loan_payment(
    principal: float,
    annual_interest_rate_percent: float,
    years: int,
    payments_per_year: int = 12,
) -> str:
    """Calculate periodic loan payment, total repayment, and total interest."""
    if principal <= 0 or years <= 0 or payments_per_year <= 0:
        return "Error: principal, years, and payments_per_year must be positive."

    n = years * payments_per_year
    r = (annual_interest_rate_percent / 100.0) / payments_per_year
    if r == 0:
        payment = principal / n
    else:
        payment = principal * (r * (1 + r) ** n) / ((1 + r) ** n - 1)

    total_paid = payment * n
    total_interest = total_paid - principal
    return (
        f"Loan Amortization Summary:\n"
        f"- Principal: {principal:,.2f} | Rate: {annual_interest_rate_percent:.2f}% | Term: {years} yrs ({n} payments)\n"
        f"- Payment per Period: {payment:,.2f}\n"
        f"- Total Repayment: {total_paid:,.2f}\n"
        f"- Total Interest Cost: {total_interest:,.2f}"
    )


@tool
def forecast_linear_trend(historical_values: List[float], periods_ahead: int = 3) -> str:
    """Predict future values using linear regression over a sequence of historical numbers."""
    if len(historical_values) < 2:
        return "Error: Need at least 2 historical data points to fit a trend."

    x = np.arange(len(historical_values), dtype=float)
    y = np.array(historical_values, dtype=float)
    slope, intercept = np.polyfit(x, y, 1)
    y_pred = slope * x + intercept
    ss_res = np.sum((y - y_pred) ** 2)
    ss_tot = np.sum((y - np.mean(y)) ** 2)
    r2 = 1.0 - (ss_res / ss_tot) if ss_tot != 0 else 1.0

    future_x = np.arange(len(historical_values), len(historical_values) + periods_ahead, dtype=float)
    forecasts = [round(float(slope * fx + intercept), 2) for fx in future_x]

    return (
        f"Linear Trend Forecast:\n"
        f"- Historical Points: {historical_values}\n"
        f"- Slope per Period: {slope:+,.2f} | R-squared Fit: {r2:.4f}\n"
        f"- Next {periods_ahead} Forecasted Period(s): {forecasts}"
    )


@tool
def calculate_unit_economics(
    marketing_spend: float,
    new_customers: int,
    arpu_monthly: float,
    gross_margin_percent: float,
    monthly_churn_percent: float,
) -> str:
    """Calculate SaaS/subscription unit economics: CAC, LTV, LTV:CAC ratio, and CAC payback months."""
    if new_customers <= 0 or monthly_churn_percent <= 0 or arpu_monthly <= 0:
        return "Error: new_customers, arpu_monthly, and monthly_churn_percent must be positive."

    cac = marketing_spend / new_customers
    monthly_gp = arpu_monthly * (gross_margin_percent / 100.0)
    ltv = monthly_gp / (monthly_churn_percent / 100.0)
    ltv_cac = ltv / cac if cac > 0 else float("inf")
    payback_months = cac / monthly_gp if monthly_gp > 0 else float("inf")

    health = (
        "Strong (>= 3:1)"
        if ltv_cac >= 3.0
        else ("Needs improvement (1:1 to 3:1)" if ltv_cac >= 1.0 else "Unsustainable (< 1:1)")
    )

    return (
        f"Unit Economics Summary:\n"
        f"- Customer Acquisition Cost (CAC): {cac:,.2f}\n"
        f"- Monthly Gross Profit / Customer: {monthly_gp:,.2f}\n"
        f"- Customer Lifetime Value (LTV): {ltv:,.2f}\n"
        f"- LTV:CAC Ratio: {ltv_cac:.2f}x ({health})\n"
        f"- CAC Payback Period: {payback_months:.1f} months"
    )


tools = [
    calculate_expression,
    calculate_annual_income,
    calculate_growth_metrics,
    calculate_profit_and_breakeven,
    calculate_roi_and_payback,
    calculate_npv_and_irr,
    calculate_loan_payment,
    forecast_linear_trend,
    calculate_unit_economics,
]
