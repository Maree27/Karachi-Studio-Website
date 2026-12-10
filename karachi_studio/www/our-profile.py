from karachi_studio import shop

no_cache = 1


def get_context(context):
	s = shop.get_settings()
	context.title = "Our Profile"
	context.body = s.about_html or f"<p>{s.tagline or ''}</p>"
	context.no_header = 1
	context.no_breadcrumbs = 1
	context.full_width = 1
