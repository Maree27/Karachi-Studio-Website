import frappe

DEFAULT_MENU = [
	# label, link, parent, row
	("Women", "/product-category/women", None, 1),
	("Wirsa By Zainab", "/product-category/wirsa-by-zainab", "Women", 1),
	("Mehru Collection By Mahnur", "/product-category/summer/mehru-collection-by-mahnur", "Women", 1),
	("Safa Iman Khaddar", "/product-category/safa-iman-khaddar", "Women", 1),
	("Parishay", "/product-category/summer/parishay", "Women", 1),
	("Jacquard Khaddar", "/product-category/jacquard-khaddar", "Women", 1),
	("Unstitched Formal", "/product-category/unstitched-formals", None, 1),
	("Home Fashion-Flat", "/", None, 1),
	("Summer", "/product-category/summer", None, 1),
	("Mehru Collection By Mahnur", "/product-category/summer/mehru-collection-by-mahnur", "Summer", 1),
	("Stitche Formal", "/shop", None, 1),
	("Ready To Wear", "/product-category/ready-to-wear", None, 1),
	("Mens Wear", "/product-category/mens-wear", None, 1),
	("Hit Articles", "/shop?sort=latest", None, 1),
	("Our Profile", "/our-profile", None, 2),
	("Bank Details", "/bank-details", None, 2),
	("Customer Service", "/customer-service", None, 2),
]


def after_install():
	seed_settings()


def after_migrate():
	if not frappe.db.get_single_value("Storefront Settings", "company"):
		seed_settings()


def seed_settings():
	s = frappe.get_single("Storefront Settings")
	if not s.company:
		s.company = frappe.defaults.get_global_default("company") or frappe.db.get_value("Company", {}, "name")
	if not s.price_list:
		s.price_list = "Standard Selling"
	if not s.menu:
		for label, link, parent, row in DEFAULT_MENU:
			s.append("menu", dict(label=label, link=link, parent_label=parent, row=str(row)))
	s.flags.ignore_mandatory = True
	s.save(ignore_permissions=True)
	frappe.db.commit()
