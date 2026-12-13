# Inventory and Purchasing SOP

**Consolidated demo policy**  
**Source documents:** `inventory_and_purchasing_sop.md` version 1.0 and `inventory_and_reorder_sop.md` version 2.8.  
**Related source:** `purchasing_and_suppliers.md` version 2.3.

This document consolidates the two previously overlapping inventory SOPs. Use this document as the single current inventory procedure. The archived v2.8 file in `docs/archived/` is retained for traceability and is not an active knowledge-base policy.

## Reorder trigger

A product should be reviewed for replenishment when its available stock is less than or equal to its configured reorder level. The reorder level is a planning threshold, not an automatic purchase instruction.

## Weekly stock check and quantity calculation

The operations team reviews stock every Sunday morning before roasting. For each low-stock product, review the actual supplier lead time and the last month's sales before deciding the order quantity.

For products with a sales history, calculate a draft quantity using:

```text
requested quantity = (average weekly sales × (lead time in weeks + 2)) − stock on hand
```

Do not allow a negative quantity. Round a positive quantity up to the supplier's confirmed pack size. If pack size is unknown, report the unrounded draft quantity and flag pack-size confirmation as pending.

For products with zero sales in the last month, do not infer normal demand. Ask the manager whether to keep the item and use the supplier's minimum pack only after it is confirmed. For a genuinely new product, the planning rule is one confirmed supplier pack.

## Lead time

Use a supplier-specific planning lead time from `purchasing_and_suppliers.md` when the supplier is known. If the supplier is not known, use 7 calendar days as a provisional planning assumption only. Supplier lead times are not delivery promises. Never communicate a delivery date without supplier confirmation.

## Purchase approval

Every replenishment request is a draft and requires approval before a purchase order is sent:

- Up to 5,000 EGP per supplier: operations manager approval.
- Above 5,000 EGP, or any new supplier: owner approval.
- An approved request becomes a purchase order and must have a PO number before it is sent.

The draft should include product ID, product name, current stock, reorder level, average sales, supplier, lead time, suggested quantity, estimated value when known, business reason, and request date. Do not claim an approval limit can be evaluated when unit price or total order value is unknown.

## Inventory updates and receiving

Only an authorized inventory operator may update on-hand stock, and only after counting and checking received goods against the purchase order. Record damaged cartons before signing the delivery sheet. An AI-generated recommendation must never place an order or change stock quantities.

## Out-of-stock and delivery promises

Flag shortages to the manager. Never promise a supplier delivery date from a planning lead time alone. Mark an item out of stock only through the authorized inventory process.

## What the assistant may do

The assistant may read supplied stock and sales figures, calculate a draft replenishment quantity using this formula, and prepare a manager-approval request. It cannot issue a purchase order, approve a purchase, contact a supplier, update stock, or mark goods as received.
