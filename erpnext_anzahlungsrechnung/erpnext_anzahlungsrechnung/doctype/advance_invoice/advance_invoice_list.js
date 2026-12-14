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
			Open: "orange",
			"Partly Paid": "yellow",
			Paid: "green",
			Overdue: "red",
			Cancelled: "red",
			Return: "purple",
			"Return Issued": "pink",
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
