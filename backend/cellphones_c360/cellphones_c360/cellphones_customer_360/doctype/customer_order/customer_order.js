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
		showWooCommerceReconciliation(frm);
		showLoyaltyStatus(frm);
	},
});

const reconciliationActions = {
	payment: "Confirm Payment",
	cancellation: "Confirm Cancellation",
	refund: "Confirm Refund",
	review: "Review Discrepancy",
};

async function showWooCommerceReconciliation(frm) {
	const field = frm.fields_dict.woocommerce_reconciliation_summary;
	if (!field || frm.is_new() || !frm.doc.woocommerce_reference) return;
	const order_id = frm.doc.name;
	const scope = "cellphones_c360.api.order_reconciliation.";
	const { message: state } = await frappe.call({
		method: scope + "get_order_reconciliation",
		args: { order_id },
		type: "GET",
	});
	if (!state || frm.doc.name !== order_id) return;
	frm.toggle_display([
		"woocommerce_status", "woocommerce_payment_status", "woocommerce_payment_method",
		"woocommerce_created_at", "woocommerce_modified_at",
	], false);
	const wrapper = field.$wrapper.empty();
	const groups = $("<div>", { class: "row" }).appendTo(wrapper);
	appendReconciliationGroup(groups, __("WooCommerce Source Status"), [
		[__("Order Status"), state.source.status],
		[__("Payment Status"), state.source.payment_status],
		[__("Payment Method"), state.source.payment_method],
		[__("WooCommerce Created At (UTC)"), state.source.created_at],
		[__("WooCommerce Modified At (UTC)"), state.source.modified_at],
	]);
	appendReconciliationGroup(groups, __("CRM Business Status"), [
		[__("Order Status"), state.crm.order_status],
		[__("Payment Status"), state.crm.payment_status],
		[__("Payment Method"), state.crm.payment_method],
		[__("Fulfillment Method"), state.crm.fulfillment_method],
		[__("Fulfillment Status"), state.crm.fulfillment_status],
	]);
	$("<strong>").text(__(state.status)).appendTo(wrapper);
	$("<p>").text(state.reason).appendTo(wrapper);
	if (state.last_review) {
		const review = state.last_review;
		$("<p>").text(__("Last reviewed by {0} on {1}", [review.by, frappe.datetime.str_to_user(review.at)]))
			.appendTo(wrapper);
		$("<p>").text(__(reconciliationActions[review.action]) + " · " + review.reason).appendTo(wrapper);
	}
	if (!state.action) return;
	const title = __(reconciliationActions[state.action]);
	$("<button>", { type: "button", class: "btn btn-default btn-sm" }).text(title).appendTo(wrapper)
		.on("click", () => {
			if (frm.is_dirty()) {
				frappe.msgprint(__("Save or discard your order edits before reconciling."));
				return;
			}
			frappe.prompt(
				[{ fieldname: "reason", fieldtype: "Small Text", label: __("Verification Reason"), reqd: 1 }],
				async ({ reason }) => {
					await frappe.call({
						method: scope + "confirm_order_reconciliation",
						args: { order_id, action: state.action, expected_state: state.expected_state, reason },
						freeze: true,
					});
					frappe.show_alert({ message: __("Reconciliation recorded."), indicator: "green" });
					if (frm.doc.name === order_id) return frm.reload_doc();
				},
				title, title
			);
		});
}

function appendReconciliationGroup(wrapper, title, rows) {
	const column = $("<div>", { class: "col-sm-6" }).appendTo(wrapper);
	$("<h5>").text(title).appendTo(column);
	const details = $("<dl>").appendTo(column);
	for (const [label, value] of rows) {
		$("<dt>").text(label).appendTo(details);
		$("<dd>").text(value || "—").appendTo(details);
	}
}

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
