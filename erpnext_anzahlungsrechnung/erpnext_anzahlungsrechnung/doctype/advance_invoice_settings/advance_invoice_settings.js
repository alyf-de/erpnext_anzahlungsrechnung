// Copyright (c) 2026, ALYF GmbH and contributors
// For license information, please see license.txt

frappe.ui.form.on("Advance Invoice Settings", {
	setup(frm) {
		for (const fieldname of ["tax_account", "advance_account", "clearing_account"]) {
			frm.set_query(fieldname, "accounts", (doc, cdt, cdn) => ({
				filters: { company: locals[cdt][cdn].company, is_group: 0 },
			}));
		}
	},
});
