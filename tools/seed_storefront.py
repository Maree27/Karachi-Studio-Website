#!/usr/bin/env python3
"""Fill Storefront Settings with the content of the current karachibrandstudio.com home page.

Uploads the logo, hero slides and banner images to ERPNext (public files) and
writes the settings through the REST API. Run once after `bench install-app`.

  ERP_URL=... ERP_KEY=... ERP_SECRET=... python3 tools/seed_storefront.py [--print]
"""
import json, os, sys, urllib.parse
import requests

SRC = "https://karachibrandstudio.com/wp-content/uploads/"
ERP = os.environ["ERP_URL"].rstrip("/")
S = requests.Session()
S.headers["Authorization"] = f"token {os.environ['ERP_KEY']}:{os.environ['ERP_SECRET']}"

ASSETS = {
    "logo": "2024/10/kbslogo.jpg",
    "slide1": "2024/02/459157946_1099280388221284_9156916858622653656_n11.jpg",
    "slide2": "2024/02/ChatGPT-Image-Jul-22-2026-11_55_38-PM.png",
    "formals": "2026/07/ChatGPT-Image-Jul-21-2026-08_29_07-PM.png",
    "luxury": "2026/08/ChatGPT-Image-Aug-6-2026-02_42_47-PM.png",
    "daily": "2026/07/ChatGPT-Image-Jul-21-2026-08_34_10-PM.png",
    "mens": "2026/07/ChatGPT-Image-Jul-21-2026-08_03_54-PM.png",
    "wirsa": "2024/10/Untitled-design17-1.png",
    "parishay": "2024/10/Untitled-design20.png",
    "mahnur": "2024/10/Untitled-design221.png",
}


def existing_url(fname):
    r = S.get(ERP + "/api/resource/File", params={"filters": json.dumps([["file_name", "=", fname], ["is_private", "=", 0]]),
                                                  "fields": json.dumps(["file_url"])}, timeout=60).json()["data"]
    return r[0]["file_url"] if r else None


def upload(path):
    fname = os.path.basename(path)
    url = existing_url(fname)
    if url:
        return url
    content = requests.get(SRC + path, timeout=120)
    content.raise_for_status()
    r = S.post(ERP + "/api/method/upload_file", files={"file": (fname, content.content)},
               data={"is_private": "0", "folder": "Home"}, timeout=300)
    r.raise_for_status()
    return r.json()["message"]["file_url"]


def main():
    u = {k: upload(v) for k, v in ASSETS.items()}
    settings = {
        "logo": u["logo"],
        "site_name": "Karachi Brand Studio",
        "tagline": "Step Into A Realm Where Dreams Are Stitched Into Reality With Karachi Brand Studio!",
        "hero_slides": [
            {"image": u["slide1"], "heading": "Karachi Brand Studio",
             "subheading": "Step Into A Realm Where Dreams Are Stitched Into Reality With Karachi Brand Studio!",
             "button_label": "SHOP COLLECTION", "button_link": "/shop"},
            # the sale banner already has its text in the picture
            {"image": u["slide2"], "button_label": "SHOP COLLECTION", "button_link": "/product-category/unstitched-formals"},
        ],
        "home_banners": [
            {"item_group": "Formals Unstitched", "image": u["formals"]},
            {"item_group": "Luxury Collection", "image": u["luxury"]},
            {"item_group": "Daily Wear", "image": u["daily"]},
            {"item_group": "Mens Wear", "image": u["mens"]},
        ],
        "banner_strip_text": "🎉 FLAT 20% OFF on all Formal Unstitched Collections — Limited Time Only!",
        "app_strip_text": "🎉 ORDER FROM OUR APP TOO!!",
        "app_title": "YOU CAN NOW",
        "app_text": "Download our official app and enjoy a faster, easier shopping experience.",
        "app_link": "/",
        "brands_title": "Shop By Our Best Selling Brands",
        "brand_tiles": [
            {"item_group": "Wirsa By Zainab", "label": "Wirsa By Zainab", "image": u["wirsa"]},
            {"item_group": "Parishay", "label": "Parishay", "image": u["parishay"]},
            {"item_group": "Mehru Collection By Mahnur", "label": "Mahnur", "image": u["mahnur"]},
        ],
        "featured_item_group": "Wirsa by Zainab Khaddar",
        "featured_count": 3,
        "show_new_arrivals": 1,
        "new_arrivals_count": 8,
        "address": "13-F main boulevard, Gulshan Ravi Lahore, Pakistan",
        "phone": "0329 0109999",
        "email": "karachibrandstudio@gmail.com",
        "facebook": "https://www.facebook.com/karachibrandstudio",
        "instagram": "https://www.instagram.com/karachibrandstudio/",
        "copyright": "All Rights Reserved @ Karachi Brand Studio",
    }
    if "--print" in sys.argv:
        print(json.dumps(settings, indent=1, ensure_ascii=False))
        return
    r = S.put(ERP + "/api/resource/Storefront Settings/Storefront Settings", json=settings, timeout=120)
    print(r.status_code, r.text[:300])


if __name__ == "__main__":
    main()
