---
title: VAT on Advance Payments
order: 60
roles: [Accounts Manager, Accounts User, System Manager]
sources: [erpnext_anzahlungsrechnung/advance_invoice/accounting.py, erpnext_anzahlungsrechnung/erpnext_anzahlungsrechnung/doctype/advance_invoice_settings/, erpnext_anzahlungsrechnung/erpnext_anzahlungsrechnung/doctype/advance_invoice_account/]
source_rev: 740ce71
---

Optionally, the app books the VAT contained in a payment for an **Advance Invoice** as of the payment date, and releases it when a final invoice deducts the payment. Without it, ERPNext books the payment gross on the customer.

Use this only if the VAT on advance payments is to show in ERPNext's general ledger.

## Switch it on

1. In **Advance Invoice Settings**, tick _Book VAT on Advance Payments_.
2. Choose the _Booking Method_.
3. For "Customer Account", the **Company** settings _Book Advance Payments in Separate Party Account_ and _Reconciliation Takes Effect On_ = "Oldest Of Invoice Or Advance" are recommended.
4. For "Clearing Account", fill _Accounts for Advances_ with one row per tax account used on **Advance Invoices**. A payment whose tax account is missing there cannot be submitted.

This applies to payments submitted from then on. VAT already booked is released even after you switch it off.

## What gets booked

When the payment is submitted, a **Journal Entry** dated like the payment books its VAT. Each **Sales Invoice** or refund that deducts the payment gets a release reversing this entry for the amount deducted, dated like that document but not before the payment. The VAT is the **Advance Invoice**'s VAT in proportion to the amount.

Example: an **Advance Invoice** of 3,000 plus 19 % VAT, paid in full with 3,570.

"Customer Account": the customer's account then shows the net advance of 3,000.

| Account | Debit | Credit |
|---|---|---|
| Customer account of the payment | 570 | |
| VAT account of the **Advance Invoice** | | 570 |

"Clearing Account": the customer's account keeps the 3,570.

| Account | Debit | Credit |
|---|---|---|
| _Clearing Account_ | 3,570 | |
| _Tax Account_ | | 570 |
| _Advances Received Account_ | | 3,000 |

A final invoice that deducts 1,190 releases a third of each line, e.g. 190 VAT.

## Final invoice, refund, cancellation

- Cancelling the final invoice, or unreconciling the payment from it, cancels its release. A credit note does not; to book the VAT again, unreconcile the payment from the final invoice.
- A refund releases the VAT once it is reconciled against the payment in **Payment Reconciliation**.
- Cancelling the payment cancels its VAT entries.
- If the **Advance Invoice** gets a cancellation invoice, the VAT on its payment stays booked. The final invoice lists that payment without VAT but still releases the VAT.

## Changing the method or the accounts

A new _Booking Method_ applies to payments submitted from then on; booked VAT is released the way it was booked. A "Clearing Account" release uses _Accounts for Advances_ as it is at that time. If you change an account there, open advances are released on the new account, and the old one keeps their balance. If a row is removed while payments booked with it are not fully deducted, invoices deducting them cannot be submitted.

## Good to know

- A payment without a link to an **Advance Invoice**, or for one without VAT, books nothing.
- In another currency, the VAT is converted at the payment's exchange rate, with both methods.
- Only with "Clearing Account": if an _Advances Received Account_ is of type "Receivable", as in ERPNext's SKR04, the payment of a customer whose receivable account is in another currency cannot be submitted.
- If one payment is deducted in several parts, a cent can remain on the accounts.
