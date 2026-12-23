// Copyright (c) 2026, ALYF GmbH and contributors
// License: MIT. See license.txt

frappe.ui.form.on("Sales Order", {
	setup(frm) {
		// ERPNext adds its buttons in cscript.refresh, after the refresh handlers of this
		// file; custom_refresh runs after it. Without the Payment button, ERPNext's
		// custom_make_buttons also hide the "+" of Payment Entry in the Connections (not that of
		// Payment Request, which has no entry there). A handler set before
		// (Client Script, another app) runs first.
		const previous = frm.cscript.custom_refresh;
		frm.cscript.custom_refresh = function (...args) {
			previous?.apply(this, args);
			if (frm.doc.__onload?.hide_sales_order_payment_buttons) {
				frm.remove_custom_button(__("Payment"), __("Create"));
				frm.remove_custom_button(__("Payment Request"), __("Create"));
			}
		};
	},

	refresh(frm) {
		if (
			frm.doc.docstatus === 1 &&
			frappe.model.can_create("Advance Invoice") &&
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
