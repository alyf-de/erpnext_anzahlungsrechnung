from erpnext_anzahlungsrechnung.advance_invoice import sales_invoice

PRINT_FORMAT_NAME = "Advance Invoice"
# For final invoices; a site chooses it as default itself.
SALES_INVOICE_PRINT_FORMAT_NAME = "Sales Invoice with Advance Payments"


def get_tax_base(doc, tax) -> float:
	"""The net amount ``tax`` is charged on: the lines that carry a rate for it.

	Not ``tax.net_amount``: ERPNext counts every line there, whatever its rate,
	and leaves it at 0 with a discount on the grand total. 0 if the row is not
	charged on the net total."""
	if tax.charge_type != "On Net Total":
		return 0

	return sales_invoice.get_tax_base(doc.items, tax)
