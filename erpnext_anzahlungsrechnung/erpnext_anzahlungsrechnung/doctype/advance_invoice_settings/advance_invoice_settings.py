# Copyright (c) 2026, ALYF GmbH and contributors
# For license information, please see license.txt

from string import Formatter

import frappe
from frappe import _
from frappe.model.document import Document

PLACEHOLDERS = ("percentage", "sales_order", "order_date", "po_no")


class AdvanceInvoiceSettings(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		credit_days: DF.Int
		default_percentage: DF.Percent
		position_description: DF.SmallText | None
		position_name: DF.Data | None
		uom: DF.Link | None
	# end: auto-generated types

	def validate(self):
		for fieldname in ("position_name", "position_description"):
			if not has_only_placeholders(self.get(fieldname) or ""):
				frappe.throw(
					_("{0}: only the placeholders {1} are possible.").format(
						_(self.meta.get_label(fieldname)),
						", ".join(f"{{{placeholder}}}" for placeholder in PLACEHOLDERS),
					)
				)


def has_only_placeholders(text: str) -> bool:
	"""Only bare ``{name}`` fields from PLACEHOLDERS: no attributes, format specs or conversions."""
	try:
		fields = [field for field in Formatter().parse(text) if field[1] is not None]
	except ValueError:  # broken braces
		return False

	return all(
		name in PLACEHOLDERS and not spec and not conversion for _literal, name, spec, conversion in fields
	)
