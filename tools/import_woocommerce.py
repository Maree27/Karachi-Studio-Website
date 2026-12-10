#!/usr/bin/env python3
"""Import the Karachi Brand Studio WooCommerce catalog into ERPNext.

Reads the public WooCommerce Store API and creates in ERPNext:
  * Item Groups mirroring the WooCommerce category tree
  * Brands, Colour/Size attribute values
  * One template Item per product, with a variant per colour (and size)
  * Item Prices in "Standard Selling" (sale price) plus the regular price
    in the custom field kbs_regular_price
  * Product images uploaded to ERPNext and listed in kbs_gallery

Safe to re-run: anything already present is updated, not duplicated.

Usage:
  ERP_URL=http://erp.example.com ERP_KEY=... ERP_SECRET=... \
  python3 tools/import_woocommerce.py --src https://karachibrandstudio.com
"""
import argparse, html, json, os, re, sys, time, urllib.parse
import requests

ap = argparse.ArgumentParser()
ap.add_argument("--src", default="https://karachibrandstudio.com")
ap.add_argument("--cache", default="/tmp/kbs-cache")
ap.add_argument("--skip-images", action="store_true")
ap.add_argument("--only", type=int, nargs="*", help="WooCommerce product ids")
ap.add_argument("--categories-only", action="store_true", help="only (re)import categories and their images")
args = ap.parse_args()

ERP = os.environ["ERP_URL"].rstrip("/")
S = requests.Session()
S.headers["Authorization"] = f"token {os.environ['ERP_KEY']}:{os.environ['ERP_SECRET']}"
S.headers["Accept"] = "application/json"
COMPANY = os.environ.get("ERP_COMPANY", "Karachi Brand Studio")
WAREHOUSE = os.environ.get("ERP_WAREHOUSE", "Stores - KBS")
PRICE_LIST = "Standard Selling"
os.makedirs(args.cache, exist_ok=True)


def log(*a):
    print(*a, flush=True)


def erp(method, path, **kw):
    for attempt in range(4):
        r = S.request(method, ERP + path, timeout=120, **kw)
        if r.status_code < 500 or attempt == 3:
            break
        time.sleep(2 * (attempt + 1))
    if r.status_code >= 400:
        raise RuntimeError(f"{method} {path} -> {r.status_code}: {r.text[:800]}")
    return r.json()


def res(doctype):
    return "/api/resource/" + urllib.parse.quote(doctype)


def exists(doctype, name):
    r = S.get(ERP + res(doctype) + "/" + urllib.parse.quote(name, safe=""), timeout=60)
    return r.json()["data"] if r.status_code == 200 else None


def upsert(doctype, name, data):
    cur = exists(doctype, name)
    if cur is None:
        return erp("POST", res(doctype), json=data)["data"]
    changed = {k: v for k, v in data.items() if not isinstance(v, list) and cur.get(k) != v}
    if changed:
        return erp("PUT", res(doctype) + "/" + urllib.parse.quote(name, safe=""), json=changed)["data"]
    return cur


def get_all(doctype, fields, filters=None):
    p = {"fields": json.dumps(fields), "limit_page_length": 0}
    if filters:
        p["filters"] = json.dumps(filters)
    return erp("GET", res(doctype), params=p)["data"]


def store(path):
    cache = os.path.join(args.cache, re.sub(r"\W+", "_", path) + ".json")
    if os.path.exists(cache):
        return json.load(open(cache))
    out, page = [], 1
    while True:
        r = requests.get(f"{args.src}/wp-json/wc/store/v1/{path}", params={"per_page": 100, "page": page}, timeout=60)
        r.raise_for_status()
        out += r.json()
        if page >= int(r.headers.get("X-WP-TotalPages", 1)):
            break
        page += 1
    json.dump(out, open(cache, "w"))
    return out


def clean(s):
    return html.unescape(s or "").strip()


# ---------------------------------------------------------------- custom fields
CUSTOM_FIELDS = [
    dict(fieldname="kbs_web_section", label="Website", fieldtype="Section Break", insert_after="description", collapsible=1),
    dict(fieldname="kbs_show_on_website", label="Show on Website", fieldtype="Check", default="1", insert_after="kbs_web_section"),
    dict(fieldname="kbs_slug", label="Website Slug", fieldtype="Data", insert_after="kbs_show_on_website", unique=0),
    dict(fieldname="kbs_regular_price", label="Regular Price (before sale)", fieldtype="Currency", insert_after="kbs_slug"),
    dict(fieldname="kbs_categories", label="Website Categories", fieldtype="Small Text", insert_after="kbs_regular_price",
         description="One Item Group per line. The product is listed in each of these categories."),
    dict(fieldname="kbs_col_break", fieldtype="Column Break", insert_after="kbs_categories"),
    dict(fieldname="kbs_woo_id", label="WooCommerce ID", fieldtype="Int", insert_after="kbs_col_break", read_only=1),
    dict(fieldname="kbs_short_description", label="Short Description", fieldtype="Text Editor", insert_after="kbs_woo_id"),
    dict(fieldname="kbs_gallery", label="Gallery Image URLs", fieldtype="Long Text", insert_after="kbs_short_description",
         description="One image URL per line, in display order."),
]


GROUP_FIELDS = [
    dict(fieldname="kbs_web_section", label="Website", fieldtype="Section Break", insert_after="image", collapsible=1),
    dict(fieldname="kbs_show_in_website", label="Show on Website", fieldtype="Check", default="1", insert_after="kbs_web_section"),
    dict(fieldname="kbs_slug", label="Website Slug", fieldtype="Data", insert_after="kbs_show_in_website",
         description="Used in the address, e.g. /product-category/women"),
    dict(fieldname="kbs_sort", label="Sort Order", fieldtype="Int", insert_after="kbs_slug"),
    dict(fieldname="kbs_image", label="Category Image", fieldtype="Attach Image", insert_after="kbs_sort"),
]

ORDER_FIELDS = [
    dict(fieldname="kbs_web_section", label="Website Order", fieldtype="Section Break", insert_after="terms", collapsible=1),
    dict(fieldname="kbs_web_order", label="Placed On Website", fieldtype="Check", insert_after="kbs_web_section", read_only=1, in_standard_filter=1),
    dict(fieldname="kbs_payment_method", label="Payment Method", fieldtype="Select", options="\nCash on Delivery\nBank Transfer",
         insert_after="kbs_web_order", in_list_view=1, in_standard_filter=1),
    dict(fieldname="kbs_order_notes", label="Customer Notes", fieldtype="Small Text", insert_after="kbs_payment_method", read_only=1),
]


def ensure_custom_fields():
    for dt, fields in (("Item", CUSTOM_FIELDS), ("Item Group", GROUP_FIELDS), ("Sales Order", ORDER_FIELDS)):
        for f in fields:
            name = f"{dt}-{f['fieldname']}"
            if not exists("Custom Field", name):
                erp("POST", res("Custom Field"), json=dict(dt=dt, **f))
                log("custom field", name)


# ---------------------------------------------------------------- item groups
def import_categories(cats):
    by_id = {c["id"]: c for c in cats}
    has_children = {c["parent"] for c in cats}
    existing = {g["name"].lower(): g["name"] for g in get_all("Item Group", ["name"])}
    names = {}
    for c in cats:
        nm = clean(c["name"])
        names[c["id"]] = existing.get(nm.lower(), nm)

    def depth(c):
        return 0 if not c["parent"] else 1 + depth(by_id[c["parent"]])

    for c in sorted(cats, key=depth):
        name = names[c["id"]]
        parent = names[c["parent"]] if c["parent"] else "All Item Groups"
        data = dict(item_group_name=name, parent_item_group=parent, is_group=1 if c["id"] in has_children else 0)
        cur = exists("Item Group", name)
        if cur and cur["is_group"] and not data["is_group"]:
            data["is_group"] = 1  # keep groups that already hold child groups
        data["kbs_slug"] = c["slug"]
        upsert("Item Group", name, data)
        img = (c.get("image") or {}).get("src")
        if img and not args.skip_images:
            cur = exists("Item Group", name)
            if not cur.get("kbs_image"):
                url = upload_file("Item Group", name, img)
                if url:
                    erp("PUT", res("Item Group") + "/" + urllib.parse.quote(name, safe=""), json={"kbs_image": url})
        log("item group", name, "<", parent)
    return names, {c["id"]: depth(c) for c in cats}


# ---------------------------------------------------------------- attributes
SIZE_MAP = {"xs": "Extra Small", "s": "Small", "m": "Medium", "l": "Large", "xl": "Extra Large"}


def ensure_attribute_values(attr, values):
    doc = erp("GET", res("Item Attribute") + "/" + attr)["data"]
    have = {v["attribute_value"].lower(): v for v in doc["item_attribute_values"]}
    abbrs = {v["abbr"] for v in doc["item_attribute_values"]}
    rows = [dict(attribute_value=v["attribute_value"], abbr=v["abbr"]) for v in doc["item_attribute_values"]]
    added = False
    for val in values:
        if val.lower() in have:
            continue
        ab = re.sub(r"[^A-Z0-9]+", "-", val.upper()).strip("-")[:20] or "X"
        base, n = ab, 2
        while ab in abbrs:
            ab, n = f"{base}{n}", n + 1
        abbrs.add(ab)
        rows.append(dict(attribute_value=val, abbr=ab))
        have[val.lower()] = rows[-1]
        added = True
    if added:
        erp("PUT", res("Item Attribute") + "/" + attr, json={"item_attribute_values": rows})
        log("attribute", attr, "now has", len(rows), "values")
    return {k: v["abbr"] for k, v in have.items()}


# ---------------------------------------------------------------- images
def pick_src(img):
    best = None
    for part in (img.get("srcset") or "").split(","):
        bits = part.strip().split(" ")
        if len(bits) == 2 and bits[1].endswith("w"):
            w = int(bits[1][:-1])
            if 600 <= w <= 1200 and (best is None or abs(w - 768) < abs(best[0] - 768)):
                best = (w, bits[0])
    return best[1] if best else img["src"]


def upload_file(doctype, docname, src, fname=None):
    fname = fname or os.path.basename(urllib.parse.urlparse(src).path)
    try:
        r = requests.get(src, timeout=120)
    except requests.RequestException as e:
        log("  image failed", e, src)
        return None
    if r.status_code != 200:
        log("  image failed", r.status_code, src)
        return None
    up = S.post(ERP + "/api/method/upload_file", timeout=300, files={"file": (fname, r.content)},
                data={"doctype": doctype, "docname": docname, "is_private": "0", "folder": "Home/Attachments"})
    if up.status_code != 200:
        log("  upload failed", up.status_code, up.text[:300])
        return None
    return up.json()["message"]["file_url"]


def upload_images(item_code, images):
    attached = {f["file_name"]: f["file_url"] for f in get_all(
        "File", ["file_name", "file_url"], [["attached_to_doctype", "=", "Item"], ["attached_to_name", "=", item_code]])}
    urls = []
    for img in images:
        src = pick_src(img)
        fname = f"{item_code}-{os.path.basename(urllib.parse.urlparse(src).path)}"
        if fname in attached:
            urls.append(attached[fname])
            continue
        try:
            r = requests.get(src, timeout=120)
        except requests.RequestException as e:
            log("  image failed", e, src)
            continue
        if r.status_code != 200:
            log("  image failed", r.status_code, src)
            continue
        up = S.post(ERP + "/api/method/upload_file", timeout=300,
                    files={"file": (fname, r.content)},
                    data={"doctype": "Item", "docname": item_code, "is_private": "0", "folder": "Home/Attachments"})
        if up.status_code != 200:
            log("  upload failed", up.status_code, up.text[:300])
            continue
        urls.append(up.json()["message"]["file_url"])
        time.sleep(0.3)
    return urls


# ---------------------------------------------------------------- products
def main():
    ensure_custom_fields()
    cats = store("products/categories")
    group_names, depth = import_categories(cats)
    if args.categories_only:
        return
    prods = store("products")
    if args.only:
        prods = [p for p in prods if p["id"] in args.only]

    colours, sizes = set(), set()
    for p in prods:
        for a in p["attributes"]:
            for t in a["terms"]:
                (colours if a["name"] == "Color" else sizes).add(clean(t["name"]))
    colour_abbr = ensure_attribute_values("Colour", sorted(colours))
    size_abbr = ensure_attribute_values("Size", sorted(SIZE_MAP.get(s.lower(), s) for s in sizes))

    for brand in sorted({clean(b["name"]) for p in prods for b in p.get("brands", [])}):
        upsert("Brand", brand, {"brand": brand})

    for p in prods:
        code = f"KBS-{p['id']}"
        name = clean(p["name"])[:140]
        cat_ids = [c["id"] for c in p["categories"]]
        primary = max(cat_ids, key=lambda i: (depth.get(i, 0), i != 160)) if cat_ids else None
        groups = [group_names[i] for i in cat_ids if i in group_names]
        price = int(p["prices"]["price"] or 0) / 100
        regular = int(p["prices"]["regular_price"] or 0) / 100
        terms = {a["name"]: {t["slug"]: clean(t["name"]) for t in a["terms"]} for a in p["attributes"]}
        variable = p["type"] == "variable" and p["variations"]
        attr_names = [a["name"] for a in p["attributes"] if a.get("has_variations")] if variable else []

        base = dict(
            item_code=code, item_name=name, item_group=group_names.get(primary, "Products"),
            stock_uom="Nos", is_stock_item=1, include_item_in_manufacturing=0,
            description=p["description"] or name, kbs_short_description=p["short_description"] or "",
            kbs_show_on_website=1, kbs_slug=p["slug"], kbs_regular_price=regular,
            kbs_categories="\n".join(groups), kbs_woo_id=p["id"],
            brand=clean(p["brands"][0]["name"]) if p.get("brands") else None,
            item_defaults=[{"company": COMPANY, "default_warehouse": WAREHOUSE, "default_price_list": PRICE_LIST}],
        )
        if variable:
            base["has_variants"] = 1
            base["attributes"] = [{"attribute": "Colour" if a == "Color" else "Size"} for a in attr_names]
        cur = exists("Item", code)
        if cur is None:
            erp("POST", res("Item"), json=base)
        else:
            upd = {k: v for k, v in base.items() if k not in ("item_defaults", "attributes", "has_variants", "item_code")}
            erp("PUT", res("Item") + "/" + code, json=upd)

        if not args.skip_images and p["images"]:
            urls = upload_images(code, p["images"])
            if urls:
                erp("PUT", res("Item") + "/" + code, json={"image": urls[0], "kbs_gallery": "\n".join(urls)})

        if not variable:
            set_price(code, price)  # ERPNext refuses prices on template items
        nvar = 0
        if variable:
            for v in p["variations"]:
                vals, suffix = [], []
                for a in v["attributes"]:
                    label = terms.get(a["name"], {}).get(a["value"], a["value"].replace("-", " ").title())
                    if a["name"] == "Color":
                        attr, val, ab = "Colour", label, colour_abbr[label.lower()]
                    else:
                        val = SIZE_MAP.get(label.lower(), label)
                        attr, ab = "Size", size_abbr[val.lower()]
                    vals.append({"attribute": attr, "attribute_value": val})
                    suffix.append(ab)
                vcode = f"{code}-{'-'.join(suffix)}"
                vname = f"{name} - {' / '.join(x['attribute_value'] for x in vals)}"[:140]
                vdata = dict(item_code=vcode, item_name=vname, variant_of=code, item_group=base["item_group"],
                             stock_uom="Nos", is_stock_item=1, description=vname, attributes=vals,
                             kbs_show_on_website=0, kbs_woo_id=v["id"], brand=base["brand"],
                             item_defaults=base["item_defaults"])
                if not exists("Item", vcode):
                    erp("POST", res("Item"), json=vdata)
                set_price(vcode, price)
                nvar += 1
        log(f"item {code} '{name[:50]}' -> {base['item_group']} | PKR {price:,.0f} | {nvar} variants")


def set_price(code, rate):
    rows = get_all("Item Price", ["name", "price_list_rate"], [["item_code", "=", code], ["price_list", "=", PRICE_LIST]])
    if rows:
        if rows[0]["price_list_rate"] != rate:
            erp("PUT", res("Item Price") + "/" + rows[0]["name"], json={"price_list_rate": rate})
    else:
        erp("POST", res("Item Price"), json={"item_code": code, "price_list": PRICE_LIST, "price_list_rate": rate})


if __name__ == "__main__":
    main()
