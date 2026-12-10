from karachi_studio import shop

no_cache = 1


def get_context(context):
	s = shop.get_settings()
	context.title = "Bank Details"
	context.body = s.bank_details or "<p>Bank details will be shared on request. Please contact customer service.</p>"
	context.no_header = 1
	context.no_breadcrumbs = 1
	context.full_width = 1
