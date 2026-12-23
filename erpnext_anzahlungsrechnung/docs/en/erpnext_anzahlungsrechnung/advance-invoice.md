---
title: Creating an Advance Invoice
order: 20
roles: [Accounts Manager, Accounts User]
sources: [erpnext_anzahlungsrechnung/public/js/advance_invoice_dialog.js, erpnext_anzahlungsrechnung/public/js/sales_order_advance_invoice.js, erpnext_anzahlungsrechnung/public/js/sales_order_list.js, erpnext_anzahlungsrechnung/erpnext_anzahlungsrechnung/doctype/advance_invoice/]
source_rev: 02f50fd
---

An **Advance Invoice** bills a **Sales Order** before anything is delivered. It is a complete invoice with its own number series, but it posts nothing to the ledger.

## Create it from the Sales Order

1. Open a submitted **Sales Order**. It must not be "Closed", "Completed" or "On Hold", and not fully billed.
2. Click _Create → Advance Invoice_. The dialog _Create Advance Invoice_ shows the order total, the amount already invoiced in advance and the amount already received.
3. Under _Bill_, choose what to invoice:
   - _Percentage of Sales Order_: enter the _Percentage_ of the order's net total. The **Advance Invoice** gets one line per item tax template of the order, which usually means one line per tax rate.
   - _All Items_: the **Advance Invoice** gets the order's items.
4. Click _Create_. A draft **Advance Invoice** opens.
5. Check the draft, then save and submit it.

With _All Items_, fixed charges of the order (tax rows of type "Actual", for example freight) are taken over in full, even when lines are reduced or removed. With a percentage they are billed with the same share. Freight from a **Shipping Rule** based on net total or weight is recalculated from the remaining lines.

If the order has a discount on the grand total or a fixed discount amount, the dialog offers only _Percentage of Sales Order_.

The percentage is prefilled: if the order's payment schedule has several rows, the share up to the next row not yet covered by **Advance Invoices** is proposed. If all rows but the last are covered, nothing is proposed. Otherwise the first **Advance Invoice** of an order gets the _Default Percentage_ from **Advance Invoice Settings**.

You can also start from a new **Advance Invoice**: select the **Sales Order**, and the same dialog opens. Once the draft has lines, the _Sales Order_ field can no longer be changed.

## What comes from the order

Company, customer, currency, price list and prices come from the order. You can reduce or remove lines to bill a part of the order. You cannot add lines or reprice them from a price list.

To start over on a draft, click _Get Items from Sales Order_. This replaces the lines. Addresses, dates, taxes and payment terms are also taken from the **Sales Order** again.

The _Tax Exemption Reason_ of the **Sales Order** (a field of the app ERPNext Germany) is taken over and printed. It is not rebuilt from the lines: if you remove lines from the draft and it no longer applies, clear it.

## Due date and payment terms

An **Advance Invoice** has exactly one row in its payment schedule. Its due date is set by this rule:

1. If the order's payment schedule has a row not yet covered by **Advance Invoices** (all rows but the last, which belongs to the final invoice), its due date is used, but not before the posting date.
2. Otherwise, if the order's payment terms template has a single term without early-payment discount, that term is applied to the posting date of the **Advance Invoice**.
3. Otherwise, the due date is the posting date plus the _Credit Days_ from **Advance Invoice Settings**.

The payment term of an **Advance Invoice** cannot grant an early-payment discount. A payment terms template with several terms cannot be used either. Grant a discount on the final invoice, see [Recording the Payment](payment.md).

## Limits

- What final invoices have billed and the part of the order's **Advance Invoices** that no final invoice has deducted yet cannot exceed its net total together. A closed **Advance Invoice** counts only with what was paid on it.
- Company, customer and currency must match the **Sales Order**.
- The customer's receivable account must be in the currency of the **Advance Invoice**, so a **Sales Order** in a currency other than that of the customer's receivable account gets no **Advance Invoice**. To record a payment for such an order with ERPNext's own button, untick _Hide ERPNext's Payment Buttons on the Sales Order_ in **Advance Invoice Settings**.

## Expected delivery or service

The expected delivery or service date and period come from the **Sales Order**: _Delivery Date_, and _From Date_ and _To Date_ in its _Auto Repeat_ section. You can change them on the draft in the section _Expected Delivery or Service_.

The print shows the period if there is one, otherwise the date. The e-invoice carries both. Without either, the print says that the date is not yet agreed.

## Send it

Print the **Advance Invoice** with the print format "Advance Invoice". With eu_einvoice installed, a submitted **Advance Invoice** with an _E Invoice Profile_ (taken from the customer) also has an e-invoice: use _Download eInvoice_ in the menu. See [Setup](setup.md).

## Statuses

| Status | Meaning |
|---|---|
| "Unpaid", "Partly Paid", "Overdue", "Paid" | Follows the payments received and the due date. |
| "Return Issued" | The **Advance Invoice** has a cancellation invoice. The cancellation invoice itself has the status "Return". |
| "Closed" | An invoice with an outstanding amount whose **Sales Order** is fully billed, or one closed by hand. |

An invoice with an outstanding amount becomes "Closed" while its **Sales Order** is fully billed. If an invoice will not be paid although the order is not fully billed, click _Close_ on the form. _Re-open_ undoes it.

## On the Sales Order

The **Sales Order** shows the amount billed in advance in the field _Advance Invoiced_: the grand totals of its **Advance Invoices** without those cancelled.

Optionally, the bar of the column _% Amount Billed_ in the **Sales Order** list also shows the advance. Switch on _Show Advance Invoiced in Sales Order List_ in **Advance Invoice Settings**, see [Setup](setup.md).
