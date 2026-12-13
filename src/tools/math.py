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
        if not isinstance(expression, str) or not expression.strip():
            return "Error: expression is required."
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
    inputs = [monthly_revenue, monthly_expenses, tax_rate_percent, annual_growth_rate_percent]
    if any(not math.isfinite(value) for value in inputs):
        return "Error: all financial inputs must be finite numbers."
    if monthly_revenue < 0 or monthly_expenses < 0:
        return "Error: monthly revenue and expenses must be non-negative."
    if not 0 <= tax_rate_percent <= 100:
        return "Error: tax_rate_percent must be between 0 and 100."
    if annual_growth_rate_percent <= -100:
        return "Error: annual_growth_rate_percent must be greater than -100."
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
    if not math.isfinite(initial_value) or not math.isfinite(final_value):
        return "Error: initial_value and final_value must be finite."
    if initial_value == 0:
        return "Error: initial_value cannot be zero when calculating percentage growth."
    if isinstance(periods, bool) or periods <= 0:
        return "Error: periods must be a positive integer."
    if isinstance(project_future_periods, bool) or project_future_periods < 0:
        return "Error: project_future_periods must be a non-negative integer."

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
        if cagr is not None:
            rate = cagr / 100.0
            projected = final_value * ((1.0 + rate) ** project_future_periods)
            lines.append(
                f"- Projected Value after {project_future_periods} more period(s) at {rate*100:.2f}%/period: {projected:,.2f}"
            )
        elif periods == 1 and 1.0 + pct_change / 100.0 >= 0:
            rate = pct_change / 100.0
            projected = final_value * ((1.0 + rate) ** project_future_periods)
            lines.append(
                f"- Projected Value after {project_future_periods} more period(s) at {rate*100:.2f}%/period: {projected:,.2f}"
            )
        else:
            lines.append("- Future projection omitted: a defensible per-period growth rate cannot be derived from these inputs.")

    return "\n".join(lines)


@tool
def calculate_profit_and_breakeven(
    selling_price: float,
    variable_cost_per_unit: float,
    fixed_costs: float,
    units_sold: int = 0,
) -> str:
    """Calculate contribution margin, gross margin %, markup %, break-even units/revenue, and profit."""
    if any(not math.isfinite(value) for value in [selling_price, variable_cost_per_unit, fixed_costs]):
        return "Error: price and cost inputs must be finite."
    if selling_price <= 0 or variable_cost_per_unit < 0 or fixed_costs < 0 or units_sold < 0:
        return "Error: selling_price must be positive; costs and units_sold must be non-negative."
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
    if any(not math.isfinite(value) for value in [investment_cost, total_return, annual_cash_flow]):
        return "Error: ROI inputs must be finite numbers."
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
    """Calculate NPV, all numerically detected IRRs, and simple payback.

    cash_flows[0] is the time-zero cash flow, usually the negative initial investment;
    later entries are equally spaced periodic cash flows (typically annual).
    """
    if not cash_flows or len(cash_flows) < 2:
        return "Error: Provide at least 2 cash flows (initial investment plus one period)."
    if len(cash_flows) > 100:
        return "Error: at most 100 periodic cash flows are supported."
    if not math.isfinite(discount_rate_percent) or discount_rate_percent <= -100:
        return "Error: discount_rate_percent must be finite and greater than -100%."
    if any(not math.isfinite(float(cf)) for cf in cash_flows):
        return "Error: all cash flows must be finite numbers."

    rate = discount_rate_percent / 100.0
    npv = sum(float(cf) / ((1.0 + rate) ** period) for period, cf in enumerate(cash_flows))

    irr_values: list[float] = []
    if any(cf < 0 for cf in cash_flows) and any(cf > 0 for cf in cash_flows):
        # Let x = 1/(1+r); solve sum(CF_t * x**t) = 0.
        roots = np.roots([float(cf) for cf in cash_flows[::-1]])
        for root in roots:
            if abs(float(root.imag)) <= 1e-7 and float(root.real) > 0:
                x = float(root.real)
                irr = (1.0 / x - 1.0) * 100.0
                if math.isfinite(irr) and irr > -100:
                    residual = sum(float(cf) / ((1.0 + irr / 100.0) ** t) for t, cf in enumerate(cash_flows))
                    scale = max(1.0, sum(abs(float(cf)) for cf in cash_flows))
                    if abs(residual) <= 1e-5 * scale and not any(abs(irr - prior) < 1e-5 for prior in irr_values):
                        irr_values.append(irr)
    irr_values.sort()
    if not irr_values:
        irr_text = "Not found (no sign change or no reliable real solution)"
    elif len(irr_values) == 1:
        irr_text = f"{irr_values[0]:.2f}%"
    else:
        irr_text = "Multiple possible IRRs: " + ", ".join(f"{value:.2f}%" for value in irr_values)

    cumulative = float(cash_flows[0])
    payback_text = "Not reached within the supplied periods"
    if cumulative >= 0:
        payback_text = "0 periods (initial cash flow is non-negative)"
    else:
        for period, flow in enumerate(cash_flows[1:], start=1):
            previous = cumulative
            cumulative += float(flow)
            if cumulative >= 0 and flow > 0:
                fraction = (-previous) / float(flow)
                payback_text = f"{(period - 1) + fraction:.2f} periods"
                break

    if npv > 1e-9:
        decision_hint = "Positive NPV: exceeds the required return under the supplied assumptions"
    elif npv < -1e-9:
        decision_hint = "Negative NPV: below the required return under the supplied assumptions"
    else:
        decision_hint = "Approximately zero NPV: at the required return under the supplied assumptions"

    return (
        f"Capital Budgeting Analysis (discount rate: {discount_rate_percent:.2f}%):\n"
        f"- Cash flows by period: {cash_flows}\n"
        f"- NPV: {npv:,.2f} ({decision_hint})\n"
        f"- IRR: {irr_text}\n"
        f"- Simple payback: {payback_text}\n"
        "Assumption: cash flows occur at the end of equally spaced periods; period 0 is today."
    )

@tool
def calculate_loan_payment(
    principal: float,
    annual_interest_rate_percent: float,
    years: int,
    payments_per_year: int = 12,
) -> str:
    """Calculate periodic loan payment, total repayment, and total interest."""
    if any(not math.isfinite(value) for value in [principal, annual_interest_rate_percent]):
        return "Error: loan inputs must be finite numbers."
    if principal <= 0 or annual_interest_rate_percent < 0 or years <= 0 or payments_per_year <= 0:
        return "Error: principal, years, and payments_per_year must be positive; interest rate must be non-negative."
    if payments_per_year > 365 or years > 100:
        return "Error: payments_per_year must be <=365 and years must be <=100."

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
    if len(historical_values) > 1000 or isinstance(periods_ahead, bool) or not 0 <= periods_ahead <= 36:
        return "Error: provide at most 1000 historical values and periods_ahead between 0 and 36."
    if not np.isfinite(np.asarray(historical_values, dtype=float)).all():
        return "Error: historical values must all be finite."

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
    inputs = [marketing_spend, arpu_monthly, gross_margin_percent, monthly_churn_percent]
    if any(not math.isfinite(value) for value in inputs):
        return "Error: unit-economics inputs must be finite."
    if marketing_spend < 0 or new_customers <= 0 or arpu_monthly <= 0:
        return "Error: marketing_spend must be non-negative; new_customers and arpu_monthly must be positive."
    if not 0 <= gross_margin_percent <= 100 or not 0 < monthly_churn_percent <= 100:
        return "Error: gross_margin_percent must be 0–100 and monthly_churn_percent must be above 0 and at most 100."

    cac = marketing_spend / new_customers
    monthly_gp = arpu_monthly * (gross_margin_percent / 100.0)
    ltv = monthly_gp / (monthly_churn_percent / 100.0)
    ltv_cac = ltv / cac if cac > 0 else None
    payback_months = cac / monthly_gp if monthly_gp > 0 else None

    health = (
        "Not applicable (zero acquisition spend)" if ltv_cac is None else
        ("Strong (>= 3:1)" if ltv_cac >= 3.0 else ("Needs improvement (1:1 to 3:1)" if ltv_cac >= 1.0 else "Unsustainable (< 1:1)"))
    )

    lines = [
        "Unit Economics Summary:",
        f"- Customer Acquisition Cost (CAC): {cac:,.2f}",
        f"- Monthly Gross Profit / Customer: {monthly_gp:,.2f}",
        f"- Customer Lifetime Value (LTV): {ltv:,.2f}",
        f"- LTV:CAC Ratio: {ltv_cac:.2f}x ({health})" if ltv_cac is not None else f"- LTV:CAC Ratio: N/A ({health})",
        f"- CAC Payback Period: {payback_months:.1f} months" if payback_months is not None else "- CAC Payback Period: N/A (monthly gross profit is zero)",
    ]
    return "\n".join(lines)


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
