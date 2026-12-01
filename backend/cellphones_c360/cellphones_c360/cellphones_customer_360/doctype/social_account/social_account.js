frappe.ui.form.on("Social Account", {
    refresh(frm) {
        if (!frm.is_new() && frm.doc.is_active && !frm.doc.is_simulation) {
            frm.add_custom_button(__("Check Connection"), () => frappe.call({
                method: "cellphones_c360.api.social_inbox.check_connection",
                args: { account: frm.doc.name },
                freeze: true,
                callback: ({ message }) => {
                    const failure = message?.failure;
                    if (failure) {
                        const codes = [
                            failure.http_status == null ? null : __("HTTP {0}", [failure.http_status]),
                            failure.code == null ? null : __("Meta code {0}", [failure.code]),
                            failure.subcode == null ? null : __("Subcode {0}", [failure.subcode]),
                            failure.fbtrace_id ? __("Meta trace {0}", [failure.fbtrace_id]) : null,
                        ].filter(Boolean);
                        const details = codes.length ? ` (${codes.join(", ")})` : "";
                        frappe.msgprint({ title: __("Messenger connection failed"), message: failure.message + details });
                    }
                    frm.reload_doc();
                },
            }));
        }
    },
});
