### ERPNext Anzahlungsrechnung

German advance invoices (Anzahlungsrechnungen) for ERPNext.

An **Advance Invoice** is a complete invoice with its own number series that is issued from a **Sales Order** before anything is delivered. It posts nothing to the ledger: the revenue is booked by the final **Sales Invoice**, which deducts the advance payments received.

### How it works

The payment of an **Advance Invoice** is a normal advance on the **Sales Order**.

1. **Create** an **Advance Invoice** from a submitted **Sales Order** (_Create → Advance Invoice_), for the order's items or a percentage of the order.
2. **Send** it, printed with the print format "Advance Invoice" or as an e-invoice. With [eu_einvoice](https://github.com/alyf-de/eu_einvoice) installed and an e-invoice profile on the **Advance Invoice** (taken from the customer), it is checked as an e-invoice (type code 386) on save and submit as **E Invoice Settings** specify, and a submitted one offers _Download eInvoice_. The XML is attached on submit only for the profile "XRECHNUNG" with _Auto-attach XML File_ switched on, into the field named in _Attach Field for XML File_ if the **Advance Invoice** has a custom Attach field of that name.
3. **Record the payment** from the **Advance Invoice** (_Create → Payment Entry_): a normal **Payment Entry** against the **Sales Order**, linked to the **Advance Invoice**.
4. **Issue the final invoice** as a normal **Sales Invoice** from the order. It deducts the payments received. With the print format "Sales Invoice with Advance Payments" it also states the VAT contained in them.
5. **Cancel** an **Advance Invoice**, if needed, with a cancellation invoice (_Create → Cancellation Invoice_).

Optionally, the app books the VAT on advance payments when they are received.

### Documentation

User documentation lives under [`erpnext_anzahlungsrechnung/docs/`](erpnext_anzahlungsrechnung/docs), in English and German. [Compendium](https://github.com/alyf-de/compendium) serves these files in Desk at `/desk/docs` when that app is installed.

You can also read the Markdown files in this repository:

| Page | English | German |
|---|---|---|
| Overview | [Advance Invoices](erpnext_anzahlungsrechnung/docs/en/erpnext_anzahlungsrechnung/index.md) | [Anzahlungsrechnungen](erpnext_anzahlungsrechnung/docs/de/erpnext_anzahlungsrechnung/index.md) |
| Setup | [Setup](erpnext_anzahlungsrechnung/docs/en/erpnext_anzahlungsrechnung/setup.md) | [Einrichtung](erpnext_anzahlungsrechnung/docs/de/erpnext_anzahlungsrechnung/setup.md) |
| Advance Invoice | [Creating an Advance Invoice](erpnext_anzahlungsrechnung/docs/en/erpnext_anzahlungsrechnung/advance-invoice.md) | [Anzahlungsrechnung erstellen](erpnext_anzahlungsrechnung/docs/de/erpnext_anzahlungsrechnung/advance-invoice.md) |
| Payment | [Recording the Payment](erpnext_anzahlungsrechnung/docs/en/erpnext_anzahlungsrechnung/payment.md) | [Zahlung erfassen](erpnext_anzahlungsrechnung/docs/de/erpnext_anzahlungsrechnung/payment.md) |
| Final invoice | [Final Invoice](erpnext_anzahlungsrechnung/docs/en/erpnext_anzahlungsrechnung/final-invoice.md) | [Schlussrechnung](erpnext_anzahlungsrechnung/docs/de/erpnext_anzahlungsrechnung/final-invoice.md) |
| Cancellation | [Cancelling an Advance Invoice](erpnext_anzahlungsrechnung/docs/en/erpnext_anzahlungsrechnung/cancellation.md) | [Anzahlungsrechnung stornieren](erpnext_anzahlungsrechnung/docs/de/erpnext_anzahlungsrechnung/cancellation.md) |
| VAT | [VAT on Advance Payments](erpnext_anzahlungsrechnung/docs/en/erpnext_anzahlungsrechnung/vat-on-advance-payments.md) | [Umsatzsteuer auf Anzahlungen](erpnext_anzahlungsrechnung/docs/de/erpnext_anzahlungsrechnung/vat-on-advance-payments.md) |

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

On a site that holds submitted or cancelled Down Payment Invoices the migration stops and changes nothing. Until you take one of the two ways, the site runs the new code on the old data: **Sales Orders** do not open, payments cannot be submitted and **Sales Invoices** for a **Sales Order** cannot be saved; take one right away. Either switch the app to `version-16-legacy` and migrate again, or move to this version:

1. Still on the old version, bill every **Sales Order** that has Down Payment Invoices with its final invoice. Journal Entries of an outstanding Down Payment Invoice are not reversed any more afterwards.
2. Keep the PDFs of the Down Payment Invoices and of the final invoices that deducted them. Afterwards a Down Payment Invoice can no longer be opened or printed, and such a final invoice prints without its down payments.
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

Run the tests on a test site:

```bash
bench --site $TEST_SITE run-tests --app erpnext_anzahlungsrechnung
```

### License

mit
