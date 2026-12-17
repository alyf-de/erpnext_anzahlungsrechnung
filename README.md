### ERPNext Anzahlungsrechnung

German advance invoices (Anzahlungsrechnungen) for ERPNext.

An **Advance Invoice** is a complete invoice with its own number series that is issued from a **Sales Order** before anything is delivered. It posts nothing to the ledger: the revenue is booked by the final **Sales Invoice**, which deducts the advance payments received.

### How it works

1. **Create** an Advance Invoice from a submitted Sales Order (_Create → Advance Invoice_). Bill either the order's items or a percentage of the order. A percentage becomes one line per tax rate. Company, customer, currency, price list and prices come from the order: lines can be reduced or removed to bill a part of it, not added or repriced from a price list. If the order has a payment schedule, the next open row is proposed. Together, the Advance Invoices of an order cannot exceed its net total. The expected delivery or service date and period come from the **Sales Order** (_Delivery Date_, and _From Date_ and _To Date_ in its _Auto Repeat_ section) and can be changed on the draft in the section _Expected Delivery or Service_. The print shows the period if there is one, otherwise the date; the e-invoice carries both. Without either, the print says that the date is not yet agreed.
2. **Send** it. The app ships the print format "Advance Invoice". With [eu_einvoice](https://github.com/alyf-de/eu_einvoice) installed, an e-invoice XML (type code 386) is validated and attached on submit. If **E Invoice Settings** name an _Attach Field for XML File_, add a custom Attach field with the same field name to the Advance Invoice to get the XML there as well.
3. **Record the payment** from the Advance Invoice (_Create → Payment Entry_). This is a normal **Payment Entry** against the Sales Order, linked to the Advance Invoice, so ERPNext counts it as an advance on the order. Use one Payment Entry per Advance Invoice: a transfer that pays two invoices is entered as two payments. Besides the order, such a payment can only reference Sales Invoices that bill the same order; other documents are paid with a separate Payment Entry. A payment above the outstanding amount gets a warning: the final invoice states the whole payment as received on the Advance Invoice, with VAT at its rates, so a surplus that belongs elsewhere is better entered as a separate Payment Entry. The payment term of an Advance Invoice cannot grant an early-payment discount, and the discount of the order is not applied to these payments: the final invoice deducts what was received, with the VAT in it, so a discount belongs on the final invoice. With the [banking](https://github.com/alyf-de/banking) app installed, open Advance Invoices are offered as matches in the Bank Reconciliation Tool.
4. **Issue the final invoice** as a normal Sales Invoice from the order. ERPNext's _Advances_ table deducts the payments received. Unpaid Advance Invoices are not deducted; the invoice warns about them.
5. **Cancel** an Advance Invoice with a cancellation invoice (_Create → Cancellation Invoice_). A paid one can be cancelled too: the payment stays an advance on the order and is settled in accounting, by a refund or as a deduction on the final invoice, which then lists it as a plain payment. A new Advance Invoice issued in its place does not take over the payment. Once a final invoice has deducted the payment, the Advance Invoice can no longer be cancelled.

Statuses: an Advance Invoice is "Unpaid", "Partly Paid", "Overdue" or "Paid", "Return Issued" once it has a cancellation invoice (which itself has the status "Return"). An invoice with an outstanding amount becomes "Closed" while its Sales Order is fully billed; _Close_ on the form does the same for one that will not be paid although the order is not fully billed, and _Re-open_ undoes it.

The **Sales Order** shows the amount billed in advance (_Advance Invoiced_: the grand totals of its Advance Invoices without those cancelled). Optionally the bar of the column _% Amount Billed_ in the Sales Order list also shows the advance, see the settings below.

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
| _Booking Method_ | How the VAT of a payment is booked: "Customer Account" (default) or "Clearing Account". See below. |
| _Accounts_ | For the method "Clearing Account": advance account and clearing account per tax account. |
| _Show Advance Invoiced in Sales Order List_ | In the **Sales Order** list, ERPNext's bar in the column _% Amount Billed_ (green: billed by final invoices) gets a lighter extension: it shows how far the amount invoiced in advance reaches beyond what final invoices have billed. Shown only where that column is shown; takes effect when the page is reloaded. Off by default. |
| _Show ERPNext's Payment Buttons on the Sales Order_ | Off by default: the **Sales Order** form then hides ERPNext's _Create → Payment_ and _Create → Payment Request_, which do not know the Advance Invoice. Payments for an order are created from its Advance Invoice. |

Installing the app sets two defaults of **Sales Invoice** for the whole site: advances are allocated automatically, and only payments allocated to the order are fetched. Without them a final invoice does not deduct the advances by itself.

The number series (default `ARE-.YYYY.-.#####`) is managed in **Document Naming Settings**. Permissions follow the **Sales Invoice**: Accounts User and Accounts Manager.

### VAT on advance payments

VAT on an advance is due when the money is received, not when the final invoice is issued. ERPNext books an advance payment gross on the customer and knows no VAT for it.

With _Book VAT on Advance Payments_ switched on, the app posts two kinds of **Journal Entry**:

- when a payment linked to an Advance Invoice is submitted: a receipt entry for the VAT contained in the payment, by the _Booking Method_;
- when a Sales Invoice (or a refund) consumes the payment: the receipt entry the other way round, pro rata, dated like that invoice.

Example: an Advance Invoice of 3,000 plus 19 % VAT, paid in full with 3,570.

| _Booking Method_ | Receipt entry | Between payment and final invoice |
|---|---|---|
| "Customer Account" | customer account of the payment 570 to VAT 570 | The customer carries the net advance of 3,000. |
| "Clearing Account" | clearing account 3,570 to VAT 570 and advance account 3,000 | The customer keeps the gross credit of 3,570; the advance account shows the net advance, the clearing account offsets the two. |

"Clearing Account" is DATEV's variant 2a (in SKR04: clearing account 1495, advance accounts 3272 for 19 % and 3260 for 7 %). It needs a row in _Accounts_ for every tax account used on Advance Invoices; a payment whose tax account is missing there cannot be submitted. If an advance account has the account type "Receivable", as in ERPNext's SKR04, its line carries the customer. Accounts Receivable then lists the net advance as an open item of its own under the customer and, once it is released, a second, opposite one; the two cancel out but stay listed. Amounts are booked in company currency; for a customer with a receivable account in another currency, ERPNext refuses a line on a "Receivable" advance account, so the payment cannot be submitted.

Changing the method affects payments submitted from then on. An advance that is already booked is released by the method it was booked with, but a "Clearing Account" release takes its accounts from the current _Accounts_ table: changing the table while advances are open moves their release to the new accounts, and a removed row blocks submitting, cancelling or unreconciling the Sales Invoice that consumes the payment until it is restored.

In both methods the VAT is in the period of the payment. Each release books the VAT that the final invoice states for the payment, on paper and in the e-invoice; the receipt is calculated the same way for the whole payment. If several invoices, or several rows of one invoice, consume one payment, the releases can differ from the receipt by a cent, which stays on the VAT account (with "Clearing Account" also on the advance and clearing accounts). The booking follows the payment: if its Advance Invoice was cancelled, the VAT stays booked until the payment is deducted or cancelled. A refund through a separate outgoing payment does not release it and needs a manual Journal Entry.

Recommended **Company** settings for the method "Customer Account": _Book Advance Payments in Separate Party Account_ (the net advance then sits on a liability account) and _Reconciliation Takes Effect On_ = "Oldest Of Invoice Or Advance".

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

### Upgrading from the Down Payment Invoice version

Earlier versions of this app billed advances with a **Down Payment Invoice**. This version removes that solution and does not convert existing documents. The old version stays available, unmaintained, on the branch `version-16-legacy`.

On `bench migrate` a patch removes the DocTypes **Down Payment Invoice**, **Down Payment Settings**, **Sales Invoice Down Payment** and **Company Down Payment Account**, the print format of the Down Payment Invoice and the old custom fields (e.g. _Invoice Type_ on **Sales Order** and **Sales Invoice**). Database tables, **Journal Entries**, **Payment Entries** and **Sales Invoices** are kept. The old **Sales Invoice** print format is kept too, but no longer lists down payments or the tax rate of an item: check the print formats you use for Sales Invoices.

On a site that holds submitted or cancelled Down Payment Invoices the migration stops and changes nothing. Either switch the app to `version-16-legacy` and migrate again, or move to this version:

1. Still on the old version, bill every **Sales Order** that has Down Payment Invoices with its final invoice. Journal Entries of an outstanding Down Payment Invoice are not reversed any more afterwards.
2. Keep the PDFs of the Down Payment Invoices; they can no longer be opened or printed afterwards.
3. Run `bench --site [site] set-config remove_down_payment_invoices 1` and migrate again.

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
