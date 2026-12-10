app_name = "karachi_studio"
app_title = "Karachi Studio"
app_publisher = "Karachi Brand Studio"
app_description = "Online store for Karachi Brand Studio, powered by ERPNext stock and items"
app_email = "karachibrandstudio@gmail.com"
app_license = "mit"
required_apps = ["frappe/erpnext"]

# ------------------------------------------------------------------ website
home_page = "home"

# every website page (shop pages, Web Pages, login, contact) gets the store header/footer
base_template = "karachi_studio/templates/kbs_base.html"

# kbs.css / kbs.js are linked from kbs_base.html with a version stamp (see shop.asset_url),
# because Frappe serves /assets with a one-year cache.

website_route_rules = [
	{"from_route": "/product-category/<path:category_path>", "to_route": "product-category"},
	{"from_route": "/product/<product_slug>", "to_route": "product"},
]

website_redirects = [
	{"source": "/my-account", "target": "/login"},
	{"source": "/unstitched-formal", "target": "/product-category/unstitched-formals"},
	{"source": "/ready-to-wear", "target": "/product-category/ready-to-wear"},
	{"source": "/mens-wear", "target": "/product-category/mens-wear"},
]

update_website_context = "karachi_studio.shop.update_website_context"

# ------------------------------------------------------------------ install
after_install = "karachi_studio.setup.after_install"
after_migrate = "karachi_studio.setup.after_migrate"

fixtures = [
	{"dt": "Custom Field", "filters": [["name", "like", "%-kbs_%"]]},
]

# ------------------------------------------------------------------ cache
doc_events = {
	"Item": {"validate": "karachi_studio.shop.set_item_slug", "on_update": "karachi_studio.shop.clear_shop_cache"},
	"Item Price": {"on_update": "karachi_studio.shop.clear_shop_cache"},
	"Item Group": {"validate": "karachi_studio.shop.set_item_group_slug", "on_update": "karachi_studio.shop.clear_shop_cache"},
	"Storefront Settings": {"on_update": "karachi_studio.shop.clear_shop_cache"},
}

jinja = {"methods": ["karachi_studio.shop.money", "karachi_studio.shop.asset_url"]}
