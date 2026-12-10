# Karachi Studio – online store on ERPNext

A Frappe app that turns an ERPNext v16 site into the Karachi Brand Studio shop
(the look and layout of karachibrandstudio.com), with everything driven by ERPNext:

| Website                | Comes from ERPNext                                        |
|------------------------|-----------------------------------------------------------|
| Categories / sub-categories | Item Group tree (`Show on Website`, slug, image)      |
| Products               | Items with **Show on Website** ticked (templates or plain items) |
| Colours / sizes        | Item variants (Colour / Size attributes)                  |
| Prices                 | Item Price in the selling price list; *Regular Price* field shows the crossed-out price |
| Stock                  | Bin: actual qty − reserved qty, in the website warehouse(s) |
| Orders                 | Sales Order (+ Customer, Address, Contact), submitted so stock is reserved |

Pages: `/` home, `/shop`, `/product-category/<slug>`, `/product/<slug>`, `/cart`,
`/checkout`, `/order-received`, `/wishlist`, `/our-profile`, `/bank-details`, `/customer-service`.

## Install (on the server, as the bench user)

```bash
cd ~/frappe-bench
bench get-app https://github.com/Maree27/Karachi-Studio-Website
bench --site <your-site> install-app karachi_studio
bench build --app karachi_studio && bench restart
```

If the repository is private, use `https://<github-token>@github.com/Maree27/Karachi-Studio-Website`
in `get-app`, or make the repo public.

Then fill the home page content (logo, slider, banners) once:

```bash
ERP_URL=http://<site> ERP_KEY=<api key> ERP_SECRET=<api secret> python3 tools/seed_storefront.py
```

## Day-to-day use

* **Storefront Settings** (search it in the desk): logo, menu, slider, home banners, best-selling
  brands, contact details, social links, payment methods, bank details, delivery charge, website warehouse.
* **New product**: create an Item (template with Colour variants, or a plain item), tick *Show on Website*,
  set the Item Group, add an Item Price in *Standard Selling*, attach images (first = main image,
  extra image URLs one per line in *Gallery Image URLs*), and receive stock with a Stock Entry / Purchase Receipt.
* **Extra categories for one product**: list Item Group names one per line in *Website Categories*.
* **Orders** arrive as Sales Orders with *Placed On Website* ticked and the payment method set.

## Re-importing from WooCommerce

`tools/import_woocommerce.py` copies categories, products, colour variants, prices and images
from the old WooCommerce site. It is safe to re-run.
