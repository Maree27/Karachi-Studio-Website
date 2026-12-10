import frappe

from karachi_studio import shop

no_cache = 1


def get_context(context):
	s = shop.get_settings()
	cats = shop.get_categories()
	counts = shop.category_counts(cats)

	context.no_header = 1
	context.no_breadcrumbs = 1
	context.full_width = 1
	context.title = s.site_name or "Karachi Brand Studio"
	context.body_class = "kbs-page kbs-home"

	context.slides = s.hero_slides or []

	banners = []
	for b in s.home_banners or []:
		c = cats.get(b.item_group)
		if c:
			banners.append(dict(cat=c, image=b.image or c.kbs_image, label=b.label or c.name, count=counts.get(c.name, 0), hide_caption=b.hide_caption))
	context.banners = banners

	tiles = []
	for t in s.brand_tiles or []:
		c = cats.get(t.item_group)
		if c:
			tiles.append(dict(cat=c, image=t.image or c.kbs_image, label=t.label or c.name))
	context.brand_tiles = tiles
	context.featured = (
		shop.list_products(category=s.featured_item_group)[: s.featured_count or 3] if s.featured_item_group else []
	)
	context.new_arrivals = shop.list_products()[: s.new_arrivals_count or 8] if s.show_new_arrivals else []
	context.settings = s
