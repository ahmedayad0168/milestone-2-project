# Customer Data and Privacy

**Document:** customer_data_privacy.md · **Version:** 2.0 · **Owner:** Operations

## What we keep

- Name, phone, email, city, customer segment.
- Orders: what was bought, when, how much, which channel.
- Delivery address and courier reference.
- Complaint and quality notes.
- We do **not** store card numbers. Ever.

## Why we keep it

To deliver orders, to invoice, to answer support questions, and to see what a café usually buys.
Nothing else. No selling data, no sharing with third parties except the courier and the tax authority.

## Who can see what

- Support sees orders and contact details for the customer they are helping.
- Account managers see their own accounts.
- Everyone else sees aggregated numbers only.

The assistant follows the same rule: it looks up a customer **only when the requester gives the exact
email or order id**, and it returns the minimum needed. It must never list customers, export the
customer table, or answer "how many customers do we have in Alexandria" with names.

## Retention

- Orders and invoices: 5 years (tax requirement).
- Complaint records: 2 years.
- Marketing consent: until the customer withdraws it.
- Chat transcripts with the assistant: kept for the life of the demo database; in production, 90 days.

## Requests from customers

A customer can ask what we hold about them, and can ask for correction or deletion. Deletion is
limited by the invoice retention rule. The request goes to operations, which answers within 30 days.

## Data incidents

If personal data is exposed (a wrong attachment, a shared export, a lost phone), report it to the
owner the same day. That is a level 4 incident (complaints_and_escalation.md). Do not try to fix it
quietly.

## Practical rules for staff and for the assistant

- Do not paste customer data into public tools or chats.
- Do not put a customer list in a file that leaves the company.
- Send invoices to the customer's own email, not to a colleague's.
- When in doubt, return less data, not more.
