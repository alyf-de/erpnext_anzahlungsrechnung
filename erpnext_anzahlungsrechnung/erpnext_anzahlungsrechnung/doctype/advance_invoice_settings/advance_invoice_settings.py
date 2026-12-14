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

		book_advance_vat: DF.Check
		credit_days: DF.Int
		default_percentage: DF.Percent
		item_description: DF.SmallText | None
		item_name: DF.Data | None
		show_advance_in_sales_order_list: DF.Check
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
