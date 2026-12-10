from karachi_studio import shop

no_cache = 1


def get_context(context):
	s = shop.get_settings()
	context.title = "Checkout"
	context.no_header = 1
	context.no_breadcrumbs = 1
	context.full_width = 1
	context.body_class = "kbs-page kbs-checkout-page"
	context.enable_cod = s.enable_cod
	context.enable_bank_transfer = s.enable_bank_transfer
	context.bank_details = s.bank_details
