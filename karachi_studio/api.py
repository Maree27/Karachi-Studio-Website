"""Public (guest) endpoints used by the storefront JavaScript.

The cart lives in the shopper's browser (localStorage). These endpoints price
it from ERPNext, check live stock, and turn it into a Sales Order.
"""

import json

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit
from frappe.utils import add_days, cint, cstr, flt, nowdate, validate_email_address

from karachi_studio import shop


def _parse_items(items):
	if isinstance(items, str):
		items = json.loads(items or "[]")
	out = {}
	for row in items or []:
		code = cstr(row.get("item_code")).strip()
		qty = cint(row.get("qty"))
		if code and qty > 0:
			out[code] = out.get(code, 0) + min(qty, 50)
	return out


def _price_cart(items):
	"""Return priced cart lines straight from ERPNext (never trust browser prices)."""
	wanted = _parse_items(items)
	if not wanted:
		return [], 0
	rows = frappe.get_all(
		"Item",
		filters={"name": ["in", list(wanted)], "disabled": 0, "has_variants": 0},
		fields=["name", "item_name", "image", "variant_of", "stock_uom"],
	)
	parents = {r.variant_of for r in rows if r.variant_of}
	parent_info = {
		p.name: p
		for p in frappe.get_all(
			"Item", filters={"name": ["in", list(parents) or [""]]}, fields=["name", "image", "kbs_slug", "kbs_show_on_website"]
		)
	}
	own_info = {
		p.name: p
		for p in frappe.get_all("Item", filters={"name": ["in", list(wanted)]}, fields=["name", "kbs_slug", "kbs_show_on_website"])
	}
	prices = shop.get_prices(list(wanted))
	stock = shop.get_stock(list(wanted))
	attrs = {}
	for a in frappe.get_all(
		"Item Variant Attribute",
		filters={"parent": ["in", list(wanted)], "parenttype": "Item"},
		fields=["parent", "attribute", "attribute_value"],
	):
		attrs.setdefault(a.parent, []).append(f"{'Color' if a.attribute == 'Colour' else a.attribute}: {a.attribute_value}")

	settings = shop.get_settings()
	lines, total = [], 0
	for r in rows:
		parent = parent_info.get(r.variant_of) if r.variant_of else own_info.get(r.name)
		if not parent or not parent.kbs_show_on_website:
			continue
		rate = prices.get(r.name)
		if not rate:
			continue
		available = stock.get(r.name, 0)
		qty = wanted[r.name]
		lines.append(
			dict(
				item_code=r.name,
				item_name=r.item_name,
				variant=", ".join(attrs.get(r.name, [])),
				image=r.image or (parent.get("image") if r.variant_of else None),
				url="/product/" + (parent.kbs_slug or ""),
				qty=qty,
				rate=rate,
				amount=rate * qty,
				available=available,
				stock_ok=bool(settings.allow_backorder) or available >= qty,
				uom=r.stock_uom,
			)
		)
		total += rate * qty
	return lines, total


def _shipping(subtotal):
	s = shop.get_settings()
	if s.free_shipping_above and subtotal >= flt(s.free_shipping_above):
		return 0
	return flt(s.shipping_charge)


@frappe.whitelist(allow_guest=True)
def get_cart(items=None):
	lines, subtotal = _price_cart(items)
	shipping = _shipping(subtotal) if lines else 0
	s = shop.get_settings()
	return dict(
		lines=lines,
		subtotal=subtotal,
		shipping=shipping,
		total=subtotal + shipping,
		payment_methods=[m for m, on in (("Cash on Delivery", s.enable_cod), ("Bank Transfer", s.enable_bank_transfer)) if on],
	)


@frappe.whitelist(allow_guest=True)
def get_variant_stock(item_codes=None):
	if isinstance(item_codes, str):
		item_codes = json.loads(item_codes)
	stock = shop.get_stock(item_codes or [])
	return {c: shop.stock_label(stock.get(c, 0)) for c in item_codes or []}


@frappe.whitelist(allow_guest=True)
def search(q=None):
	q = cstr(q).strip()
	if len(q) < 2:
		return []
	return [
		dict(name=p["name"], url=p["url"], image=p["image"], price=p["price"])
		for p in shop.list_products(q=q)[:8]
	]


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=10, seconds=60 * 60)
def place_order(items=None, customer=None, payment_method=None):
	if isinstance(customer, str):
		customer = json.loads(customer or "{}")
	customer = frappe._dict(customer or {})
	for field, label in (("full_name", "Full name"), ("phone", "Phone"), ("address", "Address"), ("city", "City")):
		if not cstr(customer.get(field)).strip():
			frappe.throw(_("{0} is required").format(label))
	if customer.email:
		validate_email_address(customer.email, throw=True)
	phone = "".join(ch for ch in cstr(customer.phone) if ch.isdigit() or ch == "+")
	if len(phone) < 10:
		frappe.throw(_("Please enter a valid phone number"))

	lines, subtotal = _price_cart(items)
	if not lines:
		frappe.throw(_("Your cart is empty"))
	short = [l for l in lines if not l["stock_ok"]]
	if short:
		frappe.throw(
			_("Sorry, not enough stock for: {0}").format(
				", ".join(f"{l['item_name']} (available {int(l['available'])})" for l in short)
			)
		)

	s = shop.get_settings()
	allowed = [m for m, on in (("Cash on Delivery", s.enable_cod), ("Bank Transfer", s.enable_bank_transfer)) if on]
	if payment_method not in allowed:
		payment_method = allowed[0] if allowed else "Cash on Delivery"

	# ERPNext checks read access on Items, Customers etc. while building the order,
	# which a website visitor (Guest) does not have: build it as Administrator.
	user = frappe.session.user
	frappe.set_user("Administrator")
	try:
		return _create_order(lines, subtotal, customer, phone, payment_method, s)
	finally:
		frappe.set_user(user)


def _create_order(lines, subtotal, customer, phone, payment_method, s):
	company = shop.get_company()
	cust = _get_or_create_customer(customer, phone)
	address = _create_address(cust, customer, phone)
	contact = _get_or_create_contact(cust, customer, phone)

	warehouses = shop.get_web_warehouses()
	stock_by_wh = _stock_by_warehouse([l["item_code"] for l in lines], warehouses)
	default_wh = (s.warehouse if s.warehouse and not frappe.db.get_value("Warehouse", s.warehouse, "is_group") else None) or (
		warehouses[0] if warehouses else None
	)
	delivery = add_days(nowdate(), cint(s.delivery_days) or 5)

	so = frappe.new_doc("Sales Order")
	so.update(
		dict(
			company=company,
			customer=cust,
			order_type="Shopping Cart",
			transaction_date=nowdate(),
			delivery_date=delivery,
			selling_price_list=shop.get_price_list(),
			currency=shop.get_currency(),
			customer_address=address,
			shipping_address_name=address,
			contact_person=contact,
			kbs_payment_method=payment_method,
			kbs_order_notes=cstr(customer.notes)[:1000],
			kbs_web_order=1,
		)
	)
	for l in lines:
		so.append(
			"items",
			dict(
				item_code=l["item_code"],
				qty=l["qty"],
				rate=l["rate"],
				delivery_date=delivery,
				warehouse=_best_warehouse(stock_by_wh.get(l["item_code"], {}), l["qty"]) or default_wh,
			),
		)
	shipping = _shipping(subtotal)
	if shipping and s.shipping_account:
		so.append(
			"taxes",
			dict(charge_type="Actual", account_head=s.shipping_account, description="Delivery charges", tax_amount=shipping),
		)
	so.flags.ignore_permissions = True
	so.insert(ignore_permissions=True)
	if cint(s.submit_orders):
		so.submit()
	frappe.db.commit()

	shop.clear_shop_cache()
	return dict(
		order=so.name,
		grand_total=so.grand_total,
		payment_method=payment_method,
		bank_details=s.bank_details if payment_method == "Bank Transfer" else None,
		redirect=f"/order-received?order={so.name}&key={_order_key(so.name)}",
	)


def _order_key(name):
	return frappe.utils.sha256_hash(name + frappe.local.conf.get("encryption_key", frappe.local.site))[:16]


def get_order_for_page(name, key):
	if not name or key != _order_key(name):
		return None
	so = frappe.get_doc("Sales Order", name)
	return so


def _stock_by_warehouse(codes, warehouses):
	if not codes or not warehouses:
		return {}
	rows = frappe.db.sql(
		"""select item_code, warehouse, actual_qty - reserved_qty as qty from `tabBin`
		where item_code in %(c)s and warehouse in %(w)s""",
		{"c": codes, "w": warehouses},
		as_dict=True,
	)
	out = {}
	for r in rows:
		out.setdefault(r.item_code, {})[r.warehouse] = flt(r.qty)
	return out


def _best_warehouse(by_wh, qty):
	if not by_wh:
		return None
	enough = [w for w, q in by_wh.items() if q >= qty]
	return enough[0] if enough else max(by_wh, key=by_wh.get)


def _get_or_create_customer(c, phone):
	existing = frappe.db.get_value("Customer", {"mobile_no": phone}, "name") or frappe.db.get_value(
		"Contact Phone", {"phone": phone, "parenttype": "Contact"}, "parent"
	)
	if existing and frappe.db.exists("Customer", existing):
		return existing
	if existing:  # a contact matched: use its linked customer
		link = frappe.db.get_value(
			"Dynamic Link", {"parenttype": "Contact", "parent": existing, "link_doctype": "Customer"}, "link_name"
		)
		if link:
			return link
	s = shop.get_settings()
	cust = frappe.new_doc("Customer")
	cust.update(
		dict(
			customer_name=cstr(c.full_name).strip()[:140],
			customer_type="Individual",
			customer_group=s.customer_group
			or frappe.db.get_single_value("Selling Settings", "customer_group")
			or frappe.db.get_value("Customer Group", {"is_group": 0}, "name"),
			territory=s.territory
			or frappe.db.get_single_value("Selling Settings", "territory")
			or frappe.db.get_value("Territory", {"is_group": 0}, "name"),
		)
	)
	cust.flags.ignore_mandatory = True
	cust.insert(ignore_permissions=True)
	frappe.db.set_value("Customer", cust.name, "mobile_no", phone, update_modified=False)
	if c.email:
		frappe.db.set_value("Customer", cust.name, "email_id", c.email, update_modified=False)
	return cust.name


def _create_address(customer, c, phone):
	addr = frappe.new_doc("Address")
	addr.update(
		dict(
			address_title=cstr(c.full_name)[:100],
			address_type="Shipping",
			address_line1=cstr(c.address)[:240],
			city=cstr(c.city)[:100],
			state=cstr(c.get("state"))[:100] or None,
			country=frappe.db.get_value("Company", shop.get_company(), "country") or "Pakistan",
			phone=phone,
			email_id=c.email or None,
		)
	)
	addr.append("links", dict(link_doctype="Customer", link_name=customer))
	addr.insert(ignore_permissions=True)
	return addr.name


def _get_or_create_contact(customer, c, phone):
	name = frappe.db.get_value(
		"Dynamic Link", {"parenttype": "Contact", "link_doctype": "Customer", "link_name": customer}, "parent"
	)
	if name:
		return name
	parts = cstr(c.full_name).strip().split(" ", 1)
	contact = frappe.new_doc("Contact")
	contact.update(dict(first_name=parts[0][:100], last_name=parts[1][:100] if len(parts) > 1 else None))
	contact.append("phone_nos", dict(phone=phone, is_primary_mobile_no=1))
	if c.email:
		contact.append("email_ids", dict(email_id=c.email, is_primary=1))
	contact.append("links", dict(link_doctype="Customer", link_name=customer))
	contact.insert(ignore_permissions=True)
	return contact.name
