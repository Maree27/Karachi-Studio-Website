import frappe

from karachi_studio import shop

no_cache = 1


def get_context(context):
	slug = frappe.form_dict.get("product_slug")
	p = shop.get_product(slug) if slug else None
	if not p:
		raise frappe.DoesNotExistError
	cats = shop.get_categories()
	context.p = p
	context.crumbs = shop.category_chain(cats, p["item_group"]) if p["item_group"] in cats else []
	context.category_links = [cats[c] for c in p["categories"] if c in cats]
	context.related = shop.related_products(p)
	context.title = p["name"]
	context.no_header = 1
	context.no_breadcrumbs = 1
	context.full_width = 1
	context.body_class = "kbs-page kbs-product-page"
	context.metatags = {
		"title": p["name"],
		"image": p["image"],
		"description": frappe.utils.strip_html(p.get("short_description") or p.get("description") or "")[:200],
	}
	context.product_json = shop.to_json(
		dict(
			item_code=p["item_code"],
			name=p["name"],
			url=p["url"],
			image=p["image"],
			price=p["price"],
			regular_price=p["regular_price"],
			has_variants=p["has_variants"],
			stock=p["stock"],
			attributes=p["attributes"],
			variants=p["variants"],
		)
	)
