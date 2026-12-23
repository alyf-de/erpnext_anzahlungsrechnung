---
title: VAT on Advance Payments
order: 60
roles: [Accounts Manager, Accounts User, System Manager]
sources: [erpnext_anzahlungsrechnung/advance_invoice/accounting.py, erpnext_anzahlungsrechnung/erpnext_anzahlungsrechnung/doctype/advance_invoice_settings/, erpnext_anzahlungsrechnung/erpnext_anzahlungsrechnung/doctype/advance_invoice_account/]
source_rev: c24bd24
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

### Example with two VAT rates

A **Sales Order** has 1,000 net at 19 % VAT and 1,000 net at 7 %, 2,260 gross. An **Advance Invoice** for 50 % (1,130) is paid in full. The final invoice then bills the whole order, and the customer pays the remaining 1,130.

Each column header names the side of the account, debit (Dr) or credit (Cr); a negative amount is booked on the opposite side. Rows starting with "→ App" are the app's automatic entries, all others are ERPNext's. If _Book VAT on Advance Payments_ is off when the payment is submitted, only ERPNext's rows remain, with the same totals. "Customer" is the customer account of the payment, "VAT" the VAT account of the **Advance Invoice** for each rate.

"Customer Account": after the advance payment, the customer's account shows the net advance of 1,000.

| Step | Customer (Dr) | Bank (Dr) | Revenue (Cr) | VAT 19 % (Cr) | VAT 7 % (Cr) |
|---|---:|---:|---:|---:|---:|
| 1. **Advance Invoice**: books nothing | | | | | |
| 2. Advance payment | -1,130 | 1,130 | | | |
| → App books the VAT | 130 | | | 95 | 35 |
| 3. Final invoice | 2,260 | | 2,000 | 190 | 70 |
| → App releases the VAT | -130 | | | -95 | -35 |
| 4. Final payment | -1,130 | 1,130 | | | |
| **Total** | **0** | **2,260** | **2,000** | **190** | **70** |

"Clearing Account": the customer's account keeps the gross advance of 1,130. The app books VAT and net advance against the _Clearing Account_, the net advance to the _Advances Received Account_ of each _Tax Account_.

| Step | Customer (Dr) | Bank (Dr) | Clearing (Dr) | Revenue (Cr) | VAT 19 % (Cr) | VAT 7 % (Cr) | Advances 19 % (Cr) | Advances 7 % (Cr) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1. **Advance Invoice**: books nothing | | | | | | | | |
| 2. Advance payment | -1,130 | 1,130 | | | | | | |
| → App books VAT and net advance | | | 1,130 | | 95 | 35 | 500 | 500 |
| 3. Final invoice | 2,260 | | | 2,000 | 190 | 70 | | |
| → App releases both | | | -1,130 | | -95 | -35 | -500 | -500 |
| 4. Final payment | -1,130 | 1,130 | | | | | | |
| **Total** | **0** | **2,260** | **0** | **2,000** | **190** | **70** | **0** | **0** |

The final invoice books the VAT of the whole order. The release takes back the VAT booked with the payment, so no VAT is counted twice. If the final invoice deducts only part of the payment, the release is proportional: for 226 of the 1,130, a fifth of each amount is released, e.g. 19 and 7 VAT.

With _Book Advance Payments in Separate Party Account_, the column "Customer" stands for two accounts: the advance payment and the app's amounts in this column are on the separate advance account, from which ERPNext moves the deducted amount to the receivable account.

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
