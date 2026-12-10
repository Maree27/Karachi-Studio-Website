/* Karachi Brand Studio storefront */
(function () {
	"use strict";

	var CART_KEY = "kbs_cart_v1";
	var WISH_KEY = "kbs_wishlist_v1";
	var $ = function (sel, root) { return (root || document).querySelector(sel); };
	var $$ = function (sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); };

	function money(v) {
		v = Number(v || 0);
		return "Rs" + v.toLocaleString("en-PK", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
	}
	function esc(s) {
		return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
			return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
		});
	}
	function load(key) {
		try { return JSON.parse(localStorage.getItem(key) || "[]"); } catch (e) { return []; }
	}
	function save(key, val) {
		localStorage.setItem(key, JSON.stringify(val));
	}

	function api(method, args, httpMethod) {
		var headers = { "Accept": "application/json", "Content-Type": "application/json" };
		if (window.frappe && frappe.csrf_token && frappe.csrf_token !== "{{ csrf_token }}") {
			headers["X-Frappe-CSRF-Token"] = frappe.csrf_token;
		}
		var url = "/api/method/karachi_studio.api." + method;
		var opts = { method: httpMethod || "POST", headers: headers, credentials: "same-origin" };
		if (opts.method === "GET") {
			url += "?" + Object.keys(args || {}).map(function (k) {
				var v = args[k];
				return encodeURIComponent(k) + "=" + encodeURIComponent(typeof v === "string" ? v : JSON.stringify(v));
			}).join("&");
		} else {
			opts.body = JSON.stringify(args || {});
		}
		return fetch(url, opts).then(function (r) {
			return r.json().then(function (data) {
				if (!r.ok) {
					var msg = "Something went wrong. Please try again.";
					try {
						if (data._server_messages) {
							msg = JSON.parse(JSON.parse(data._server_messages)[0]).message;
						} else if (data.message) {
							msg = data.message;
						} else if (data.exception) {
							msg = data.exception.split(":").slice(1).join(":").trim() || msg;
						}
					} catch (e) { /* keep default */ }
					if (r.status === 429) msg = "Too many orders from this connection. Please try again later or contact us.";
					var err = new Error(String(msg).replace(/<[^>]+>/g, ""));
					throw err;
				}
				return data.message;
			});
		});
	}

	/* ---------------------------------------------------------- cart store */
	var Cart = {
		items: function () { return load(CART_KEY); },
		set: function (items) { save(CART_KEY, items); Cart.render(); },
		add: function (line) {
			var items = Cart.items();
			var found = items.filter(function (i) { return i.item_code === line.item_code; })[0];
			if (found) {
				found.qty += line.qty;
				if (line.max && found.qty > line.max) found.qty = line.max;
			} else {
				items.push(line);
			}
			Cart.set(items);
		},
		update: function (code, qty) {
			var items = Cart.items().map(function (i) { if (i.item_code === code) i.qty = qty; return i; })
				.filter(function (i) { return i.qty > 0; });
			Cart.set(items);
		},
		clear: function () { Cart.set([]); },
		count: function () { return Cart.items().reduce(function (a, i) { return a + i.qty; }, 0); },
		total: function () { return Cart.items().reduce(function (a, i) { return a + i.qty * (i.price || 0); }, 0); },
		render: function () {
			$$("[data-kbs-cart-count]").forEach(function (el) { el.textContent = Cart.count(); });
			$$("[data-kbs-cart-total]").forEach(function (el) { el.textContent = money(Cart.total()); });
		},
		// refresh stored prices from the server so the header total stays correct
		sync: function (lines) {
			var map = {};
			lines.forEach(function (l) { map[l.item_code] = l; });
			var items = Cart.items().filter(function (i) { return map[i.item_code]; }).map(function (i) {
				i.price = map[i.item_code].rate;
				return i;
			});
			save(CART_KEY, items);
			Cart.render();
		}
	};
	window.kbsCart = Cart;

	/* ---------------------------------------------------------- wishlist */
	var Wish = {
		items: function () { return load(WISH_KEY); },
		has: function (code) { return Wish.items().some(function (i) { return i.item_code === code; }); },
		toggle: function (data) {
			var items = Wish.items();
			if (Wish.has(data.item_code)) {
				items = items.filter(function (i) { return i.item_code !== data.item_code; });
			} else {
				items.push(data);
			}
			save(WISH_KEY, items);
			Wish.render();
		},
		render: function () {
			var n = Wish.items().length;
			$$("[data-kbs-wishlist-count]").forEach(function (el) { el.textContent = n; el.hidden = !n; });
			$$("[data-kbs-wish]").forEach(function (b) { b.classList.toggle("is-active", Wish.has(b.dataset.kbsWish)); });
		}
	};

	function toast(msg, link) {
		var t = document.createElement("div");
		t.className = "kbs-toast";
		t.innerHTML = esc(msg) + (link ? ' <a href="' + link.href + '">' + esc(link.label) + "</a>" : "");
		document.body.appendChild(t);
		setTimeout(function () { t.classList.add("show"); }, 10);
		setTimeout(function () { t.classList.remove("show"); setTimeout(function () { t.remove(); }, 400); }, 3500);
	}

	/* ---------------------------------------------------------- header */
	function initHeader() {
		document.addEventListener("click", function (e) {
			var t = e.target.closest("[data-kbs-toggle]");
			if (!t) return;
			var what = t.dataset.kbsToggle;
			if (what === "menu") document.body.classList.toggle("kbs-menu-open");
			if (what === "search") {
				var p = $("#kbs-search-panel");
				p.hidden = !p.hidden;
				if (!p.hidden) $("input", p).focus();
			}
		});
		$$(".kbs-menu-item.has-children > a").forEach(function (a) {
			a.addEventListener("click", function (e) {
				if (window.innerWidth <= 1024) {
					e.preventDefault();
					a.parentNode.classList.toggle("open");
				}
			});
		});
		var header = $("#kbs-header");
		if (header) {
			window.addEventListener("scroll", function () {
				header.classList.toggle("is-sticky", window.scrollY > 120);
			}, { passive: true });
		}
		var input = $("[data-kbs-live-search]");
		var out = $("[data-kbs-search-results]");
		if (input && out) {
			var timer;
			input.addEventListener("input", function () {
				clearTimeout(timer);
				var q = input.value.trim();
				if (q.length < 2) { out.innerHTML = ""; return; }
				timer = setTimeout(function () {
					api("search", { q: q }, "GET").then(function (rows) {
						out.innerHTML = rows.length ? rows.map(function (r) {
							return '<a class="kbs-sr" href="' + esc(r.url) + '">' + (r.image ? '<img src="' + esc(r.image) + '" alt="">' : "") +
								"<span>" + esc(r.name) + "</span><b>" + money(r.price) + "</b></a>";
						}).join("") : '<p class="kbs-sr-none">No products found</p>';
					});
				}, 250);
			});
		}
	}

	/* ---------------------------------------------------------- hero slider */
	function initSlider() {
		$$("[data-kbs-slider]").forEach(function (root) {
			var slides = $$(".kbs-slide", root), dots = $$("[data-kbs-dot]", root), i = 0, timer;
			if (slides.length < 2) return;
			function go(n) {
				i = (n + slides.length) % slides.length;
				slides.forEach(function (s, k) { s.classList.toggle("is-active", k === i); });
				dots.forEach(function (d, k) { d.classList.toggle("is-active", k === i); });
			}
			function auto() { clearInterval(timer); timer = setInterval(function () { go(i + 1); }, 6000); }
			var prev = $("[data-kbs-prev]", root), next = $("[data-kbs-next]", root);
			if (prev) prev.addEventListener("click", function () { go(i - 1); auto(); });
			if (next) next.addEventListener("click", function () { go(i + 1); auto(); });
			dots.forEach(function (d) { d.addEventListener("click", function () { go(+d.dataset.kbsDot); auto(); }); });
			auto();
		});
	}

	/* ---------------------------------------------------------- product cards */
	function initCards() {
		document.addEventListener("click", function (e) {
			var add = e.target.closest("[data-kbs-add]");
			if (add) {
				Cart.add({
					item_code: add.dataset.kbsAdd, qty: 1, name: add.dataset.name, price: +add.dataset.price,
					image: add.dataset.image, url: add.dataset.url, max: +add.dataset.max || null
				});
				toast("“" + add.dataset.name + "” has been added to your cart.", { href: "/cart", label: "View cart" });
				return;
			}
			var wish = e.target.closest("[data-kbs-wish]");
			if (wish) {
				Wish.toggle({ item_code: wish.dataset.kbsWish, name: wish.dataset.name, url: wish.dataset.url, image: wish.dataset.image, price: +wish.dataset.price });
				toast(Wish.has(wish.dataset.kbsWish) ? "Added to wishlist" : "Removed from wishlist", { href: "/wishlist", label: "View wishlist" });
			}
		});
	}

	/* ---------------------------------------------------------- product page */
	function initProduct() {
		var root = $("[data-kbs-product]");
		var dataEl = $("#kbs-product-data");
		if (!root || !dataEl) return;
		var P = JSON.parse(dataEl.textContent);
		var form = $("[data-kbs-buy]", root);
		var qtyInput = $("input[name=qty]", form);
		var addBtn = $("[data-kbs-add-product]", form);
		var stockEl = $("[data-kbs-stock]", root);
		var priceEl = $("[data-kbs-price]", root);
		var msgEl = $("[data-kbs-buy-msg]", root);
		var skuEl = $("[data-kbs-sku]", root);
		var clearEl = $("[data-kbs-clear]", root);
		var selected = {};

		// gallery
		var imgs = $$(".kbs-gallery-img", root), thumbs = $$("[data-kbs-thumb]", root), gi = 0;
		function show(n) {
			if (!imgs.length) return;
			gi = (n + imgs.length) % imgs.length;
			imgs.forEach(function (im, k) { im.classList.toggle("is-active", k === gi); });
			thumbs.forEach(function (t, k) { t.classList.toggle("is-active", k === gi); });
			if (thumbs[gi]) thumbs[gi].scrollIntoView({ block: "nearest", inline: "nearest" });
		}
		thumbs.forEach(function (t) { t.addEventListener("click", function () { show(+t.dataset.kbsThumb); }); });
		var gp = $("[data-kbs-gprev]", root), gn = $("[data-kbs-gnext]", root);
		if (gp) gp.addEventListener("click", function () { show(gi - 1); });
		if (gn) gn.addEventListener("click", function () { show(gi + 1); });

		function showVariantImage(src) {
			if (!src) return;
			var k = imgs.map(function (im) { return im.getAttribute("src"); }).indexOf(src);
			if (k >= 0) show(k);
		}

		function matchVariant() {
			if (!P.has_variants) return null;
			var names = P.attributes.map(function (a) { return a.name; });
			if (names.some(function (n) { return !selected[n]; })) return null;
			return P.variants.filter(function (v) {
				return names.every(function (n) { return v.attributes[n] === selected[n]; });
			})[0] || null;
		}

		function available(attr, value) {
			// is there an in-stock variant with this value given the other selections?
			return P.variants.some(function (v) {
				if (v.attributes[attr] !== value) return false;
				return Object.keys(selected).every(function (k) { return k === attr || !selected[k] || v.attributes[k] === selected[k]; }) && v.stock.in_stock;
			});
		}

		function setStock(st) {
			stockEl.innerHTML = st ? '<span class="kbs-stock ' + (st.in_stock ? "in" : "out") + (st.low ? " low" : "") + '">' + esc(st.label) + "</span>" : "";
		}

		function refresh() {
			$$(".kbs-attr", root).forEach(function (box) {
				var attr = box.dataset.attr;
				$$(".kbs-swatch", box).forEach(function (sw) {
					sw.classList.toggle("is-selected", selected[attr] === sw.dataset.value);
					sw.classList.toggle("is-unavailable", !available(attr, sw.dataset.value));
				});
				$("[data-selected]", box).textContent = selected[attr] || "";
			});
			if (clearEl) clearEl.hidden = !Object.keys(selected).some(function (k) { return selected[k]; });
			if (!P.has_variants) return;
			var v = matchVariant();
			if (v) {
				setStock(v.stock);
				priceEl.innerHTML = (P.regular_price > v.price ? "<del>" + money(P.regular_price) + "</del>" : "") + "<ins>" + money(v.price) + "</ins>";
				addBtn.disabled = !v.stock.in_stock;
				skuEl.textContent = v.item_code;
				if (v.image) showVariantImage(v.image);
				if (v.stock.qty) qtyInput.max = v.stock.qty;
			} else {
				setStock(P.stock.in_stock ? null : P.stock);
				addBtn.disabled = !P.stock.in_stock;
				skuEl.textContent = P.item_code;
				qtyInput.removeAttribute("max");
			}
		}

		$$(".kbs-swatch", root).forEach(function (sw) {
			sw.addEventListener("click", function () {
				var attr = sw.closest(".kbs-attr").dataset.attr;
				selected[attr] = selected[attr] === sw.dataset.value ? null : sw.dataset.value;
				msgEl.textContent = "";
				refresh();
			});
		});
		if (clearEl) clearEl.addEventListener("click", function (e) { e.preventDefault(); selected = {}; refresh(); });

		$$("[data-kbs-qty]", form).forEach(function (b) {
			b.addEventListener("click", function () {
				var n = Math.max(1, (+qtyInput.value || 1) + (+b.dataset.kbsQty));
				if (qtyInput.max && n > +qtyInput.max) n = +qtyInput.max;
				qtyInput.value = n;
			});
		});

		addBtn.addEventListener("click", function () {
			var qty = Math.max(1, +qtyInput.value || 1);
			var code = P.item_code, price = P.price, label = P.name, image = P.image, max = P.stock.qty;
			if (P.has_variants) {
				var v = matchVariant();
				if (!v) {
					msgEl.textContent = "Please select some product options before adding this product to your cart.";
					return;
				}
				if (!v.stock.in_stock) { msgEl.textContent = "This option is out of stock."; return; }
				code = v.item_code; price = v.price; max = v.stock.qty; image = v.image || P.image;
				label = P.name + " - " + Object.keys(v.attributes).map(function (k) { return v.attributes[k]; }).join(" / ");
			}
			var inCart = (Cart.items().filter(function (i) { return i.item_code === code; })[0] || {}).qty || 0;
			if (max && qty + inCart > max) {
				msgEl.textContent = "Sorry, only " + max + " in stock" + (inCart ? " (you already have " + inCart + " in your cart)." : ".");
				return;
			}
			Cart.add({ item_code: code, qty: qty, name: label, price: price, image: image, url: P.url, max: max || null });
			msgEl.textContent = "";
			toast("“" + label + "” has been added to your cart.", { href: "/cart", label: "View cart" });
		});

		var tabs = $("[data-kbs-tabs]", root);
		if (tabs) {
			$$("[data-tab]", tabs).forEach(function (h) {
				h.addEventListener("click", function () {
					$$("[data-tab]", tabs).forEach(function (x) { x.classList.toggle("is-active", x === h); });
					$$("[data-tab-body]", tabs).forEach(function (b) { b.classList.toggle("is-active", b.dataset.tabBody === h.dataset.tab); });
				});
			});
		}
		// a single option is chosen for the shopper automatically
		P.attributes.forEach(function (a) { if (a.values.length === 1) selected[a.name] = a.values[0].value; });
		refresh();
	}

	/* ---------------------------------------------------------- cart page */
	function fillTotals(root, data) {
		$$("[data-kbs-subtotal]", root).forEach(function (e) { e.textContent = money(data.subtotal); });
		$$("[data-kbs-shipping]", root).forEach(function (e) { e.textContent = data.shipping ? money(data.shipping) : "Free delivery"; });
		$$("[data-kbs-total]", root).forEach(function (e) { e.innerHTML = "<strong>" + money(data.total) + "</strong>"; });
	}

	function initCartPage() {
		var root = $("[data-kbs-cart-page]");
		if (!root) return;
		function draw() {
			var items = Cart.items();
			if (!items.length) {
				$("[data-kbs-loading]", root).hidden = true;
				$("[data-kbs-full]", root).hidden = true;
				$("[data-kbs-empty]", root).hidden = false;
				return;
			}
			api("get_cart", { items: items }).then(function (data) {
				Cart.sync(data.lines);
				$("[data-kbs-loading]", root).hidden = true;
				if (!data.lines.length) { $("[data-kbs-empty]", root).hidden = false; $("[data-kbs-full]", root).hidden = true; return; }
				$("[data-kbs-full]", root).hidden = false;
				$("[data-kbs-empty]", root).hidden = true;
				$("[data-kbs-lines]", root).innerHTML = data.lines.map(function (l) {
					return '<tr data-code="' + esc(l.item_code) + '">' +
						'<td class="rm"><button type="button" data-rm aria-label="Remove">×</button></td>' +
						'<td class="th">' + (l.image ? '<a href="' + esc(l.url) + '"><img src="' + esc(l.image) + '" alt=""></a>' : "") + "</td>" +
						'<td class="nm"><a href="' + esc(l.url) + '">' + esc(l.item_name) + "</a>" +
						(l.stock_ok ? "" : '<span class="kbs-stock out">Only ' + Math.floor(l.available) + " in stock</span>") + "</td>" +
						'<td data-title="Price">' + money(l.rate) + "</td>" +
						'<td data-title="Quantity"><div class="kbs-qty kbs-qty-sm"><button type="button" data-q="-1">-</button><input type="number" min="0" value="' + l.qty + '"><button type="button" data-q="1">+</button></div></td>' +
						'<td data-title="Subtotal" class="amt">' + money(l.amount) + "</td></tr>";
				}).join("");
				fillTotals(root, data);
				var bad = data.lines.filter(function (l) { return !l.stock_ok; });
				var warn = $("[data-kbs-stock-warn]", root);
				warn.hidden = !bad.length;
				warn.textContent = bad.length ? "Some items in your cart are no longer available in the quantity you chose. Please lower the quantity to continue." : "";
				$("[data-kbs-to-checkout]", root).classList.toggle("is-disabled", !!bad.length);
			}).catch(function (e) {
				$("[data-kbs-loading]", root).textContent = e.message;
			});
		}
		root.addEventListener("click", function (e) {
			var tr = e.target.closest("tr[data-code]");
			if (!tr) return;
			var code = tr.dataset.code, input = $("input", tr);
			if (e.target.closest("[data-rm]")) { Cart.update(code, 0); draw(); }
			var q = e.target.closest("[data-q]");
			if (q) { Cart.update(code, Math.max(0, (+input.value || 0) + (+q.dataset.q))); draw(); }
		});
		root.addEventListener("change", function (e) {
			var tr = e.target.closest("tr[data-code]");
			if (tr && e.target.matches("input")) { Cart.update(tr.dataset.code, Math.max(0, +e.target.value || 0)); draw(); }
		});
		draw();
	}

	/* ---------------------------------------------------------- checkout */
	function initCheckout() {
		var root = $("[data-kbs-checkout]");
		if (!root) return;
		var form = $("[data-kbs-checkout-form]", root);
		var items = Cart.items();
		if (!items.length) { $("[data-kbs-empty]", root).hidden = false; return; }
		api("get_cart", { items: items }).then(function (data) {
			Cart.sync(data.lines);
			if (!data.lines.length) { $("[data-kbs-empty]", root).hidden = false; return; }
			form.hidden = false;
			$("[data-kbs-review-lines]", root).innerHTML = data.lines.map(function (l) {
				return "<tr><td>" + esc(l.item_name) + " <strong>× " + l.qty + "</strong>" +
					(l.stock_ok ? "" : ' <span class="kbs-stock out">only ' + Math.floor(l.available) + " in stock</span>") +
					"</td><td>" + money(l.amount) + "</td></tr>";
			}).join("");
			fillTotals(root, data);
		});
		form.addEventListener("submit", function (e) {
			e.preventDefault();
			var err = $("[data-kbs-error]", root), btn = $("[data-kbs-place]", root);
			var fd = new FormData(form), c = {};
			["full_name", "phone", "email", "address", "city", "state", "notes"].forEach(function (k) { c[k] = (fd.get(k) || "").trim(); });
			var missing = [["full_name", "Full name"], ["phone", "Phone"], ["address", "Street address"], ["city", "Town / City"]]
				.filter(function (f) { return !c[f[0]]; }).map(function (f) { return f[1]; });
			$$("input[required]", form).forEach(function (i) { i.classList.toggle("is-invalid", !i.value.trim()); });
			if (missing.length) {
				err.hidden = false;
				err.textContent = missing.join(", ") + (missing.length > 1 ? " are" : " is") + " required.";
				return;
			}
			err.hidden = true;
			btn.disabled = true;
			btn.textContent = "Placing order…";
			api("place_order", { items: Cart.items(), customer: c, payment_method: fd.get("payment_method") })
				.then(function (r) {
					Cart.clear();
					window.location.href = r.redirect;
				})
				.catch(function (ex) {
					err.hidden = false;
					err.textContent = ex.message;
					btn.disabled = false;
					btn.textContent = "Place order";
				});
		});
	}

	/* ---------------------------------------------------------- wishlist page */
	function initWishlistPage() {
		var root = $("[data-kbs-wishlist-page]");
		if (!root) return;
		function draw() {
			var items = Wish.items();
			$("[data-kbs-empty]", root).hidden = !!items.length;
			$("[data-kbs-wishlist-grid]", root).innerHTML = items.map(function (p) {
				return '<div class="kbs-card"><a class="kbs-card-media" href="' + esc(p.url) + '">' + (p.image ? '<img class="kbs-card-img" src="' + esc(p.image) + '" alt="">' : "") + "</a>" +
					'<div class="kbs-card-body"><h3 class="kbs-card-title"><a href="' + esc(p.url) + '">' + esc(p.name) + "</a></h3>" +
					'<div class="kbs-price"><ins>' + money(p.price) + "</ins></div>" +
					'<div class="kbs-card-action"><a class="kbs-btn kbs-btn-sm" href="' + esc(p.url) + '">View product</a> ' +
					'<button class="kbs-btn kbs-btn-sm kbs-btn-muted" data-unwish="' + esc(p.item_code) + '">Remove</button></div></div></div>';
			}).join("");
		}
		root.addEventListener("click", function (e) {
			var b = e.target.closest("[data-unwish]");
			if (b) { Wish.toggle({ item_code: b.dataset.unwish }); draw(); }
		});
		draw();
	}

	/* ---------------------------------------------------------- contact form */
	function initContact() {
		var form = $("[data-kbs-contact]");
		if (!form) return;
		form.addEventListener("submit", function (e) {
			e.preventDefault();
			var fd = new FormData(form), msg = $("[data-kbs-contact-msg]", form);
			if (!fd.get("email")) { msg.textContent = "Please enter your email."; return; }
			var body = "Name: " + fd.get("name") + "\n\n" + (fd.get("message") || "");
			fetch("/api/method/frappe.www.contact.send_message", {
				method: "POST",
				headers: { "Content-Type": "application/json", "Accept": "application/json" },
				body: JSON.stringify({ subject: fd.get("subject") || "Website enquiry", sender: fd.get("email"), message: body })
			}).then(function (r) {
				msg.textContent = r.ok ? "Thank you for your message. It has been sent." : "Sorry, the message could not be sent. Please call or email us.";
				if (r.ok) form.reset();
			});
		});
	}

	function ready(fn) {
		if (document.readyState !== "loading") fn(); else document.addEventListener("DOMContentLoaded", fn);
	}
	ready(function () {
		Cart.render();
		Wish.render();
		initHeader();
		initSlider();
		initCards();
		initProduct();
		initCartPage();
		initCheckout();
		initWishlistPage();
		initContact();
	});
})();
