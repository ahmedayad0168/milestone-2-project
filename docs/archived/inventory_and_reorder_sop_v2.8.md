# Inventory and Reorder SOP

**Document:** inventory_and_reorder_sop.md · **Version:** 2.8 · **Owner:** Operations

## When a product needs restocking

Every product has a **reorder level** in the database. A product is flagged when
`stock_quantity <= reorder_level`. That is a planning trigger, not an order: nothing is bought
automatically, ever.

The reorder level is set from real usage:

- **Fast movers** (house blend, espresso blend, 12oz cups, lids): about 3 weeks of sales.
- **Slow movers** (equipment, decaf, hibiscus): about 6 weeks, or 2 units, whichever is larger.
- **Dairy alternatives**: 1 week, because shelf life is short.

## Weekly stock check

Every **Sunday morning** before roasting:

1. Open the low-stock list (`get_low_stock_items`).
2. For each item, check the supplier lead time and the last month's sales before deciding a quantity.
3. Write a **restock draft** per product: product code, current stock, requested quantity, reason.
4. Send the drafts to the operations manager for approval. Only then is a purchase order sent.

## How much to order

A simple rule that works for this shop:

```
requested quantity = (average weekly sales × (lead time in weeks + 2)) − stock on hand
```

Round up to the supplier's pack size. For a product with zero sales in the last month, order the
minimum pack and ask the manager whether to keep it at all. For new products, order one pack.

## Approval limits

- Drafts up to **5,000 EGP** per supplier: operations manager.
- Above 5,000 EGP, or any new supplier: owner.
- Nothing is ordered from a supplier without a purchase order number.

## Receiving goods

Only the inventory operator may change stock quantities, and only after counting the delivery against
the purchase order. Damaged cartons are photographed and noted on the delivery sheet before signing.
Stock is updated in the system the same day.

## Stock counts

A full count is done on the **last Thursday of the month**. Differences above 2% of a product's stock
are investigated (theft, breakage, unrecorded samples). Samples given to cafés must be recorded as
`samples`, not as a sale.

## Out of stock

If stock hits zero, the product is marked out of stock on the website and the café account manager
is told the expected date **only after the supplier confirms the shipment**. Never promise a date
from the lead time alone.

## What the assistant may do

It may read stock, compute the suggested quantity, and create a **draft** for a manager. It cannot
place an order, change stock, or mark an item as received.
