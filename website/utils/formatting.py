from decimal import Decimal


def fmt_number(value, digits=3):
    """1234.5 -> '1 234,5' (без лишних нулей)."""
    if value is None or value == '':
        return ''
    try:
        d = Decimal(str(value))
    except Exception:
        return str(value)
    text = f'{d:,.{digits}f}'.replace(',', ' ').replace('.', ',')
    if ',' in text:
        text = text.rstrip('0').rstrip(',')
    return text


def register_filters(app):
    app.jinja_env.filters['num'] = fmt_number

    @app.template_filter('ru_date')
    def ru_date(value):
        return value.strftime('%d.%m.%Y') if value else ''

    @app.template_filter('ru_datetime')
    def ru_datetime(value):
        return value.astimezone().strftime('%d.%m.%Y %H:%M') if value else ''
