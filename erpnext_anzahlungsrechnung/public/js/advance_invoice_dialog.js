// Copyright (c) 2026, ALYF GmbH and contributors
// License: MIT. See license.txt

frappe.provide("erpnext_anzahlungsrechnung.advance_invoice");

erpnext_anzahlungsrechnung.advance_invoice.METHOD =
	"erpnext_anzahlungsrechnung.erpnext_anzahlungsrechnung.doctype.advance_invoice.advance_invoice";

/**
 * Dialog to bill a Sales Order in advance, either all items or a percentage.
 *
 * From a Sales Order form, it opens a new Advance Invoice. From an Advance
 * Invoice form ("Get Items from Sales Order"), it maps into the open draft.
 */
erpnext_anzahlungsrechnung.advance_invoice.show_dialog = async function (frm) {
	const method = erpnext_anzahlungsrechnung.advance_invoice.METHOD;
	const from_sales_order = frm.doctype === "Sales Order";
	const sales_order = from_sales_order ? frm.doc.name : frm.doc.sales_order;

	const data = (await frappe.call(`${method}.get_dialog_data`, { sales_order })).message;
	if (!from_sales_order && frm.doc.sales_order !== sales_order) return;
	const format = (value) => format_currency(value, data.currency);

	const dialog = new frappe.ui.Dialog({
		title: __("Create Advance Invoice"),
		fields: [
			{
				fieldname: "info",
				fieldtype: "HTML",
				options: `<p class="text-muted">${__(
					"Order total {0}, already invoiced in advance {1}, already received {2}",
					[format(data.order_total), format(data.invoiced), format(data.received)]
				)}</p>${
					data.only_percentage
						? `<p class="text-muted">${__(
								"The Sales Order has a discount on the grand total or a fixed discount amount. Only a percentage can be invoiced in advance."
						  )}</p>`
						: ""
				}`,
			},
			{
				fieldname: "mode",
				fieldtype: "Select",
				label: __("Bill"),
				options: [
					{ label: __("Percentage of Sales Order"), value: "percentage" },
					...(data.only_percentage ? [] : [{ label: __("All Items"), value: "items" }]),
				],
				default: "percentage",
				reqd: 1,
			},
			{
				fieldname: "percentage",
				fieldtype: "Percent",
				label: __("Percentage"),
				default: data.percentage,
				depends_on: "eval:doc.mode === 'percentage'",
				mandatory_depends_on: "eval:doc.mode === 'percentage'",
				description: __("Percentage of the Sales Order net total to bill in advance."),
			},
		],
		primary_action_label: __("Create"),
		primary_action(values) {
			dialog.hide();
			const args = { mode: values.mode, percentage: values.percentage };
			if (from_sales_order) {
				frappe.model.open_mapped_doc({
					method: `${method}.make_advance_invoice`,
					frm: frm,
					args: args,
				});
			} else {
				// Not erpnext.utils.map_current_doc: it appends, and drops a first line
				// without item code before it calls. Here the server replaces the lines.
				frappe
					.call({
						type: "POST",
						method: "frappe.model.mapper.map_docs",
						args: {
							method: `${method}.make_advance_invoice`,
							source_names: [sales_order],
							target_doc: frm.doc,
							args: args,
						},
						freeze: true,
					})
					.then((r) => {
						frappe.model.sync(r.message);
						frm.dirty();
						frm.refresh();
					});
			}
		},
	});
	dialog.show();
};
