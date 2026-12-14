// Copyright (c) 2026, ALYF GmbH and contributors
// For license information, please see license.txt
/* global erpnext */

// erpnext.sales_common is loaded globally by ERPNext's desk bundle.

erpnext.sales_common.setup_selling_controller();

frappe.provide("erpnext_anzahlungsrechnung.advance_invoice");

erpnext_anzahlungsrechnung.advance_invoice.AdvanceInvoiceController = class AdvanceInvoiceController extends (
	erpnext.selling.SellingController
) {
	setup() {
		// As in ERPNext's sales_order.js: TransactionController.setup() recalculates
		// on changes in rows of this tax table.
		this.frm.cscript.tax_table = "Sales Taxes and Charges";
		erpnext.TransactionController.prototype.setup.call(this);
		this.frm.email_field = "contact_email";
	}

	onload() {
		super.onload();
		this.setup_queries();
	}

	setup_queries() {
		const frm = this.frm;

		frm.set_query("company_address", (doc) => ({
			query: "frappe.contacts.doctype.address.address.address_query",
			filters: { link_doctype: "Company", link_name: doc.company },
		}));

		frm.set_query("customer_address", (doc) => ({
			query: "frappe.contacts.doctype.address.address.address_query",
			filters: { link_doctype: "Customer", link_name: doc.customer },
		}));

		frm.set_query("contact_person", (doc) => ({
			query: "frappe.contacts.doctype.contact.contact.contact_query",
			filters: { link_doctype: "Customer", link_name: doc.customer },
		}));

		frm.set_query("sales_order", (doc) => ({
			filters: { customer: doc.customer, company: doc.company, docstatus: 1 },
		}));
	}

	refresh() {
		super.refresh();
		const doc = this.frm.doc;
		const method = erpnext_anzahlungsrechnung.advance_invoice.METHOD;

		if (
			doc.docstatus === 1 &&
			!doc.is_return &&
			!["Paid", "Return Issued"].includes(doc.status)
		) {
			this.frm.add_custom_button(
				__("Payment Entry"),
				() =>
					frappe.model.open_mapped_doc({
						method: `${method}.make_payment_entry`,
						frm: this.frm,
					}),
				__("Create")
			);
		}

		if (doc.docstatus === 1 && !doc.is_return && doc.status !== "Return Issued") {
			this.frm.add_custom_button(
				__("Cancellation Invoice"),
				() => this.make_cancellation_invoice(),
				__("Create")
			);
		}

		// Manual close for an invoice that will not be paid. While the order is fully
		// billed and the flag is not set, the status follows the order: no button.
		if (doc.docstatus === 1 && !doc.is_return) {
			if (doc.is_closed && doc.status === "Closed") {
				this.frm.add_custom_button(__("Re-open"), () => this.set_closed(0));
			} else if (["Unpaid", "Partly Paid", "Overdue"].includes(doc.status)) {
				this.frm.add_custom_button(__("Close"), () => this.set_closed(1));
			}
		}

		this.add_get_items_button();

		// Only submitted: a draft has no number yet.
		if (frappe.boot.versions.eu_einvoice && doc.docstatus === 1 && doc.einvoice_profile) {
			const args = new URLSearchParams({ doctype: doc.doctype, name: doc.name });
			this.frm.page.add_menu_item(__("Download eInvoice"), () =>
				window.open(
					`/api/method/eu_einvoice.european_e_invoice.einvoice.download_einvoice?${args}`
				)
			);
		}
	}

	make_cancellation_invoice() {
		const doc = this.frm.doc;
		const make = () =>
			frappe.model.open_mapped_doc({
				method: `${erpnext_anzahlungsrechnung.advance_invoice.METHOD}.make_advance_return`,
				frm: this.frm,
			});
		const paid = flt(doc.grand_total) - flt(doc.outstanding_amount);
		if (paid > 0) {
			frappe.confirm(
				__(
					"{0} was paid on this Advance Invoice. The Cancellation Invoice does not refund it: the payment stays an advance on Sales Order {1}, to be refunded or deducted on the final invoice. Create the Cancellation Invoice?",
					[format_currency(paid, doc.currency), doc.sales_order]
				),
				make
			);
		} else {
			make();
		}
	}

	set_closed(closed) {
		frappe
			.call(`${erpnext_anzahlungsrechnung.advance_invoice.METHOD}.set_closed`, {
				name: this.frm.doc.name,
				closed: closed,
			})
			.then(() => this.frm.reload_doc());
	}

	customer() {
		if (this.frm.doc.customer) {
			erpnext.utils.get_party_details(this.frm);
		}
	}

	sales_order() {
		// refresh does not run when the order is picked.
		this.add_get_items_button();
	}

	posting_date() {
		super.posting_date();
		// The server sets the due date from the order again on save.
		this.frm.clear_table("payment_schedule");
		this.frm.refresh_field("payment_schedule");
	}

	add_get_items_button() {
		const doc = this.frm.doc;
		if (doc.docstatus === 0 && doc.sales_order) {
			this.frm.add_custom_button(__("Get Items from Sales Order"), () => {
				const show_dialog = () =>
					erpnext_anzahlungsrechnung.advance_invoice.show_dialog(this.frm);
				const has_items = (doc.items || []).some(
					(row) => row.item_code || row.description
				);
				if (has_items) {
					// The server replaces the lines of the draft.
					frappe.confirm(__("Replace the items of this draft?"), show_dialog);
				} else {
					show_dialog();
				}
			});
		}
	}
};

{
	// nosemgrep: frappe-semgrep-rules.rules.frappe-cur-frm-usage
	const frm = cur_frm;
	extend_cscript(
		frm.cscript,
		new erpnext_anzahlungsrechnung.advance_invoice.AdvanceInvoiceController({ frm })
	);
}
