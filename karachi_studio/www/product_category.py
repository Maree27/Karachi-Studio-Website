import frappe

from karachi_studio import listing, shop

no_cache = 1


def get_context(context):
	path = frappe.form_dict.get("category_path") or ""
	cats = shop.get_categories()
	category = shop.resolve_category(cats, path)
	if not category:
		raise frappe.DoesNotExistError
	listing.build(context, category)
