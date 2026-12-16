// Copyright (c) 2026, ALYF GmbH and contributors
// For license information, please see license.txt

frappe.listview_settings["Advance Invoice"] = {
	add_fields: [
		"status",
		"customer_name",
		"grand_total",
		"outstanding_amount",
		"due_date",
		"currency",
	],
	get_indicator: function (doc) {
		const status_colors = {
			Draft: "grey",
			Unpaid: "orange",
			"Partly Paid": "yellow",
			Paid: "green",
			Overdue: "red",
			// Like a closed Sales Order
			Closed: "green",
			Cancelled: "red",
			// Like ERPNext's Sales Invoice
			Return: "gray",
			"Return Issued": "gray",
		};
		// Context "Advance Invoice": "Return" means a Storno here; on a Sales Invoice
		// it keeps the ERPNext translation.
		const status_labels = {
			Return: __("Return", null, "Advance Invoice"),
			"Return Issued": __("Return Issued", null, "Advance Invoice"),
		};
		return [
			status_labels[doc.status] || __(doc.status),
			status_colors[doc.status] || "grey",
			"status,=," + doc.status,
		];
	},
};
