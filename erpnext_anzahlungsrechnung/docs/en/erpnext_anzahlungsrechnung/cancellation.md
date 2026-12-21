---
title: Cancelling an Advance Invoice
order: 50
roles: [Accounts Manager, Accounts User]
sources: [erpnext_anzahlungsrechnung/erpnext_anzahlungsrechnung/doctype/advance_invoice/]
source_rev: 02f50fd
---

A submitted **Advance Invoice** is cancelled with a cancellation invoice.

Accounts Managers also see the standard _Cancel_ on an unpaid **Advance Invoice**. Use it only for one that was never sent; once the customer has it, issue a cancellation invoice. Deleting a cancelled **Advance Invoice** frees its number only if it was the last one; otherwise a gap stays.

## Create the cancellation invoice

1. Open the submitted **Advance Invoice**.
2. Click _Create → Cancellation Invoice_. A draft opens that mirrors the **Advance Invoice** with negative quantities.
3. Submit it.

The cancellation invoice cancels the **Advance Invoice** in full. An **Advance Invoice** can have only one. Afterwards the **Advance Invoice** has the status "Return Issued", the cancellation invoice the status "Return".

## Cancelling a paid Advance Invoice

A paid **Advance Invoice** can be cancelled too. The form asks you to confirm, because the cancellation invoice does not refund the payment.

The payment stays an advance on the **Sales Order** and is settled in accounting: by a refund, or as a deduction on the final invoice, which then lists it as a plain payment. A new **Advance Invoice** issued in its place does not take over the payment.

## When it is no longer possible

Once a final invoice has deducted the payment, the **Advance Invoice** can no longer be cancelled.
