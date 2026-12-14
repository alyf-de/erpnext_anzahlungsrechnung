"""E-invoice XML for the Advance Invoice.

Registered for "Advance Invoice" through the ``einvoice_generators`` hook, so
only eu_einvoice loads this module. Nothing else in this app may import it.
"""

import frappe
from eu_einvoice.european_e_invoice.custom.sales_invoice import SalesInvoiceGenerator
from eu_einvoice.utils import EInvoiceProfile
from frappe.utils import flt, getdate

# Sales Invoice fields the base class reads as attributes. An Advance Invoice
# has none of them. total_advance is still read by the base class's totals,
# before _set_totals below overwrites them.
MISSING_SALES_INVOICE_FIELDS = ("incoterm", "named_place", "from_date", "to_date", "total_advance")


class AdvanceInvoiceGenerator(SalesInvoiceGenerator):
	def create_einvoice(self):
		# ponytail: shim until eu_einvoice reads these with invoice.get().
		for fieldname in MISSING_SALES_INVOICE_FIELDS:
			self.invoice.__dict__.setdefault(fieldname, None)
		super().create_einvoice()

	def get_type_code(self) -> str:
		if self.invoice.is_return:
			return "381"  # Credit note
		return "386"  # Prepayment invoice

	def get_invoice_number(self) -> str:
		# The name is a hash; the customer-facing number is written to the title on submit.
		return self.invoice.title

	def _set_referenced_invoice(self, invoice_name: str):
		# The base class takes the number of the referenced invoice from its name.
		number, posting_date = frappe.db.get_value("Advance Invoice", invoice_name, ["title", "posting_date"])
		referenced = self.doc.trade.settlement.invoice_referenced_document
		referenced.issuer_assigned_id = number
		referenced.issue_date_time = getdate(posting_date)

	def set_references(self) -> None:
		super().set_references()
		# The base class reads the order from the lines (percentage lines have none),
		# and only for EXTENDED. The BASIC schema has no seller order (BT-14).
		if self.profile > EInvoiceProfile.BASIC:
			self.doc.trade.agreement.seller_order.issuer_assigned_id = self.invoice.sales_order

	def get_line_ids(self, item) -> tuple[str | None, str | None]:
		return item.item_code, None

	def set_line_delivery(self, li, item) -> None:
		pass  # Nothing is delivered yet.

	def _add_delivery_date(self):
		# The base class would state the posting date as delivery date. BT-72 means the
		# actual delivery date; for a prepayment invoice we state the planned one on
		# purpose. To be confirmed with a tax adviser.
		delivery_date = frappe.db.get_value("Sales Order", self.invoice.sales_order, "delivery_date")
		if delivery_date:
			self.doc.trade.delivery.event.occurrence = getdate(delivery_date)

	def _set_totals(self):
		super()._set_totals()
		# The invoice as issued. The base class follows the live outstanding amount,
		# so payments and a Storno would change the XML afterwards.
		summation = self.doc.trade.settlement.monetary_summation
		summation.prepaid_total = 0
		summation.due_amount = flt(self.invoice.grand_total, 2)
