---
title: Final Invoice
order: 40
roles: [Accounts Manager, Accounts User]
sources: [erpnext_anzahlungsrechnung/advance_invoice/sales_invoice.py, erpnext_anzahlungsrechnung/advance_invoice/einvoice.py, erpnext_anzahlungsrechnung/erpnext_anzahlungsrechnung/print_format/sales_invoice_with_advance_payments/]
source_rev: 02f50fd
---

The final invoice is a normal **Sales Invoice** from the order. It books the revenue and deducts the advance payments received.

## Issue the final invoice

1. Open the **Sales Order** and create the **Sales Invoice** as usual.
2. ERPNext's _Advances_ table deducts the payments received. Each row shows the **Advance Invoice** its payment is linked to.
3. Save and submit the invoice.

The deduction works by itself because of the two **Sales Invoice** defaults the app sets, see [Setup](setup.md).

The payment terms of the final invoice are ERPNext's own. With _Automatically fetch Payment Terms from Order/Quotation_ in **Accounts Settings**, ERPNext applies all rows of the order's payment schedule again to the amount left after the advances. If the order splits its payment terms, set the terms of the final invoice on the draft.

## Warnings

- **Unpaid Advance Invoices** are not deducted, and of a partly paid one only the payments received. When you save the draft, the invoice lists every **Advance Invoice** of the order that is not fully paid, with its outstanding amount. These are closed once the **Sales Order** is fully billed. One without any payment can get a cancellation invoice instead.
- **Payment not deducted**: if a final invoice that deducted a payment was cancelled, ERPNext does not deduct that amount again on the next final invoice; only what is still allocated to the order is deducted. The invoice warns only if it deducts nothing of that payment, so after a cancelled partial final invoice check the deducted amount yourself.

## Statement of deducted payments

The final invoice states each deducted payment with the VAT contained in it, as German VAT law requires:

- on paper, with the print format "Sales Invoice with Advance Payments". It is not set as default; choose it for **Sales Invoice** if you want it. A site with its own **Sales Invoice** print format must adapt that format itself, see [Setup](setup.md);
- in the e-invoice, as prepaid amount plus a note with the same rows.

Each row shows the date the payment was received and the amount deducted on this invoice. For a payment on an **Advance Invoice** it also shows the **Advance Invoice** and the VAT contained in that amount. A payment whose **Advance Invoice** was cancelled is listed as a plain payment.

The print format also prints the _Tax Exemption Reason_ of the **Sales Invoice** when it is set.

## Partial final invoices

An order can be billed with several final invoices. Each one deducts the part of the payments allocated to it and states the VAT contained in that part. One payment can be deducted across several final invoices.
