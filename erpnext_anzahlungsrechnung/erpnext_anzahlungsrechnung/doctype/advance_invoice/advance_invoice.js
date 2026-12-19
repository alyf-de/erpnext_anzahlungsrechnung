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

		// Not by company: the order sets it, together with everything else. The same
		// statuses as the button on the Sales Order; "Completed" is billed in full.
		frm.set_query("sales_order", () => ({
			filters: {
				docstatus: 1,
				per_billed: ["<", 100],
				status: ["not in", ["Closed", "On Hold"]],
			},
		}));
	}

	// Company, customer, currency and price list are fetched from the Sales Order, and
	// the lines keep its prices. ERPNext's pricing calls would only move them away from
	// the order, and they refuse a DocType that is not ERPNext's own.
	customer() {}

	apply_price_list() {
		// ERPNext recalculates with the reply, e.g. after a change of the exchange rate.
		this.calculate_taxes_and_totals();
	}

	apply_pricing_rule(item, calculate_taxes_and_totals) {
		if (calculate_taxes_and_totals) this.calculate_taxes_and_totals();
	}

	// ERPNext would set currency and rate from the customer's default, taxes, terms and
	// letter head from the company, and the company address. On a copy that would
	// leave the amounts of the order's currency at rate 1. The order, through the
	// mapping, and set_missing_values on the server supply them.
	company() {}

	onload_post_render() {
		super.onload_post_render();
		// ERPNext shows "Add Multiple" there, whatever cannot_add_rows says.
		this.frm
			.get_field("items")
			.grid.wrapper.find(".grid-add-multiple-rows")
			.addClass("hidden");
	}

	refresh() {
		super.refresh();
		// Lines come from the order (Get Items from Sales Order); they can be reduced
		// or removed, not added.
		this.frm.set_df_property("items", "cannot_add_rows", true);
		// A wrong order means discarding the draft. Set both ways: the form's docfield
		// copy lasts until reload.
		this.frm.set_df_property("sales_order", "read_only", this.has_items() ? 1 : 0);
		const doc = this.frm.doc;
		const method = erpnext_anzahlungsrechnung.advance_invoice.METHOD;

		if (
			doc.docstatus === 1 &&
			!doc.is_return &&
			!["Paid", "Return Issued", "Closed"].includes(doc.status)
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

	sales_order() {
		// refresh does not run when the order is picked or cleared.
		if (this.frm.doc.sales_order) {
			this.add_get_items_button();
			// The order is read-only once there are lines: nothing to replace.
			erpnext_anzahlungsrechnung.advance_invoice.show_dialog(this.frm);
		} else {
			this.frm.remove_custom_button(__("Get Items from Sales Order"));
		}
	}

	// The empty starting row of a new form does not count.
	has_items() {
		return (this.frm.doc.items || []).some((row) => row.item_code || row.description);
	}

	get_items_from_sales_order() {
		const show_dialog = () => erpnext_anzahlungsrechnung.advance_invoice.show_dialog(this.frm);
		if (this.has_items()) {
			// The server takes everything from the order again.
			frappe.confirm(
				__(
					"Replace the items of this draft? Addresses, dates, taxes and payment terms are also taken from the Sales Order again."
				),
				show_dialog
			);
		} else {
			show_dialog();
		}
	}

	posting_date() {
		super.posting_date();
		// The server rebuilds it on save: from the template of the draft, else by the rule of the order.
		this.frm.clear_table("payment_schedule");
		this.frm.refresh_field("payment_schedule");
	}

	add_get_items_button() {
		const doc = this.frm.doc;
		// A Cancellation Invoice mirrors its original; the order's lines would replace them.
		if (doc.docstatus === 0 && doc.sales_order && !doc.is_return) {
			this.frm.add_custom_button(__("Get Items from Sales Order"), () =>
				this.get_items_from_sales_order()
			);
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
