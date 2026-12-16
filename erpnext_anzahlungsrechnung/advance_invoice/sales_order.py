def get_dashboard_data(data):
	"""Show Advance Invoices in the Sales Order's *Connections*, next to its payments."""
	payment_group = next(group for group in data["transactions"] if "Payment Entry" in group["items"])
	payment_group["items"].append("Advance Invoice")
	return data
