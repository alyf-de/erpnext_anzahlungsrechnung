---
title: Advance Invoices
order: 0
roles: [Accounts Manager, Accounts User, System Manager]
sources: [erpnext_anzahlungsrechnung/erpnext_anzahlungsrechnung/doctype/advance_invoice/, erpnext_anzahlungsrechnung/hooks.py]
source_rev: 02f50fd
---

German advance invoices (Anzahlungsrechnungen) for ERPNext.

An **Advance Invoice** is a complete invoice with its own number series. You issue it from a **Sales Order** before anything is delivered. It posts nothing to the ledger: the payment is booked as a normal advance on the order, and the final **Sales Invoice** books the revenue and deducts the advance payments received.

## The process

1. **Create** the **Advance Invoice** from a submitted **Sales Order**, for the order's items or for a percentage of the order.
2. **Send** it to the customer, printed or as an e-invoice.
3. **Record the payment** from the **Advance Invoice** as a **Payment Entry**.
4. **Issue the final invoice** as a normal **Sales Invoice** from the order. It deducts the payments received.
5. **Cancel** an **Advance Invoice**, if needed, with a cancellation invoice.

## Guides

- [Setup](setup.md)
- [Creating an Advance Invoice](advance-invoice.md)
- [Recording the Payment](payment.md)
- [Final Invoice](final-invoice.md)
- [Cancelling an Advance Invoice](cancellation.md)
- [VAT on Advance Payments](vat-on-advance-payments.md)
