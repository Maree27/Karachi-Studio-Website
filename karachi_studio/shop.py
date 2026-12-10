"""Catalog, price and live-stock helpers for the storefront.

Everything the website shows comes from ERPNext:
  * categories   -> Item Group (tree, kbs_slug, kbs_image, kbs_show_in_website)
  * products     -> Item templates / standalone items with kbs_show_on_website = 1
  * variants     -> Item variants (Colour / Size attributes)
  * prices       -> Item Price in the storefront price list
  * stock        -> Bin.actual_qty - Bin.reserved_qty in the website warehouses
"""

import json
import re

import frappe
from frappe.utils import cint, flt, getdate, nowdate

CACHE_KEY = "kbs_shop_catalog"
CACHE_TTL = 300


# ---------------------------------------------------------------- settings
def get_settings():
	s = frappe.get_cached_doc("Storefront Settings")
	return s


def get_company():
	s = get_settings()
	return s.company or frappe.defaults.get_global_default("company") or frappe.db.get_value("Company", {}, "name")


def get_price_list():
	return get_settings().price_list or "Standard Selling"


def get_currency():
	return frappe.db.get_value("Price List", get_price_list(), "currency") or "PKR"


def slugify(text):
	text = frappe.utils.cstr(text).lower()
	text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
	return text or "item"


def clear_shop_cache(doc=None, method=None):
	frappe.cache.delete_value(CACHE_KEY)
	if doc is not None and getattr(doc, "doctype", None) in ("Storefront Settings", "Item Group"):
		frappe.clear_cache(doctype="Storefront Settings")
		from frappe.website.utils import clear_cache

		clear_cache()


# ---------------------------------------------------------------- categories
def get_categories():
	"""All website categories keyed by name, with slug, url, parent, children and image."""
	cats = {}
	rows = frappe.get_all(
		"Item Group",
		fields=["name", "parent_item_group", "lft", "rgt", "is_group", "kbs_slug", "kbs_image", "kbs_show_in_website", "kbs_sort"],
		order_by="kbs_sort asc, lft asc",
	)
	for r in rows:
		r["slug"] = r.kbs_slug or slugify(r.name)
		r["children"] = []
		cats[r.name] = r
	for r in rows:
		p = cats.get(r.parent_item_group)
		if p:
			p["children"].append(r.name)
	for r in rows:
		r["url"] = "/product-category/" + "/".join(c["slug"] for c in category_chain(cats, r.name))
	return cats


def category_chain(cats, name):
	chain = []
	while name and name in cats and name != "All Item Groups":
		chain.insert(0, cats[name])
		name = cats[name].parent_item_group
	return chain


def resolve_category(cats, path):
	slug = path.strip("/").split("/")[-1]
	matches = [c for c in cats.values() if c["slug"] == slug and c.name != "All Item Groups"]
	# a slug typed into the Item Group wins over one made from another group's name
	matches.sort(key=lambda c: (not c.kbs_slug, c.lft))
	return matches[0] if matches else None


def descendant_groups(cats, name):
	c = cats[name]
	return {n for n, x in cats.items() if x.lft >= c.lft and x.rgt <= c.rgt}


# ---------------------------------------------------------------- warehouses / stock
def get_web_warehouses():
	s = get_settings()
	if s.warehouse:
		lft, rgt = frappe.db.get_value("Warehouse", s.warehouse, ["lft", "rgt"])
		return frappe.get_all(
			"Warehouse", filters={"lft": [">=", lft], "rgt": ["<=", rgt], "is_group": 0}, pluck="name"
		)
	return frappe.get_all("Warehouse", filters={"company": get_company(), "is_group": 0, "disabled": 0}, pluck="name")


def get_stock(item_codes):
	"""Sellable quantity per item code (on hand minus reserved for open sales orders)."""
	item_codes = list(set(item_codes))
	if not item_codes:
		return {}
	warehouses = get_web_warehouses()
	if not warehouses:
		return {}
	rows = frappe.db.sql(
		"""select item_code, sum(actual_qty - reserved_qty) as qty
		from `tabBin` where item_code in %(items)s and warehouse in %(wh)s group by item_code""",
		{"items": item_codes, "wh": warehouses},
		as_dict=True,
	)
	return {r.item_code: max(flt(r.qty), 0) for r in rows}


def stock_label(qty):
	s = get_settings()
	if qty <= 0:
		return {"in_stock": bool(s.allow_backorder), "label": "Out of stock" if not s.allow_backorder else "Available on order", "qty": 0}
	low = cint(s.low_stock_threshold)
	if low and qty <= low:
		return {"in_stock": True, "label": f"Only {int(qty)} left in stock", "qty": qty, "low": True}
	return {"in_stock": True, "label": "In stock", "qty": qty}


# ---------------------------------------------------------------- prices
def get_prices(item_codes):
	item_codes = list(set(item_codes))
	if not item_codes:
		return {}
	today = getdate(nowdate())
	rows = frappe.get_all(
		"Item Price",
		filters={"price_list": get_price_list(), "item_code": ["in", item_codes]},
		fields=["item_code", "price_list_rate", "valid_from", "valid_upto", "customer"],
		order_by="valid_from desc",
	)
	out = {}
	for r in rows:
		if r.customer or (r.valid_from and getdate(r.valid_from) > today) or (r.valid_upto and getdate(r.valid_upto) < today):
			continue
		out.setdefault(r.item_code, flt(r.price_list_rate))
	return out


# ---------------------------------------------------------------- catalog
def _load_catalog():
	items = frappe.get_all(
		"Item",
		filters={"disabled": 0, "kbs_show_on_website": 1, "variant_of": ["is", "not set"]},
		fields=[
			"name", "item_name", "item_group", "image", "has_variants", "brand", "creation",
			"kbs_slug", "kbs_regular_price", "kbs_categories", "kbs_gallery", "kbs_woo_id",
		],
		order_by="creation desc",
	)
	templates = [i.name for i in items if i.has_variants]
	variants = frappe.get_all(
		"Item",
		filters={"variant_of": ["in", templates or [""]], "disabled": 0},
		fields=["name", "variant_of", "image"],
	) if templates else []
	var_map = {}
	for v in variants:
		var_map.setdefault(v.variant_of, []).append(v.name)

	prices = get_prices([i.name for i in items] + [v.name for v in variants])
	out = []
	for i in items:
		codes = var_map.get(i.name, []) if i.has_variants else [i.name]
		ps = [prices[c] for c in codes if c in prices]
		gallery = [g.strip() for g in (i.kbs_gallery or "").splitlines() if g.strip()]
		if i.image and i.image not in gallery:
			gallery.insert(0, i.image)
		out.append(
			dict(
				item_code=i.name,
				name=i.item_name,
				slug=i.kbs_slug or slugify(i.item_name) + "-" + slugify(i.name),
				item_group=i.item_group,
				categories=[c.strip() for c in (i.kbs_categories or "").splitlines() if c.strip()] or [i.item_group],
				brand=i.brand,
				image=gallery[0] if gallery else None,
				hover_image=gallery[1] if len(gallery) > 1 else None,
				codes=codes,
				price=min(ps) if ps else 0,
				max_price=max(ps) if ps else 0,
				regular_price=flt(i.kbs_regular_price),
				# newest first; items imported from WooCommerce on the same day keep the old shop's order
				sort_key=f"{str(i.creation)[:10]}-{cint(i.kbs_woo_id):012d}-{i.creation}",
				has_variants=i.has_variants,
			)
		)
	return out


def get_catalog():
	cat = frappe.cache.get_value(CACHE_KEY)
	if cat is None:
		cat = _load_catalog()
		frappe.cache.set_value(CACHE_KEY, cat, expires_in_sec=CACHE_TTL)
	return cat


def with_stock(products):
	stock = get_stock([c for p in products for c in p["codes"]])
	for p in products:
		qty = sum(stock.get(c, 0) for c in p["codes"])
		p["stock"] = stock_label(qty)
		p["discount"] = (
			round((p["regular_price"] - p["price"]) * 100 / p["regular_price"])
			if p["regular_price"] and p["price"] and p["regular_price"] > p["price"]
			else 0
		)
		p["url"] = "/product/" + p["slug"]
		p["category_links"] = ", ".join(p["categories"])
	return products


def list_products(category=None, q=None, sort="latest", brand=None, in_stock_only=False, min_price=None, max_price=None):
	products = [dict(p) for p in get_catalog()]
	if category:
		cats = get_categories()
		groups = descendant_groups(cats, category)
		products = [p for p in products if groups.intersection(p["categories"] + [p["item_group"]])]
	if q:
		words = q.lower().split()
		products = [p for p in products if all(w in (p["name"] + " " + (p["brand"] or "")).lower() for w in words)]
	if brand:
		products = [p for p in products if p["brand"] == brand]
	if min_price:
		products = [p for p in products if p["price"] >= flt(min_price)]
	if max_price:
		products = [p for p in products if p["price"] <= flt(max_price)]
	products = with_stock(products)
	if in_stock_only:
		products = [p for p in products if p["stock"]["in_stock"]]
	if sort == "price":
		products.sort(key=lambda p: p["price"])
	elif sort == "price-desc":
		products.sort(key=lambda p: -p["price"])
	elif sort == "name":
		products.sort(key=lambda p: p["name"].lower())
	else:
		products.sort(key=lambda p: p["sort_key"], reverse=True)
	# in-stock products first, like WooCommerce "hide out of stock at the end"
	products.sort(key=lambda p: not p["stock"]["in_stock"])
	return products


def category_counts(cats):
	products = get_catalog()
	counts = {}
	for name in cats:
		groups = descendant_groups(cats, name)
		counts[name] = sum(1 for p in products if groups.intersection(p["categories"] + [p["item_group"]]))
	return counts


def get_product(slug):
	match = next((p for p in get_catalog() if p["slug"] == slug), None)
	if not match:
		return None
	p = with_stock([dict(match)])[0]
	doc = frappe.get_doc("Item", p["item_code"])
	p["description"] = doc.description
	p["short_description"] = doc.get("kbs_short_description")
	gallery = [g.strip() for g in (doc.get("kbs_gallery") or "").splitlines() if g.strip()]
	if doc.image and doc.image not in gallery:
		gallery.insert(0, doc.image)
	p["gallery"] = gallery

	p["attributes"] = []
	p["variants"] = []
	if doc.has_variants:
		attr_order = [a.attribute for a in doc.attributes]
		vrows = frappe.get_all(
			"Item Variant Attribute",
			filters={"parent": ["in", p["codes"]], "parenttype": "Item"},
			fields=["parent", "attribute", "attribute_value"],
		)
		prices = get_prices(p["codes"])
		stock = get_stock(p["codes"])
		images = dict(frappe.get_all("Item", filters={"name": ["in", p["codes"]]}, fields=["name", "image"], as_list=True))
		vmap = {}
		for r in vrows:
			vmap.setdefault(r.parent, {})[r.attribute] = r.attribute_value
		values = {a: [] for a in attr_order}
		for code in p["codes"]:
			attrs = vmap.get(code, {})
			for a in attr_order:
				if attrs.get(a) and attrs[a] not in values[a]:
					values[a].append(attrs[a])
			st = stock_label(stock.get(code, 0))
			p["variants"].append(
				dict(item_code=code, attributes=attrs, price=prices.get(code, p["price"]), stock=st,
				     image=images.get(code) if images.get(code) != doc.image else None)
			)
		swatches = get_swatch_colors()
		for a in attr_order:
			p["attributes"].append(
				dict(name=a, label="Color" if a == "Colour" else a,
				     values=[dict(value=v, color=swatches.get(v.lower()) if a == "Colour" else None) for v in values[a]])
			)
	return p


def related_products(product, limit=4):
	items = [x for x in list_products(category=product["item_group"]) if x["item_code"] != product["item_code"]]
	return items[:limit]


# ---------------------------------------------------------------- colours
BASIC_COLOURS = {
	"black": "#000000", "white": "#ffffff", "red": "#d32f2f", "green": "#7ed348", "blue": "#1e40c8", "yellow": "#fff94d",
	"pink": "#f6a6c1", "baby pink": "#f4c2c2", "peach": "#f7a08a", "purple": "#8a2be2", "maroon": "#800000",
	"deep maroon": "#5c0a04", "mint": "#7dd8c0", "sky blue": "#a8d4ea", "royal blue": "#1d3fb8", "navy": "#1b2a5c",
	"navy blue": "#1b2a5c", "grey": "#9e9e9e", "gray": "#9e9e9e", "brown": "#7b4a2a", "beige": "#e8d8b9", "orange": "#f58a1f",
	"mustard": "#d4a017", "olive": "#7a8132", "teal": "#14857f", "off white": "#f4f1e6", "cream": "#f6efd6", "gold": "#cfa64b",
	"silver": "#c0c0c0", "lilac": "#c8a2c8", "lavender": "#b9a7e0", "rust": "#b7410e", "magenta": "#c2185b", "sea green": "#2e8b57",
	"ferozi": "#30c5c0", "zinc": "#7f8c8d", "mauve": "#b784a7", "skin": "#e8c3a5", "plum": "#6e2d5a", "aqua": "#38d4e0",
	"rose": "#e8798f", "coral": "#ff7f6a", "turquoise": "#2ec4b6", "fawn": "#d6b48c", "tea pink": "#f4c4c8", "parrot": "#5fd149",
	"light green": "#9fe08a", "dark green": "#1f5f2c", "light blue": "#9cc9f0", "dark blue": "#1b2f78", "light pink": "#f8c6d6",
	"dark brown": "#4a2a17", "light brown": "#a7774f", "multi": "linear-gradient(135deg,#f9a42f,#ef5c25,#7e3ff2,#1e88e5)",
}


def get_swatch_colors():
	out = dict(BASIC_COLOURS)
	for row in frappe.get_all("Item Attribute Value", filters={"parent": "Colour"}, fields=["attribute_value", "abbr"]):
		v = row.attribute_value.lower()
		if v not in out:
			# try the last word, e.g. "Royal Blue Star" -> "blue"
			for w in reversed(v.split()):
				if w in out:
					out[v] = out[w]
					break
	return out


# ---------------------------------------------------------------- jinja context
def build_menu(settings):
	rows = settings.menu or []
	tops, by_label = [], {}
	for r in rows:
		if not r.parent_label:
			node = dict(label=r.label, link=r.link or "#", row=cint(r.row or 1), children=[])
			tops.append(node)
			by_label[r.label] = node
	for r in rows:
		if r.parent_label and r.parent_label in by_label:
			by_label[r.parent_label]["children"].append(dict(label=r.label, link=r.link or "#"))
	return tops


def update_website_context(context):
	try:
		s = get_settings()
	except frappe.DoesNotExistError:
		return
	context.kbs = frappe._dict(
		settings=s,
		menu=build_menu(s),
		currency_symbol="Rs",
		cart_url="/cart",
	)
	context.title = context.get("title") or s.site_name


def money(value):
	return "Rs" + frappe.utils.fmt_money(flt(value), precision=2).strip()


def to_json(value):
	return json.dumps(value, default=str).replace("</", "<\\/")


# ---------------------------------------------------------------- doc events
def set_item_slug(doc, method=None):
	if doc.variant_of or doc.get("kbs_slug"):
		return
	base = slugify(doc.item_name)
	slug, n = base, 2
	while frappe.db.exists("Item", {"kbs_slug": slug, "name": ["!=", doc.name]}):
		slug, n = f"{base}-{n}", n + 1
	doc.kbs_slug = slug


def set_item_group_slug(doc, method=None):
	if not doc.get("kbs_slug"):
		doc.kbs_slug = slugify(doc.item_group_name or doc.name)


_ASSET_VERSIONS = {}


def asset_url(path):
	"""/assets/karachi_studio/<path>?v=<file mtime>, so browsers fetch changed files right away."""
	import os

	if path not in _ASSET_VERSIONS:
		full = os.path.join(os.path.dirname(__file__), "public", path)
		try:
			_ASSET_VERSIONS[path] = str(int(os.path.getmtime(full)))
		except OSError:
			_ASSET_VERSIONS[path] = "1"
	return f"/assets/karachi_studio/{path}?v={_ASSET_VERSIONS[path]}"
