"""Разбор, проверка и сохранение формы энергетического паспорта.

Форма хранится как словарь строк (как пришло из браузера) — так её можно
вернуть пользователю без потерь при ошибке. validate() превращает его в
типизированные значения и собирает ошибки по полям.
"""
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from .dictionaries import NORMS_COMPLIANCE_NAMES, PROGRESSIVE_NORMS_THRESHOLD, REGION_NAMES
from .formatting import fmt_number

TEXT_FIELDS = [
    'region', 'reporting_year',
    'org_name', 'org_address', 'unp', 'okved_code', 'okved_name', 'tep_total',
    'has_enms_cert', 'enms_cert_number', 'enms_cert_valid_until',
    'balance_fuel', 'balance_heat', 'balance_electric', 'specific_unit',
    'has_norms', 'norms_compliance', 'norms_deviation_percent',
    'progressive_norms', 'progressive_savings',
    'audit_date_from', 'audit_date_to', 'auditor_name', 'contract_date', 'contract_number',
    'report_date', 'auditor_head', 'auditor_sign_date', 'client_head', 'client_sign_date',
    'contact_name', 'contact_phone', 'contact_email',
]

SC_ROWS = 3  # 2.2: удельный расход за 3 года
EMAIL_RE = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')
PHONE_RE = re.compile(r'^\+?[\d\s()\-]{7,20}$')
BALANCE_TOLERANCE = Decimal('0.001')


# ---------- построение словаря формы ----------

def empty_form():
    year = date.today().year - 1
    data = {f: '' for f in TEXT_FIELDS}
    data.update(reporting_year=str(year), has_enms_cert='no', has_norms='no')
    data['sc'] = [{'year': str(year - SC_ROWS + 1 + i), 'value': ''} for i in range(SC_ROWS)]
    data['measures'] = [{'name': '', 'planned_year': '', 'effect': ''}]
    return data


def form_from_request(form):
    data = {f: (form.get(f) or '').strip() for f in TEXT_FIELDS}
    data['sc'] = [
        {'year': (form.get(f'sc_year_{i}') or '').strip(), 'value': (form.get(f'sc_value_{i}') or '').strip()}
        for i in range(SC_ROWS)
    ]
    names = form.getlist('measure_name')
    years = form.getlist('measure_year')
    effects = form.getlist('measure_effect')
    measures = []
    for i in range(max(len(names), len(years), len(effects))):
        row = {
            'name': (names[i] if i < len(names) else '').strip(),
            'planned_year': (years[i] if i < len(years) else '').strip(),
            'effect': (effects[i] if i < len(effects) else '').strip(),
        }
        if any(row.values()):
            measures.append(row)
    data['measures'] = measures or [{'name': '', 'planned_year': '', 'effect': ''}]
    return data


def _s(value):
    if value is None:
        return ''
    if isinstance(value, bool):
        return 'yes' if value else 'no'
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return fmt_number(value, 4).replace(' ', '')
    return str(value)


def form_from_passport(p):
    data = {f: _s(getattr(p, f)) for f in TEXT_FIELDS}
    sc = [{'year': _s(r.year), 'value': _s(r.value)} for r in p.specific_consumption]
    while len(sc) < SC_ROWS:
        sc.append({'year': '', 'value': ''})
    data['sc'] = sc[:SC_ROWS]
    data['measures'] = [
        {'name': m.name, 'planned_year': _s(m.planned_year), 'effect': _s(m.effect)} for m in p.measures
    ] or [{'name': '', 'planned_year': '', 'effect': ''}]
    return data


# ---------- преобразование значений ----------

def parse_decimal(text):
    """'1 234,5' -> Decimal('1234.5'); пусто -> None; ошибка -> ValueError."""
    if text is None or text.strip() == '':
        return None
    cleaned = text.replace(' ', '').replace(' ', '').replace(',', '.')
    try:
        value = Decimal(cleaned)
    except InvalidOperation:
        raise ValueError
    if not value.is_finite():
        raise ValueError
    return value


def parse_int(text):
    if text is None or text.strip() == '':
        return None
    if not re.fullmatch(r'\d{1,6}', text.strip()):
        raise ValueError
    return int(text.strip())


def parse_date(text):
    if text is None or text.strip() == '':
        return None
    return datetime.strptime(text.strip(), '%Y-%m-%d').date()


class _Checker:
    def __init__(self, data):
        self.data = data
        self.errors = {}
        self.clean = {}

    def err(self, field, message):
        self.errors.setdefault(field, message)

    def text(self, field, required=False, max_len=500):
        value = self.data.get(field, '')
        if required and not value:
            self.err(field, 'Обязательное поле')
        elif len(value) > max_len:
            self.err(field, f'Не длиннее {max_len} символов')
        self.clean[field] = value or None
        return value

    def number(self, key, required=False, min_value=Decimal('0'), max_value=None, raw=None):
        if raw is None:
            raw = self.data.get(key, '')
        try:
            value = parse_decimal(raw)
        except ValueError:
            self.err(key, 'Введите число')
            self.clean[key] = None
            return None
        if value is None and required:
            self.err(key, 'Обязательное поле')
        elif value is not None and min_value is not None and value < min_value:
            self.err(key, f'Не меньше {fmt_number(min_value)}')
        elif value is not None and max_value is not None and value > max_value:
            self.err(key, f'Не больше {fmt_number(max_value)}')
        self.clean[key] = value
        return value

    def integer(self, raw, key, required=False, min_value=None, max_value=None):
        try:
            value = parse_int(raw)
        except ValueError:
            self.err(key, 'Введите целое число')
            return None
        if value is None and required:
            self.err(key, 'Обязательное поле')
        elif value is not None and ((min_value and value < min_value) or (max_value and value > max_value)):
            self.err(key, f'Допустимо {min_value}–{max_value}')
        return value

    def dt(self, field, required=False):
        try:
            value = parse_date(self.data.get(field, ''))
        except ValueError:
            self.err(field, 'Неверная дата')
            value = None
        if value is None and required and field not in self.errors:
            self.err(field, 'Обязательное поле')
        self.clean[field] = value
        return value

    def flag(self, field):
        value = self.data.get(field) == 'yes'
        self.clean[field] = value
        return value


def validate(data):
    """Возвращает (clean, errors). clean пригоден для apply_to_passport."""
    c = _Checker(data)
    this_year = date.today().year

    # Служебные
    region = data.get('region', '')
    if region and region not in REGION_NAMES:
        c.err('region', 'Выберите область из списка')
    elif not region:
        c.err('region', 'Обязательное поле')
    c.clean['region'] = region or None
    c.clean['reporting_year'] = c.integer(data.get('reporting_year', ''), 'reporting_year',
                                          required=True, min_value=2000, max_value=this_year)

    # 1. Общие сведения
    c.text('org_name', required=True)
    c.text('org_address', required=True)
    unp = c.text('unp', max_len=9)
    if unp and not re.fullmatch(r'\d{9}', unp):
        c.err('unp', 'УНП — 9 цифр')
    okved = c.text('okved_code', required=True, max_len=16)
    if okved and not re.fullmatch(r'\d{5}', okved):
        c.err('okved_code', 'Код ОКЭД — 5 цифр')
    c.text('okved_name')
    tep_total = c.number('tep_total', required=True)
    if c.flag('has_enms_cert'):
        c.text('enms_cert_number', required=True, max_len=100)
        c.dt('enms_cert_valid_until', required=True)
    else:
        c.clean['enms_cert_number'] = None
        c.clean['enms_cert_valid_until'] = None

    # 2.1 Энергобаланс
    fuel = c.number('balance_fuel', required=True)
    heat = c.number('balance_heat', required=True)
    electric = c.number('balance_electric', required=True)
    if None not in (fuel, heat, electric, tep_total):
        total = fuel + heat + electric
        if total <= 0:
            c.err('balance_total', 'Итог структуры потребления должен быть больше нуля')
        elif abs(total - tep_total) > BALANCE_TOLERANCE:
            c.err('balance_total',
                  f'Итог {fmt_number(total)} т у.т. не совпадает с п. 1.5 ({fmt_number(tep_total)} т у.т.)')

    # 2.2 Удельный расход
    c.text('specific_unit', max_len=100)
    sc_clean = []
    years_seen = set()
    for i, row in enumerate(data.get('sc', [])):
        year = c.integer(row.get('year', ''), f'sc_year_{i}', min_value=1990, max_value=this_year)
        value = c.number(f'sc_value_{i}', raw=row.get('value', ''))
        if year is None and value is None:
            continue
        if year is None:
            c.err(f'sc_year_{i}', 'Укажите год')
        elif year in years_seen:
            c.err(f'sc_year_{i}', 'Год повторяется')
        years_seen.add(year)
        sc_clean.append({'year': year, 'value': value})
    if sc_clean and not c.clean.get('specific_unit'):
        c.err('specific_unit', 'Укажите единицу измерения')
    c.clean['sc'] = sc_clean

    # 3. Нормирование
    if c.flag('has_norms'):
        compliance = data.get('norms_compliance', '')
        if compliance not in NORMS_COMPLIANCE_NAMES:
            c.err('norms_compliance', 'Выберите вариант')
        c.clean['norms_compliance'] = compliance or None
        if compliance in ('decrease', 'excess'):
            c.number('norms_deviation_percent', required=True, max_value=Decimal('1000'))
        else:
            c.clean['norms_deviation_percent'] = None
    else:
        c.clean['norms_compliance'] = None
        c.clean['norms_deviation_percent'] = None

    # 4. Перечень ЭСМ
    measures = []
    for i, row in enumerate(data.get('measures', [])):
        if not any(row.values()):
            continue
        if not row.get('name'):
            c.err(f'measure_name_{i}', 'Укажите наименование')
        year = c.integer(row.get('planned_year', ''), f'measure_year_{i}', required=True,
                         min_value=2000, max_value=2100)
        effect = c.number(f'measure_effect_{i}', raw=row.get('effect', ''), required=True)
        measures.append({'name': row.get('name', '')[:1000], 'planned_year': year, 'effect': effect})
    if not measures:
        c.err('measures', 'Добавьте хотя бы одно мероприятие')
    c.clean['measures'] = measures

    # 5. Прогрессивные нормы
    required5 = tep_total is not None and tep_total >= PROGRESSIVE_NORMS_THRESHOLD
    c.text('progressive_norms', required=required5, max_len=10000)
    c.number('progressive_savings', required=required5)

    # 6. Реквизиты
    d_from = c.dt('audit_date_from', required=True)
    d_to = c.dt('audit_date_to', required=True)
    if d_from and d_to and d_from > d_to:
        c.err('audit_date_to', 'Дата окончания раньше даты начала')
    c.text('auditor_name', required=True)
    c.dt('contract_date', required=True)
    c.text('contract_number', required=True, max_len=100)
    report_date = c.dt('report_date', required=True)
    if report_date and d_from and report_date < d_from:
        c.err('report_date', 'Отчет не может быть утвержден до начала аудита')
    c.text('auditor_head', max_len=200)
    c.dt('auditor_sign_date')
    c.text('client_head', max_len=200)
    c.dt('client_sign_date')

    # Контакты ответственного (ТЗ, п. 3.1.2)
    c.text('contact_name', required=True, max_len=200)
    phone = c.text('contact_phone', required=True, max_len=50)
    if phone and not PHONE_RE.match(phone):
        c.err('contact_phone', 'Неверный формат телефона')
    email = c.text('contact_email', required=True, max_len=200)
    if email and not EMAIL_RE.match(email):
        c.err('contact_email', 'Неверный адрес электронной почты')

    return c.clean, c.errors


def apply_to_passport(passport, clean):
    from website.models import PassportMeasure, PassportSpecificConsumption

    for field in TEXT_FIELDS:
        if field in clean:
            setattr(passport, field, clean[field])
    passport.specific_consumption = [
        PassportSpecificConsumption(year=r['year'], value=r['value']) for r in clean['sc']
    ]
    passport.measures = [
        PassportMeasure(position=i + 1, name=m['name'], planned_year=m['planned_year'], effect=m['effect'])
        for i, m in enumerate(clean['measures'])
    ]
    return passport
