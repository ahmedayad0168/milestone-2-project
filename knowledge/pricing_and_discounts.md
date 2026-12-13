# Pricing, Discounts and Margins

**Document:** pricing_and_discounts.md · **Version:** 3.1 · **Owner:** Commercial

## Price list

Every product has a **list price** (retail) in the products table, in EGP, including 14% VAT. There is
one list price per product; nothing is negotiated per customer without a contract.

## Customer segments and their price

| Segment | Price | Notes |
|---|---|---|
| Retail | list price | occasional promo price, up to 10% off |
| Café | 12% below list | automatic for café accounts |
| Wholesale / distributor | 18% below list | contract, minimum 2,500 EGP per order |

A café that orders more than 60 kg of coffee a month can move to wholesale pricing after the owner
approves it. Until then, the segment on the customer record decides the price.

## Promotions

- Retail promos are capped at **10% off list** and must have a start and end date.
- Bundle offers (for example a bean + filter bundle) must keep the blended margin above 30%.
- No promo on equipment. Equipment discounts need the owner.
- A promo is recorded on the order line, not by changing the list price.

## Margin rules

The shop's target gross margin is **32%** overall.

- Coffee: 33–36% margin is normal; below 28% needs the commercial manager.
- Packaging: 25–30%; these are volume products.
- Equipment: 20–25%, but the margin is in the service, not the box.
- Cleaning and accessories: 35–40%.

If a price change would take a product below **20% margin**, it needs the owner's approval, even for
a single order.

## Rounding

Prices are rounded to the nearest 5 EGP on the shelf and to 0.5 EGP on invoices. The database keeps
two decimals.

## Free goods

Samples for cafés: up to 2 kg of coffee per café per quarter, recorded as samples. Free packaging
samples: one pack per new café account. Anything more needs the commercial manager.

## Discounts the assistant may discuss

It may quote the list price, explain the segment discount, and compute a margin. It may not promise
a discount, approve one, or change a price.
