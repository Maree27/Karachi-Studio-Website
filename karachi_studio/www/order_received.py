import frappe

from karachi_studio import api, shop

no_cache = 1


def get_context(context):
	so = api.get_order_for_page(frappe.form_dict.get("order"), frappe.form_dict.get("key"))
	if not so:
		raise frappe.DoesNotExistError
	context.so = so
	context.order_date = frappe.utils.formatdate(so.transaction_date)
	context.bank_details = shop.get_settings().bank_details if so.get("kbs_payment_method") == "Bank Transfer" else None
	context.title = "Order received"
	context.no_header = 1
	context.no_breadcrumbs = 1
	context.full_width = 1
	context.body_class = "kbs-page kbs-order-page"
