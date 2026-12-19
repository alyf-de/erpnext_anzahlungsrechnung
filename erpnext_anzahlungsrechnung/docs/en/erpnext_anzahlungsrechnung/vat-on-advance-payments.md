---
title: VAT on Advance Payments
order: 60
roles: [Accounts Manager, Accounts User, System Manager]
sources: [erpnext_anzahlungsrechnung/advance_invoice/accounting.py, erpnext_anzahlungsrechnung/erpnext_anzahlungsrechnung/doctype/advance_invoice_settings/, erpnext_anzahlungsrechnung/erpnext_anzahlungsrechnung/doctype/advance_invoice_account/]
source_rev: 02f50fd
---

VAT on an advance is due when the money is received, not when the final invoice is issued. By default ERPNext books an advance payment gross on the customer, without VAT.

The app can book this VAT for you. Switch on _Book VAT on Advance Payments_ in **Advance Invoice Settings**. It is off by default.

Leave the setting off if your books and VAT return are kept outside ERPNext, for example in DATEV: the advance is booked there, and booking it twice would report the VAT twice.

## What gets booked

With the setting on, the app posts two kinds of **Journal Entry**:

- when a payment linked to an **Advance Invoice** is submitted: a receipt entry for the VAT contained in the payment, by the _Booking Method_;
- when a **Sales Invoice** (or a refund) consumes the payment: the receipt entry the other way round for the amount deducted, dated like that invoice but not before the payment.

## Booking methods

Example: an **Advance Invoice** of 3,000 plus 19 % VAT, paid in full with 3,570.

| _Booking Method_ | Receipt entry | Between payment and final invoice |
|---|---|---|
| "Customer Account" | customer account of the payment 570 to VAT 570 | The customer carries the net advance of 3,000. |
| "Clearing Account" | clearing account 3,570 to VAT 570 and advance account 3,000 | The customer keeps the gross credit of 3,570; the advance account shows the net advance, the clearing account offsets the two. |

### Customer Account

Recommended **Company** settings for this method:

- _Book Advance Payments in Separate Party Account_: the net advance then sits on a liability account.
- _Reconciliation Takes Effect On_ = "Oldest Of Invoice Or Advance".

### Clearing Account

"Clearing Account" is DATEV's variant 2a (in SKR04: clearing account 1495, advance accounts 3272 for 19 % and 3260 for 7 %).

It needs a row in the table _Accounts for Advances_ for every tax account used on **Advance Invoices**:

| Column | Meaning |
|---|---|
| _Company_ | The company of the row. |
| _Tax Account_ | The tax account of the **Advance Invoice**. |
| _Advances Received Account_ | Advances received at this tax rate, net. |
| _Clearing Account_ | Debited with the gross amount received. |

A payment whose tax account is missing there cannot be submitted.

If an advance account has the account type "Receivable", as in ERPNext's SKR04, its line carries the customer. Accounts Receivable then lists the net advance as an open item of its own under the customer and, once it is released, a second, opposite one. The two cancel out but stay listed.

Amounts are booked in company currency. For a customer with a receivable account in another currency, ERPNext refuses a line on a "Receivable" advance account, so the payment cannot be submitted.

## Release

In both methods the VAT is in the period of the payment. Each release books the VAT that the final invoice states for the payment, on paper and in the e-invoice. The receipt is calculated the same way for the whole payment. Exception: for a payment whose **Advance Invoice** got a cancellation invoice, the final invoice lists a plain payment without VAT, but the release still books the VAT received with it.

If several invoices, or several rows of one invoice, consume one payment, the releases can differ from the receipt by a cent. That cent stays on the VAT account and, with "Customer Account", on the customer account; with "Clearing Account", on the advance account and possibly the clearing account.

The booking follows the payment: if its **Advance Invoice** was cancelled, the VAT stays booked until the payment is deducted or cancelled. A refund releases it once the outgoing payment is reconciled against this payment in **Payment Reconciliation**; an outgoing payment left unreconciled releases nothing and needs a manual **Journal Entry**.

## Changing the method or the accounts

Changing the method affects payments submitted from then on. An advance that is already booked is released by the method it was booked with.

A "Clearing Account" release takes its accounts from the current _Accounts for Advances_ table. Changing the table while advances are open moves their release to the new accounts. A removed row blocks submitting a **Sales Invoice** that consumes the payment until it is restored. It also blocks cancelling or unreconciling such an invoice while another voucher still consumes the same payment; the only consumer can be cancelled or unreconciled, and its release is cancelled.

## Good to know

- Only payments submitted while the setting is on are booked. Switching it on later does not touch earlier payments.
- A payment against an order without an **Advance Invoice** is not booked.
- If the release would be dated into a frozen or closed period, ERPNext refuses it together with the allocation that triggered it.
- After a credit note against the final invoice the VAT stays released until the payment is unreconciled from that invoice.
