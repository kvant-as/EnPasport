REGIONS = [
    ('brest', 'Брестская область'),
    ('vitebsk', 'Витебская область'),
    ('gomel', 'Гомельская область'),
    ('grodno', 'Гродненская область'),
    ('minsk_region', 'Минская область'),
    ('mogilev', 'Могилевская область'),
    ('minsk', 'г. Минск'),
]
REGION_NAMES = dict(REGIONS)

NORMS_COMPLIANCE = [
    ('decrease', 'Снижение'),
    ('compliance', 'Соответствие'),
    ('excess', 'Превышение'),
]
NORMS_COMPLIANCE_NAMES = dict(NORMS_COMPLIANCE)

# Порог обязательности раздела 5 (пост. № 448), т у.т.
PROGRESSIVE_NORMS_THRESHOLD = 1500
