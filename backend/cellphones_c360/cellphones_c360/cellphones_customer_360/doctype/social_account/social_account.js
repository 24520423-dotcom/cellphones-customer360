frappe.ui.form.on("Social Account", {
    refresh(frm) {
        if (!frm.is_new() && frm.doc.is_active && !frm.doc.is_simulation) {
            frm.add_custom_button(__("Check Connection"), () => frappe.call({
                method: "cellphones_c360.api.social_inbox.check_connection",
                args: { account: frm.doc.name },
                freeze: true,
                callback: () => frm.reload_doc(),
            }));
        }
    },
});
