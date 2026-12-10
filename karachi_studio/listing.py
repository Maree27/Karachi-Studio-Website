"""Shared context builder for /shop and /product-category/... pages."""

import math

import frappe
from frappe.utils import cint

from karachi_studio import shop


def build(context, category=None):
	s = shop.get_settings()
	args = frappe.form_dict
	sort = args.get("sort") or "latest"
	q = (args.get("q") or "").strip()
	in_stock_only = cint(args.get("stock"))
	page = max(cint(args.get("page")) or 1, 1)
	per_page = cint(s.products_per_page) or 24

	products = shop.list_products(category=category.name if category else None, q=q or None, sort=sort, in_stock_only=in_stock_only)
	total = len(products)
	start = (page - 1) * per_page

	context.update(
		dict(
			products=products[start : start + per_page],
			total=total,
			start=start,
			page=page,
			pages=math.ceil(total / per_page) if total else 0,
			sort=sort,
			q=q,
			in_stock_only=in_stock_only,
			no_header=1,
			no_breadcrumbs=1,
			full_width=1,
			no_cache=1,
			body_class="kbs-page kbs-shop",
		)
	)
	if category:
		cats = shop.get_categories()
		counts = shop.category_counts(cats)
		context.crumbs = shop.category_chain(cats, category.name)
		context.heading = None
		context.title = category.name
		context.subcats = [
			dict(cat=cats[n], image=cats[n].kbs_image, count=counts.get(n, 0))
			for n in category["children"]
			if cats[n].kbs_show_in_website != 0 and (counts.get(n) or cats[n].kbs_image)
		]
	else:
		context.crumbs = [dict(name="Shop", url="/shop")] + ([dict(name=f'Search results for "{q}"', url="")] if q else [])
		context.heading = f'Search results: "{q}"' if q else "Shop"
		context.title = context.heading
		context.subcats = []
	return context
