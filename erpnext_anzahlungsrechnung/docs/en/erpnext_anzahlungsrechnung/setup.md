---
title: Setup
order: 10
roles: [System Manager, Accounts Manager]
sources: [erpnext_anzahlungsrechnung/erpnext_anzahlungsrechnung/doctype/advance_invoice_settings/, erpnext_anzahlungsrechnung/custom_fields.py, erpnext_anzahlungsrechnung/property_setters.py, erpnext_anzahlungsrechnung/advance_invoice/print_format.py, erpnext_anzahlungsrechnung/advance_invoice/einvoice.py]
source_rev: 02f50fd
---

After installing the app, open **Advance Invoice Settings**. System Manager and Accounts Manager can change them.

## Advance Invoice Settings

| Setting | Meaning |
|---|---|
| _Default Percentage_ | Prefills the dialog for the first **Advance Invoice** of an order. Not used when the payment terms of the order split the amount: then each row of the payment schedule sets the percentage. |
| _Item Name_, _Description_, _UOM_ | Text and unit of the line of a percentage invoice. Leave _Item Name_ empty for "Advance Payment", and _Description_ empty for a default text, both in the language of the **Sales Order**. Both texts take the placeholders `{percentage}`, `{sales_order}`, `{order_date}` and `{po_no}`. For orders in another language, add a **Translation** of the text that keeps the placeholders unchanged. |
| _Credit Days_ | Due date (posting date plus these days, default 8) when neither the order's payment schedule nor its payment terms give one. |
| _Book VAT on Advance Payments_ | Books the VAT of a payment when it is received. Off by default. See [VAT on Advance Payments](vat-on-advance-payments.md). |
| _Booking Method_ | How the VAT of a payment is booked: "Customer Account" (default) or "Clearing Account". |
| _Accounts for Advances_ | For the method "Clearing Account": advances received account and clearing account per tax account. |
| _Show Advance Invoiced in Sales Order List_ | In the **Sales Order** list, ERPNext's bar in the column _% Amount Billed_ (green: billed by final invoices) gets a lighter extension: it shows how far the amount invoiced in advance reaches beyond what final invoices have billed. Shown only where that column is shown; takes effect when the page is reloaded. Off by default. |
| _Hide ERPNext's Payment Buttons on the Sales Order_ | On by default: the **Sales Order** form hides ERPNext's _Create → Payment_ and _Create → Payment Request_, which propose the order's outstanding amount, not that of the **Advance Invoice**. Payments for an order are created from its **Advance Invoice**. |

## Sales Invoice defaults

Installing the app sets two defaults of **Sales Invoice** for the whole site: advances are allocated automatically (_Allocate Advances Automatically (FIFO)_, `allocate_advances_automatically`), and only payments allocated to the order are fetched (_Only Include Allocated Payments_, `only_include_allocated_payments`). Without them a final invoice does not deduct the advances by itself.

## Number series and permissions

The number series of the **Advance Invoice** (default `ARE-.YYYY.-.#####`) is managed in **Document Naming Settings**.

Permissions on the **Advance Invoice** follow the **Sales Invoice**: Accounts User and Accounts Manager.

## Print formats

The app ships two print formats:

- "Advance Invoice": the default print format of the **Advance Invoice**.
- "Sales Invoice with Advance Payments": for the final invoice. It states each deducted payment with the VAT contained in it, as German VAT law requires. It is not set as default; choose it for **Sales Invoice** if you want it.

"Sales Invoice with Advance Payments" is a working template. If your site uses its own **Sales Invoice** print format, adapt that format yourself and copy the ADVANCES block from the app's format, because the statement is required.

## E-invoice

With [eu_einvoice](https://github.com/alyf-de/eu_einvoice) installed and an e-invoice profile on the **Advance Invoice**, it is checked as an e-invoice (type code 386) on save and submit as **E Invoice Settings** specify, and a submitted one offers _Download eInvoice_ in its menu. The profile is taken from the customer into the field _E Invoice Profile_ of the **Advance Invoice** and can be chosen there on the draft. Without a profile there is no XML, no check and no _Download eInvoice_.

The XML is attached on submit only for the profile "XRECHNUNG" with _Auto-attach XML File_ switched on (off by default). It goes into the field named in _Attach Field for XML File_ if the **Advance Invoice** has a custom Attach field of that name, otherwise it becomes a general attachment.

On the final invoice, eu_einvoice writes the deducted payments as prepaid amount plus a note, see [Final Invoice](final-invoice.md).

## Bank reconciliation

With the [banking](https://github.com/alyf-de/banking) app installed, open **Advance Invoices** can be matched with deposits in its **Bank Reconciliation Tool Beta**: tick _Advance Invoice_ in the match filters, or add it to _Voucher Matching Defaults_ in **Banking Settings** to have it ticked by default. See [Recording the Payment](payment.md).
