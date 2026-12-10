import json, os, sys
root = sys.argv[1]
MOD = "Karachi Studio"
TS = "2026-12-10 12:00:00.000000"

def scrub(n): return n.lower().replace(" ", "_")

def f(fieldname, fieldtype, label=None, **kw):
    d = {"fieldname": fieldname, "fieldtype": fieldtype}
    if label: d["label"] = label
    d.update(kw); return d

def doctype(name, fields, single=False, table=False, perms=True, **kw):
    d = {
        "actions": [], "creation": TS, "modified": TS, "modified_by": "Administrator", "owner": "Administrator",
        "doctype": "DocType", "name": name, "module": MOD, "engine": "InnoDB",
        "custom": 0, "issingle": int(single), "istable": int(table), "editable_grid": 1 if table else 0,
        "field_order": [x["fieldname"] for x in fields], "fields": fields,
        "links": [], "sort_field": "modified", "sort_order": "DESC", "states": [], "track_changes": 0 if table else 1,
        "permissions": [] if table else [
            {"role": "System Manager", "read": 1, "write": 1, "create": 1, "delete": 1 if not single else 0, "print": 1, "email": 1, "share": 1},
            {"role": "Website Manager", "read": 1, "write": 1, "create": 1, "delete": 1 if not single else 0},
        ],
    }
    d.update(kw)
    path = os.path.join(root, "doctype", scrub(name))
    os.makedirs(path, exist_ok=True)
    open(os.path.join(path, "__init__.py"), "w").close()
    json.dump(d, open(os.path.join(path, scrub(name) + ".json"), "w"), indent=1, ensure_ascii=False)
    cls = name.replace(" ", "")
    open(os.path.join(path, scrub(name) + ".py"), "w").write(
        "# Copyright (c) 2026, Karachi Brand Studio\n# For license information, please see license.txt\n\n"
        "from frappe.model.document import Document\n\n\n"
        f"class {cls}(Document):\n\tpass\n")

doctype("Storefront Hero Slide", [
    f("image", "Attach Image", "Background Image", reqd=1, in_list_view=1),
    f("kicker", "Data", "Small Title Above Heading"),
    f("heading", "Data", "Heading", in_list_view=1),
    f("subheading", "Small Text", "Sub Heading", in_list_view=1),
    f("button_label", "Data", "Button Label", default="SHOP COLLECTION"),
    f("button_link", "Data", "Button Link", in_list_view=1),
], table=True)

doctype("Storefront Home Banner", [
    f("item_group", "Link", "Category", options="Item Group", reqd=1, in_list_view=1),
    f("label", "Data", "Label", in_list_view=1, description="Defaults to the category name"),
    f("image", "Attach Image", "Image", in_list_view=1, description="Defaults to the category image"),
    f("hide_caption", "Check", "Hide Name And Count", description="Tick when the picture already shows the title"),
], table=True)

doctype("Storefront Brand Tile", [
    f("item_group", "Link", "Category", options="Item Group", reqd=1, in_list_view=1),
    f("label", "Data", "Label", in_list_view=1),
    f("image", "Attach Image", "Image", in_list_view=1),
], table=True)

doctype("Storefront Menu Item", [
    f("label", "Data", "Label", reqd=1, in_list_view=1),
    f("link", "Data", "Link", in_list_view=1, description="e.g. /product-category/women or /bank-details"),
    f("parent_label", "Data", "Parent Menu", in_list_view=1, description="Label of the top menu item this goes under. Leave blank for a top-level item."),
    f("row", "Select", "Header Row", options="1\n2", default="1", in_list_view=1),
], table=True)

doctype("Storefront Settings", [
    f("branding_tab", "Tab Break", "Branding"),
    f("logo", "Attach Image", "Logo"),
    f("site_name", "Data", "Store Name", default="Karachi Brand Studio"),
    f("tagline", "Small Text", "Tagline", default="Step Into A Realm Where Dreams Are Stitched Into Reality With Karachi Brand Studio!"),
    f("cb1", "Column Break"),
    f("primary_color", "Color", "Primary Colour", default="#F9A42F"),
    f("accent_color", "Color", "Accent Colour (hero button)", default="#EF5C25"),
    f("announcement", "Data", "Announcement Bar", description="Optional strip shown above the header"),

    f("menu_tab", "Tab Break", "Menu"),
    f("menu", "Table", "Header Menu", options="Storefront Menu Item"),

    f("home_tab", "Tab Break", "Home Page"),
    f("hero_slides", "Table", "Hero Slider", options="Storefront Hero Slide"),
    f("home_banners", "Table", "Category Banners", options="Storefront Home Banner"),
    f("banner_strip_text", "Data", "Strip Text Between Banner Rows", default="🎉 FLAT 20% OFF on all Formal Unstitched Collections — Limited Time Only!"),
    f("app_section", "Section Break", "App Banner"),
    f("app_strip_text", "Data", "Strip Text", default="🎉 ORDER FROM OUR APP TOO!!"),
    f("app_title", "Data", "Title", default="YOU CAN NOW"),
    f("app_text", "Small Text", "Text", default="Download our official app and enjoy a faster, easier shopping experience."),
    f("app_link", "Data", "Download Link"),
    f("app_image", "Attach Image", "Background Image"),
    f("brands_section", "Section Break", "Best Selling Brands"),
    f("brands_title", "Data", "Section Title", default="Shop By Our Best Selling Brands"),
    f("brand_tiles", "Table", "Brand Tiles (left column)", options="Storefront Brand Tile"),
    f("featured_item_group", "Link", "Featured Products From", options="Item Group"),
    f("featured_count", "Int", "Number of Featured Products", default="3"),
    f("new_section", "Section Break", "New Arrivals"),
    f("show_new_arrivals", "Check", "Show New Arrivals Grid", default="1"),
    f("new_arrivals_title", "Data", "Title", default="New Arrivals"),
    f("new_arrivals_count", "Int", "Number of Products", default="8"),

    f("shop_tab", "Tab Break", "Shop & Stock"),
    f("company", "Link", "Company", options="Company"),
    f("price_list", "Link", "Selling Price List", options="Price List", default="Standard Selling"),
    f("warehouse", "Link", "Website Stock Warehouse", options="Warehouse",
      description="Stock shown on the website comes from this warehouse and its children. Leave blank to use every warehouse of the company."),
    f("cb2", "Column Break"),
    f("low_stock_threshold", "Int", "Show 'Only X left' At Or Below", default="5"),
    f("allow_backorder", "Check", "Allow Orders When Out Of Stock"),
    f("products_per_page", "Int", "Products Per Page", default="24"),

    f("checkout_tab", "Tab Break", "Checkout"),
    f("customer_group", "Link", "Customer Group For Web Customers", options="Customer Group"),
    f("territory", "Link", "Territory", options="Territory"),
    f("submit_orders", "Check", "Submit Sales Orders Automatically", default="1",
      description="Submitted orders reserve stock, so the website stock drops straight away."),
    f("delivery_days", "Int", "Delivery Days", default="5"),
    f("cb3", "Column Break"),
    f("shipping_charge", "Currency", "Delivery Charge"),
    f("free_shipping_above", "Currency", "Free Delivery Above"),
    f("shipping_account", "Link", "Delivery Charge Account", options="Account"),
    f("pay_section", "Section Break", "Payment Methods"),
    f("enable_cod", "Check", "Cash On Delivery", default="1"),
    f("enable_bank_transfer", "Check", "Bank Transfer", default="1"),
    f("bank_details", "Text Editor", "Bank Details", description="Shown on the Bank Details page and to customers who pick bank transfer"),

    f("footer_tab", "Tab Break", "Footer & Contact"),
    f("address", "Small Text", "Address", default="13-F main boulevard, Gulshan Ravi Lahore, Pakistan"),
    f("phone", "Data", "Phone", default="0329 0109999"),
    f("email", "Data", "Email", default="karachibrandstudio@gmail.com"),
    f("whatsapp", "Data", "WhatsApp Number", description="International format, e.g. 923290109999"),
    f("cb4", "Column Break"),
    f("facebook", "Data", "Facebook URL"),
    f("instagram", "Data", "Instagram URL"),
    f("tiktok", "Data", "TikTok URL"),
    f("map_embed", "Small Text", "Find Us Map Embed URL", description="Google Maps embed URL for the 'Find Us' block"),
    f("copyright", "Data", "Copyright Text", default="All Rights Reserved @ Karachi Brand Studio"),
    f("about_html", "Text Editor", "Our Profile Page Content"),
], single=True)
print("ok")
