import json


def get_custom_fields():
	"""Created by install.py. After a change, update the date of the line in patches.txt."""
	return {
		"Payment Entry": [
			{
				"fieldname": "advance_invoice",
				"label": "Advance Invoice",
				"fieldtype": "Link",
				"options": "Advance Invoice",
				"insert_after": "party_name",
				"depends_on": "eval:doc.party_type == 'Customer'",
				"link_filters": json.dumps(
					[
						["Advance Invoice", "customer", "=", "eval:doc.party"],
						["Advance Invoice", "docstatus", "=", 1],
						["Advance Invoice", "is_return", "=", 0],
					]
				),
				"search_index": 1,
				"no_copy": 1,
				"print_hide": 1,
			},
		],
		"Sales Order": [
			{
				# Sum of the grand totals of the order's Advance Invoices, kept by the
				# Advance Invoice controller (update_advance_invoiced).
				"fieldname": "advance_invoiced",
				"label": "Advance Invoiced",
				"fieldtype": "Currency",
				"options": "currency",
				"insert_after": "advance_paid",
				"depends_on": "eval:doc.advance_invoiced",
				# The list shows it in the bar of "% Amount Billed" (sales_order_list.js).
				"in_list_view": 0,
				"read_only": 1,
				"no_copy": 1,
				"print_hide": 1,
			},
		],
		"Sales Invoice Advance": [
			{
				"fieldname": "advance_invoice",
				"label": "Advance Invoice",
				"fieldtype": "Link",
				"options": "Advance Invoice",
				"insert_after": "reference_name",
				"in_list_view": 1,
				"read_only": 1,
				"no_copy": 1,
				"print_hide": 1,
			},
		],
	}
