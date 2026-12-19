---
title: Recording the Payment
order: 30
roles: [Accounts Manager, Accounts User]
sources: [erpnext_anzahlungsrechnung/advance_invoice/payment_entry.py, erpnext_anzahlungsrechnung/erpnext_anzahlungsrechnung/doctype/advance_invoice/advance_invoice.js, erpnext_anzahlungsrechnung/public/js/sales_order_advance_invoice.js, erpnext_anzahlungsrechnung/advance_invoice/bank_reconciliation.py]
source_rev: 02f50fd
---

The payment of an **Advance Invoice** is a normal **Payment Entry** against the **Sales Order**, linked to the **Advance Invoice**. ERPNext counts it as an advance on the order, and the final invoice deducts it.

## Record the payment

1. Open the submitted **Advance Invoice**.
2. Click _Create → Payment Entry_. A **Payment Entry** against the **Sales Order** opens, with the **Advance Invoice** in its field _Advance Invoice_.
3. Check the amount and the date, then submit the payment.

The outstanding amount and the status of the **Advance Invoice** follow the payment.

## One payment per Advance Invoice

Use one **Payment Entry** per **Advance Invoice**. A transfer that pays two invoices is entered as two payments.

When the payment is saved, it may reference, besides the order, only **Sales Invoices** that bill the same order; anything else is refused. A later allocation in **Payment Reconciliation** is not checked, so reconcile a surplus only against invoices of the same order, and pay other documents with a separate **Payment Entry**.

## Overpayment

A payment above the outstanding amount gets a warning. The final invoice states the whole payment as received on the **Advance Invoice**, with VAT at its rates. A surplus that belongs elsewhere is better entered as a separate **Payment Entry**.

## No early-payment discount

The payment term of an **Advance Invoice** cannot grant an early-payment discount, and a payment created from the **Advance Invoice** (or by the bank reconciliation) does not take over the early-payment discount of the order. ERPNext's own _Create → Payment_ on the **Sales Order** (hidden by default) would deduct it. The final invoice deducts what was received, with the VAT in it, so a discount belongs on the final invoice.

## Bank reconciliation

With the [banking](https://github.com/alyf-de/banking) app installed, open **Advance Invoices** in the currency of the bank account are offered as matches in its **Bank Reconciliation Tool Beta** once the filter _Advance Invoice_ is ticked in the tool. To have it ticked by default, add it to _Voucher Matching Defaults_ in **Banking Settings**. **Advance Invoices** can only be matched with a deposit, and not together with other vouchers. Several **Advance Invoices** can be matched together.

## ERPNext's payment buttons on the Sales Order

By default the **Sales Order** form hides ERPNext's _Create → Payment_ and _Create → Payment Request_. They propose the order's outstanding amount, not that of the **Advance Invoice**. Create payments for an order from its **Advance Invoice**. A payment against the **Sales Order** without a link is a plain advance: the **Advance Invoice** stays unpaid, no VAT is booked for the payment, and the final invoice deducts it without stating any VAT. The link cannot be added after submitting; cancel and amend the payment instead.

**Payment Requests** currently do not work with **Advance Invoices**: a **Payment Request** for the **Sales Order** asks for the order's outstanding amount or for rows of its payment schedule, and a payment received through it, also through an online payment link, is not linked to an **Advance Invoice**.

To show the buttons, untick _Hide ERPNext's Payment Buttons on the Sales Order_ in **Advance Invoice Settings**.
