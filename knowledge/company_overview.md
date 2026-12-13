# Nile Bean: Company Overview

**Document:** company_overview.md · **Version:** 3.0 · **Owner:** Operations

## Who we are

Nile Bean (محمصة بن النيل) is a coffee roastery and café-supply company based in Cairo, Egypt. We roast
in 12 kg batches three mornings a week, and we sell three things:

1. **Roasted coffee** — house blend, espresso blend, single origins, decaf, cold brew concentrate.
2. **Café packaging** — paper cups, lids, sleeves, kraft cups, bags and trays.
3. **The rest of the bar** — syrups, plant milks, tea, cleaning products, filters and small equipment.

Customers are cafés (about 28% of orders), wholesale distributors and hotels (about 6%), and retail
customers who order online, on WhatsApp or by phone (about 66%).

## Opening hours and contact

- Roastery and pickup counter: Sunday to Thursday, 9:00–18:00. Saturday 10:00–15:00. Closed Friday.
- Orders on WhatsApp are answered during opening hours; messages after 18:00 are answered the next
  working morning.
- Wholesale line: wholesale@nilebean.example.com. Retail support: help@nilebean.example.com.
- Pickup address: 14 El Merghany St, Heliopolis, Cairo.

## How we sell

Four channels are recorded on every order: `online` (the website), `whatsapp`, `phone` and `walk_in`
(the counter). WhatsApp is the busiest channel for cafés because it is how they already work, which is
why every order must be written down in one place instead of staying in a chat thread.

## Money and tax

- All prices are in Egyptian pounds (EGP) and **include 14% VAT**. The invoice shows the VAT part
  separately.
- Prices on the shelf and on the website are retail prices. Cafés and wholesale accounts get the
  contract price (see pricing_and_discounts.md).
- Minimum order: 250 EGP retail, 2,500 EGP for a wholesale account.

## What this assistant can and cannot do

In this project build, it can search the policy documents, perform calculations, and read files explicitly
placed in the `data/` directory. It is **not connected to a live SQL Server, ERP, CRM, inventory,
order-management, customer-record, payment, or carrier system**. Any stock, sales, order, or customer
figures must be supplied by the user or included in an approved input file. It **cannot** take money,
place a supplier order, change stock levels, issue a refund, contact suppliers, or message a customer.
Anything that changes money or stock needs an authorized person: the assistant prepares a draft only.

## A note about the demo data

The shop data in this project is synthetic: invented customers, invented orders, ending on
1 December 2026. The policies are realistic but they are a demo, not a legal document.
