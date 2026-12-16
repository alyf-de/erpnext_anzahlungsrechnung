### ERPNext Anzahlungsrechnung

German advance invoices (Anzahlungsrechnungen) for ERPNext.

An **Advance Invoice** is a complete invoice with its own number series that is issued from a **Sales Order** before anything is delivered. It posts nothing to the ledger: the revenue is booked by the final **Sales Invoice**, which deducts the advance payments received.

### How it works

1. **Create** an Advance Invoice from a submitted Sales Order (_Create → Advance Invoice_). Bill either the order's items or a percentage of the order. A percentage becomes one line per tax rate. If the order has a payment schedule, the next open row is proposed. Together, the Advance Invoices of an order cannot exceed its net total.
2. **Send** it. The app ships the print format "Advance Invoice". With [eu_einvoice](https://github.com/alyf-de/eu_einvoice) installed, an e-invoice XML (type code 386) is validated and attached on submit.
3. **Record the payment** from the Advance Invoice (_Create → Payment Entry_). This is a normal **Payment Entry** against the Sales Order, linked to the Advance Invoice, so ERPNext counts it as an advance on the order. Use one Payment Entry per Advance Invoice: a transfer that pays two invoices is entered as two payments. Such a payment references no other Sales Order; Sales Invoices next to the order are fine. A payment above the outstanding amount gets a warning: the final invoice states the whole payment as received on the Advance Invoice, with VAT at its rates, so a surplus that belongs elsewhere is better entered as a separate Payment Entry. The payment term of an Advance Invoice cannot grant an early-payment discount, and the discount of the order is not applied to these payments: the final invoice deducts what was received, with the VAT in it, so a discount belongs on the final invoice. With the [banking](https://github.com/alyf-de/banking) app installed, open Advance Invoices are offered as matches in the Bank Reconciliation Tool.
4. **Issue the final invoice** as a normal Sales Invoice from the order. ERPNext's _Advances_ table deducts the payments received. Unpaid Advance Invoices are not deducted; the invoice warns about them.
5. **Cancel** an Advance Invoice with a cancellation invoice (_Create → Cancellation Invoice_). A paid one can be cancelled too: the payment stays an advance on the order and is settled in accounting, by a refund or as a deduction on the final invoice, which then lists it as a plain payment. A new Advance Invoice issued in its place does not take over the payment. Once a final invoice has deducted the payment, the Advance Invoice can no longer be cancelled.

Statuses: an Advance Invoice is "Unpaid", "Partly Paid", "Overdue" or "Paid", "Return Issued" once it has a cancellation invoice (which itself has the status "Return"). An invoice with an outstanding amount becomes "Closed" while its Sales Order is fully billed; _Close_ on the form does the same for one that will not be paid although the order is not fully billed, and _Re-open_ undoes it.

The **Sales Order** shows the amount billed in advance (_Advance Invoiced_: the grand totals of its Advance Invoices without those cancelled). Optionally the Sales Order list gets a column with a bar for the share of the order total, see the settings below.

The final invoice states each deducted payment with the VAT contained in it, as German VAT law requires:

- on paper, with the print format "Sales Invoice with Advance Payments" (not set as default; choose it for **Sales Invoice** if you want it). It is a working template: a site with its own Sales Invoice print format must adapt that format itself and copy the ADVANCES block, because the statement is required;
- in the e-invoice, as prepaid amount plus a note with the same rows.

### Setup

Install the app, then open **Advance Invoice Settings**:

| Setting | Meaning |
|---|---|
| _Default Percentage_ | Prefills the dialog for the first Advance Invoice of an order. Not used when the payment terms of the order split the amount: then each row of the payment schedule sets the percentage. |
| _Item Name_, _Description_, _UOM_ | Text and unit of the line of a percentage invoice. Both texts take the placeholders `{percentage}`, `{sales_order}`, `{order_date}` and `{po_no}`. For orders in another language, add a **Translation** of the text that keeps the placeholders unchanged. |
| _Credit Days_ | Due date when neither the order's payment schedule nor its payment terms give one. |
| _Book VAT on Advance Payments_ | See below. Off by default. |
| _Show Advance Invoiced in Sales Order List_ | Adds a column to the **Sales Order** list with a bar showing the share of the order total billed in advance. Off by default. |

Installing the app sets two defaults of **Sales Invoice** for the whole site: advances are allocated automatically, and only payments allocated to the order are fetched. Without them a final invoice does not deduct the advances by itself.

The number series (default `ARE-.YYYY.-.#####`) is managed in **Document Naming Settings**. Permissions follow the **Sales Invoice**: Accounts User and Accounts Manager.

### VAT on advance payments

VAT on an advance is due when the money is received, not when the final invoice is issued. ERPNext books an advance payment gross on the customer and knows no VAT for it.

With _Book VAT on Advance Payments_ switched on, the app posts two kinds of **Journal Entry**:

- when a payment linked to an Advance Invoice is submitted: customer account of the payment to the VAT accounts of the Advance Invoice, for the VAT contained in the payment;
- when a Sales Invoice (or a refund) consumes the payment: the reverse, pro rata, dated like that invoice.

Between payment and final invoice the customer then carries the net advance, and the VAT is in the period of the payment. The amounts come from the same calculation as the print and the e-invoice. The booking follows the payment: if its Advance Invoice was cancelled, the VAT stays booked until the payment is deducted or cancelled. A refund through a separate outgoing payment does not release it and needs a manual Journal Entry.

Recommended **Company** settings: _Book Advance Payments in Separate Party Account_ (the net advance then sits on a liability account) and _Reconciliation Takes Effect On_ = "Oldest Of Invoice Or Advance".

Leave the setting off if your books and VAT return are kept outside ERPNext, for example in DATEV: the advance is booked there, and booking it twice would report the VAT twice.

Good to know:

- Only payments submitted while the setting is on are booked. Switching it on later does not touch earlier payments.
- A payment against an order without an Advance Invoice is not booked.
- If the release would be dated into a frozen or closed period, ERPNext refuses it together with the allocation that triggered it.
- After a credit note against the final invoice the VAT stays released until the payment is unreconciled from that invoice.

### Installation

You can install this app using the [bench](https://github.com/frappe/bench) CLI:

```bash
cd $PATH_TO_YOUR_BENCH
bench get-app $URL_OF_THIS_REPO --branch version-16
bench install-app erpnext_anzahlungsrechnung
```

Optional apps: [eu_einvoice](https://github.com/alyf-de/eu_einvoice) for the e-invoice, [banking](https://github.com/alyf-de/banking) for matching bank transactions.

### Contributing

This app uses `pre-commit` for code formatting and linting. Please [install pre-commit](https://pre-commit.com/#installation) and enable it for this repository:

```bash
cd apps/erpnext_anzahlungsrechnung
pre-commit install
```

Pre-commit is configured to use the following tools for checking and formatting your code:

- ruff
- eslint
- prettier
- pyupgrade

Run the tests on a test site:

```bash
bench --site $TEST_SITE run-tests --app erpnext_anzahlungsrechnung
```

### License

mit
