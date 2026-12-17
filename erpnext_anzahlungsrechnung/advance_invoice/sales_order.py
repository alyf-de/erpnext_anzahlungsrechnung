import frappe


def get_dashboard_data(data):
	"""Show Advance Invoices in the Sales Order's *Connections*, next to its payments."""
	payment_group = next(group for group in data["transactions"] if "Payment Entry" in group["items"])
	payment_group["items"].append("Advance Invoice")
	return data


def extend_bootinfo(bootinfo):
	"""For the list script, which needs it before the list renders; sales users may not
	read the settings. Frappe runs this hook on every boot, outside its boot cache, so a
	reload of the page shows a changed setting."""
	bootinfo.show_advance_in_sales_order_list = frappe.get_cached_doc(
		"Advance Invoice Settings"
	).show_advance_in_sales_order_list


def onload(doc, method=None):
	"""For the form script: sales users may not read the settings."""
	doc.set_onload(
		"show_sales_order_payment_buttons",
		frappe.get_cached_doc("Advance Invoice Settings").show_sales_order_payment_buttons,
	)
