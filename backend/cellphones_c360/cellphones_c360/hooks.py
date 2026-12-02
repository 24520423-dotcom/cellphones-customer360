app_name = "cellphones_c360"
app_title = "CellphoneS Customer 360"
app_publisher = "CellphoneS CRM Team"
app_description = "Customer 360 CRM system for CellphoneS"
app_email = "tragiang2021qn@gmail.com"
app_license = "mit"

# Apps
# ------------------

# required_apps = []

# Each item in the list will be shown as an app in the apps page
# add_to_apps_screen = [
# 	{
# 		"name": "cellphones_c360",
# 		"logo": "/assets/cellphones_c360/logo.png",
# 		"title": "CellphoneS Customer 360",
# 		"route": "/cellphones_c360",
# 		"has_permission": "cellphones_c360.api.permission.has_app_permission"
# 	}
# ]

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/cellphones_c360/css/cellphones_c360.css"
# app_include_js = "/assets/cellphones_c360/js/cellphones_c360.js"

# include js, css files in header of web template
# web_include_css = "/assets/cellphones_c360/css/cellphones_c360.css"
# web_include_js = "/assets/cellphones_c360/js/cellphones_c360.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "cellphones_c360/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
# doctype_js = {"doctype" : "public/js/doctype.js"}
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "cellphones_c360/public/icons.svg"

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# Jinja
# ----------

# add methods and filters to jinja environment
# jinja = {
# 	"methods": "cellphones_c360.utils.jinja_methods",
# 	"filters": "cellphones_c360.utils.jinja_filters"
# }

# Installation
# ------------

# before_install = "cellphones_c360.install.before_install"
# after_install = "cellphones_c360.install.after_install"

# Uninstallation
# ------------

# before_uninstall = "cellphones_c360.uninstall.before_uninstall"
# after_uninstall = "cellphones_c360.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "cellphones_c360.utils.before_app_install"
# after_app_install = "cellphones_c360.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "cellphones_c360.utils.before_app_uninstall"
# after_app_uninstall = "cellphones_c360.utils.after_app_uninstall"

# Build
# ------------------
# To hook into the build process

# after_build = "cellphones_c360.build.after_build"

# To hook into the build process of other apps
# The list of apps being built is passed as an argument

# after_app_build = "cellphones_c360.build.after_app_build"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "cellphones_c360.notifications.get_notification_config"

# Awesome Bar
# -----------
# Extra search results: list of dicts with label, description, route, index.
# route: ["List", "ToDo"], "/desk/docs/some/page", or "https://example.com"
# awesomebar_search = ["cellphones_c360.search.awesomebar_results"]

# Permissions
# -----------
# Permissions evaluated in scripted ways

before_install = "cellphones_c360.permissions.install_roles"
after_install = [
    "cellphones_c360.patches.install_consultation_workflow.execute",
    "cellphones_c360.patches.install_website_chat.execute",
]
before_migrate = "cellphones_c360.permissions.install_roles"
after_sync = "cellphones_c360.loyalty.install.after_sync"
after_migrate = "cellphones_c360.loyalty.install.ensure_permissions"
c360_crm_roles = ["C360 Customer Service", "C360 Operations", "C360 Marketing"]

permission_query_conditions = {
    "C360 Customer": "cellphones_c360.permissions.customer_query",
    "Customer Order": "cellphones_c360.permissions.order_query",
    "Customer Support Ticket": "cellphones_c360.permissions.ticket_query",
    "C360 Customer Cost": "cellphones_c360.cost_permissions.cost_query",
}

has_permission = {
    "C360 Customer": "cellphones_c360.permissions.document_permission",
    "Customer Order": "cellphones_c360.permissions.document_permission",
    "Customer Support Ticket": "cellphones_c360.permissions.document_permission",
    "C360 Customer Cost": "cellphones_c360.cost_permissions.cost_document_permission",
}

# permission_query_conditions = {
# 	"Event": "frappe.desk.doctype.event.event.get_permission_query_conditions",
# }
#
# has_permission = {
# 	"Event": "frappe.desk.doctype.event.event.has_permission",
# }

# DocType Class
# ---------------
# Override standard doctype classes

# override_doctype_class = {
# 	"ToDo": "custom_app.overrides.CustomToDo"
# }

# Document Events
# ---------------
doc_events = {
    "CRM Lead": {"validate": "cellphones_c360.api.consultation.validate_consultation_reference"},
    "Customer Order": {"on_update": "cellphones_c360.loyalty.earn.on_order_update"},
}

# Hook on document methods and events

# doc_events = {
# 	"*": {
# 		"on_update": "method",
# 		"on_cancel": "method",
# 		"on_trash": "method"
# 	}
# }

# Scheduled Tasks
# ---------------

scheduler_events = {"hourly": ["cellphones_c360.care.schedule_follow_ups"]}

# scheduler_events = {
# 	"all": [
# 		"cellphones_c360.tasks.all"
# 	],
# 	"daily": [
# 		"cellphones_c360.tasks.daily"
# 	],
# 	"hourly": [
# 		"cellphones_c360.tasks.hourly"
# 	],
# 	"weekly": [
# 		"cellphones_c360.tasks.weekly"
# 	],
# 	"monthly": [
# 		"cellphones_c360.tasks.monthly"
# 	],
# }

# Testing
# -------

# before_tests = "cellphones_c360.install.before_tests"

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "cellphones_c360.event.get_events"
# }
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "cellphones_c360.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
before_request = ["cellphones_c360.api.access.require_enabled_api_account"]
after_request = ["cellphones_c360.api.access.sanitize_api_error"]

# Job Events
# ----------
# before_job = ["cellphones_c360.utils.before_job"]
# after_job = ["cellphones_c360.utils.after_job"]

# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{doctype_1}",
# 		"filter_by": "{filter_by}",
# 		"redact_fields": ["{field_1}", "{field_2}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_2}",
# 		"filter_by": "{filter_by}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_3}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{doctype_4}"
# 	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# 	"cellphones_c360.auth.validate"
# ]

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }

# Translation
# ------------
# List of apps whose translatable strings should be excluded from this app's translations.
# ignore_translatable_strings_from = []


auth_hooks = ["cellphones_c360.api.access.require_enabled_api_account"]


# CV11 - Website consultation and WooCommerce integration
fixtures = [
    {
        "dt": "Role",
        "filters": [
            ["name", "in", [
                "C360 Website Form Integration",
                "C360 WooCommerce Integration"
            ]]
        ]
    },
    {
        "dt": "Custom Field",
        "filters": [
            ["dt", "in", ["CRM Lead", "C360 Source Record"]],
            ["fieldname", "in", [
                "custom_interested_product",
                "custom_consultation_note",
                "custom_marketing_consent",
                "custom_consultation_source"
            ]]
        ]
    },
    {
        "dt": "Custom DocPerm",
        "filters": [
            ["role", "in", [
                "C360 Website Form Integration",
                "C360 WooCommerce Integration"
            ]]
        ]
    }
]
