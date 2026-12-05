// Copyright (c) 2026, CellphoneS CRM Team and contributors
// For license information, please see license.txt

frappe.ui.form.on("Customer Order", {
	setup(frm) {
		frm.set_query("customer", () => ({ filters: { merged_into: ["is", "not set"] } }));
	},
	refresh(frm) {
		const roles = frappe.user_roles;
		const operationsOnly = roles.includes("C360 Operations")
			&& !roles.some(role => ["Administrator", "System Manager", "Sales Manager"].includes(role));
		if (operationsOnly) {
			const editable = new Set(["order_status", "fulfillment_status"]);
			for (const field of frm.meta.fields) {
				if (!editable.has(field.fieldname) && frm.fields_dict[field.fieldname]) {
					frm.set_df_property(field.fieldname, "read_only", 1);
				}
			}
		}
		if (frm.doc.customer) {
			frm.add_custom_button(__("Open Customer 360"), () => {
				window.location.assign(`/crm/customer360/${encodeURIComponent(frm.doc.customer)}`);
			});
		}
		if (frm.doc.crm_deal) {
			frm.add_custom_button(__("Open CRM Deal"), () => {
				window.location.assign(`/crm/deals/${encodeURIComponent(frm.doc.crm_deal)}`);
			});
		}
		if (frm.doc.woocommerce_payment_status === "Refunded" && frm.doc.payment_status !== "Refunded") {
			frm.dashboard.add_indicator(__("WooCommerce reports a refund. Review the payment in CRM."), "orange");
		}
		showLoyaltyStatus(frm);
	},
});

function showLoyaltyStatus(frm) {
	const order = frm.doc.name;
	const field = frm.fields_dict.loyalty_order_summary;
	if (!field || frm.is_new()) return;
	frm.toggle_display("loyalty_section", false);
	frappe.call({
		method: "cellphones_c360.api.loyalty.get_access",
		type: "GET",
		callback: ({ message }) => {
			if (frm.doc.name !== order || !message?.canRead) return;
			frappe.call({
				method: "cellphones_c360.api.loyalty.get_order_loyalty_status",
				type: "GET",
				args: { order_id: order },
				callback: ({ message: status }) => {
					if (frm.doc.name !== order || !status) return;
					renderLoyaltyStatus(frm, field, status);
				},
			});
		},
	});
}

function renderLoyaltyStatus(frm, field, status) {
	const rows = [
		[__("Loyalty Processing Status"), __(status.status)],
		[__("Eligibility Reason"), status.reason],
		[__("Eligible Spending Amount"), status.eligible_amount == null ? null :
			new Intl.NumberFormat("vi-VN", { style: "currency", currency: "VND" }).format(status.eligible_amount)],
		[__("Points Earned"), status.points_earned],
		[__("Points Reversed"), status.points_reversed],
		[__("Points Balance"), status.current_balance],
		[__("Available Points"), status.available_points],
		[__("Points Debt"), status.points_debt],
		[__("Net Loyalty Spending"), new Intl.NumberFormat("vi-VN", { style: "currency", currency: "VND" }).format(status.total_eligible_spending)],
		[__("Membership Tier"), __(status.membership_tier)],
		[__("Processed At"), status.processed_at && frappe.datetime.str_to_user(status.processed_at)],
		[__("Loyalty Transaction Reference"), status.transaction_id],
	];
	if (status.reversal_id) {
		rows.push(
			[__("Reversal Transaction"), status.reversal_id],
			[__("Reversed At"), frappe.datetime.str_to_user(status.reversed_at)],
			[__("Reversal Reason"), __(status.reversal_reason)],
		);
	}
	const wrapper = field.$wrapper.empty();
	const summary = $("<dl>").appendTo(wrapper);
	for (const [label, value] of rows) {
		$("<dt>").text(label).appendTo(summary);
		$("<dd>").text(value ?? "—").appendTo(summary);
	}
	frm.toggle_display("loyalty_section", true);
	if (!frm.doc.__unsaved && status.can_retry && ["Not Processed", "Error", "Reversal Pending"].includes(status.status)) {
		const label = {
			"Not Processed": __("Process Loyalty Points"),
			Error: __("Retry Loyalty Processing"),
			"Reversal Pending": __("Retry Loyalty Reversal"),
		}[status.status];
		const button = $("<button>", { type: "button", class: "btn btn-default btn-sm" })
			.text(label)
			.appendTo(wrapper);
		button.on("click", () => {
			button.prop("disabled", true);
			frappe.call({
				method: "cellphones_c360.api.loyalty.process_order_loyalty",
				args: { order_id: frm.doc.name },
				always: () => button.prop("disabled", false),
				callback: ({ message }) => {
					if (message) renderLoyaltyStatus(frm, field, { ...message, can_retry: true });
				},
			});
		});
	}
}
