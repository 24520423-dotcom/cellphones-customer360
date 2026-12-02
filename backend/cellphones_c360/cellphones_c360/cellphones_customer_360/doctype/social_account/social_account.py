import frappe
from frappe import _
from frappe.model.document import Document

from cellphones_c360.social.messenger import GRAPH_VERSION, PAGE_ID
from cellphones_c360.social.website import ACCOUNT_KEY, CHANNEL as WEBSITE_CHANNEL


class SocialAccount(Document):
    def validate(self):
        if self.channel == WEBSITE_CHANNEL:
            if self.page_id != ACCOUNT_KEY or self.is_simulation:
                frappe.throw(_("Use the C360 Mobile website account ID."))
            self.connection_status = "Configured" if self.is_active else "Disabled"
            return
        if not PAGE_ID.fullmatch(self.page_id or ""):
            frappe.throw(_("Enter the numeric Facebook Page ID."))
        if not GRAPH_VERSION.fullmatch(self.graph_version or ""):
            frappe.throw(_("Use a Graph API version such as v26.0."))
        if self.is_simulation:
            self.connection_status = "Simulation"
        elif not self.is_active:
            self.connection_status = "Disabled"
        else:
            for field in ("access_token", "app_secret", "verify_token"):
                if not self.get_password(field, raise_exception=False):
                    frappe.throw(_("An active account requires all three credentials."))
            previous = self.get_doc_before_save()
            config_fields = ("is_active", "access_token", "app_secret", "verify_token", "graph_version")
            self.connection_status = (
                "Configured" if not previous or any(self.has_value_changed(field) for field in config_fields)
                else previous.connection_status
            )
