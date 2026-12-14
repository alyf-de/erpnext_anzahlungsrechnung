// Copyright (c) 2026, ALYF GmbH and contributors
// License: MIT. See license.txt

frappe.ui.form.on("Sales Order", {
	refresh(frm) {
		if (
			frm.doc.docstatus === 1 &&
			frappe.model.can_create("Advance Invoice") &&
			// Goes away with the older Down Payment Invoice solution.
			frm.doc.custom_invoice_type !== "Down Payment Invoice" &&
			!["Closed", "Completed", "On Hold"].includes(frm.doc.status) &&
			flt(frm.doc.per_billed) < 100
		) {
			frm.add_custom_button(
				__("Advance Invoice"),
				() => erpnext_anzahlungsrechnung.advance_invoice.show_dialog(frm),
				__("Create")
			);
		}
	},
});
