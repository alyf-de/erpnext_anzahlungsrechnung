# Copyright (c) 2026, ALYF GmbH and contributors
# For license information, please see license.txt

from string import Formatter

import frappe
from frappe import _
from frappe.model.document import Document

from erpnext_anzahlungsrechnung.advance_invoice.custom_fields import make_custom_fields

PLACEHOLDERS = ("percentage", "sales_order", "order_date", "po_no")


class AdvanceInvoiceSettings(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		from erpnext_anzahlungsrechnung.erpnext_anzahlungsrechnung.doctype.advance_invoice_account.advance_invoice_account import (
			AdvanceInvoiceAccount,
		)

		accounts: DF.Table[AdvanceInvoiceAccount]
		book_advance_vat: DF.Check
		booking_method: DF.Literal["Customer Account", "Clearing Account"]
		credit_days: DF.Int
		default_percentage: DF.Percent
		item_description: DF.SmallText | None
		item_name: DF.Data | None
		show_advance_in_sales_order_list: DF.Check
		show_sales_order_payment_buttons: DF.Check
		uom: DF.Link | None
	# end: auto-generated types

	def validate(self):
		for fieldname in ("item_name", "item_description"):
			if not has_only_placeholders(self.get(fieldname) or ""):
				frappe.throw(
					_("{0}: only the placeholders {1} are possible.").format(
						_(self.meta.get_label(fieldname)),
						", ".join(f"{{{placeholder}}}" for placeholder in PLACEHOLDERS),
					)
				)

		self.validate_accounts()

	def validate_accounts(self):
		"""The booking looks a row up by its tax account alone."""
		tax_accounts = [row.tax_account for row in self.accounts]
		for row in self.accounts:
			if tax_accounts.count(row.tax_account) > 1:
				frappe.throw(
					_("Row {0}: tax account {1} is listed more than once.").format(row.idx, row.tax_account)
				)
			for account in (row.tax_account, row.advance_account, row.clearing_account):
				if frappe.get_cached_value("Account", account, "company") != row.company:
					frappe.throw(
						_("Row {0}: account {1} does not belong to company {2}.").format(
							row.idx, account, row.company
						)
					)

	def on_update(self):
		if self.has_value_changed("show_advance_in_sales_order_list"):
			# The custom field's in_list_view follows the setting.
			make_custom_fields()


def has_only_placeholders(text: str) -> bool:
	"""Only bare ``{name}`` fields from PLACEHOLDERS: no attributes, format specs or conversions."""
	try:
		fields = [field for field in Formatter().parse(text) if field[1] is not None]
	except ValueError:  # broken braces
		return False

	return all(
		name in PLACEHOLDERS and not spec and not conversion for _literal, name, spec, conversion in fields
	)
