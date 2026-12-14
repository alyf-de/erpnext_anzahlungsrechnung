import frappe
from frappe.custom.doctype.property_setter.property_setter import make_property_setter
from frappe.utils import flt

PRINT_FORMAT_NAME = "Advance Invoice"
# For final invoices; a site chooses it as default itself.
SALES_INVOICE_PRINT_FORMAT_NAME = "Sales Invoice with Advance Payments"


def set_default_print_format():
	"""Make the app's standard print format the default. A standard DocType cannot
	carry a default print format itself, hence the property setter."""
	make_property_setter(
		"Advance Invoice", None, "default_print_format", PRINT_FORMAT_NAME, "Data", for_doctype=True
	)


def get_tax_base(doc, tax) -> float:
	"""The net amount ``tax`` is charged on: the lines that carry a rate for it.

	Not ``tax.net_amount``: ERPNext counts every line there, whatever its rate,
	and leaves it at 0 with a discount on the grand total. 0 if the lines do not
	say (invoices from before ``item_tax_rate`` was stored) or the row is not
	charged on the net total."""
	if tax.charge_type != "On Net Total":
		return 0

	return sum(
		flt(item.net_amount)
		for item in doc.items
		if flt(frappe.parse_json(item.item_tax_rate or "{}").get(tax.account_head))
	)
