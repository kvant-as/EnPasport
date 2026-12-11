from datetime import datetime, timezone

from . import db


def current_utc_time():
    return datetime.now(timezone.utc)


class Passport(db.Model):
    """Энергетический паспорт объекта обследования
    (примерная форма, пост. Совмина № 448 от 03.09.2026; ТЗ, приложение 1)."""
    __tablename__ = 'passport'

    id = db.Column(db.Integer, primary_key=True)
    created_at = db.Column(db.DateTime(timezone=True), default=current_utc_time, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=current_utc_time,
                           onupdate=current_utc_time, nullable=False)

    # Служебные: регион и отчетный год (в форме их нет, нужны для маршрутизации и разделов 2–3)
    region = db.Column(db.String(64))
    reporting_year = db.Column(db.Integer, nullable=False)

    # 1. Общие сведения
    org_name = db.Column(db.String(500), nullable=False)          # 1.1
    org_address = db.Column(db.String(500), nullable=False)       # 1.2
    unp = db.Column(db.String(9))                                 # 1.3 (при наличии)
    okved_code = db.Column(db.String(16), nullable=False)         # 1.4 код ОКЭД РБ 005-2011
    okved_name = db.Column(db.String(500))                        # 1.4 наименование вида деятельности
    tep_total = db.Column(db.Numeric(16, 3), nullable=False)      # 1.5 т у.т.
    has_enms_cert = db.Column(db.Boolean, nullable=False, default=False)  # 1.6
    enms_cert_number = db.Column(db.String(100))
    enms_cert_valid_until = db.Column(db.Date)

    # 2.1 Структура потребления ТЭР, т у.т.
    balance_fuel = db.Column(db.Numeric(16, 3), nullable=False)       # котельно-печное топливо
    balance_heat = db.Column(db.Numeric(16, 3), nullable=False)       # тепловая энергия
    balance_electric = db.Column(db.Numeric(16, 3), nullable=False)   # электрическая энергия
    # 2.2 Удельный расход: единица измерения (значения по годам — PassportSpecificConsumption)
    specific_unit = db.Column(db.String(100))

    # 3. Нормирование
    has_norms = db.Column(db.Boolean, nullable=False, default=False)    # 3.1
    norms_compliance = db.Column(db.String(16))                         # 3.2 decrease|compliance|excess
    norms_deviation_percent = db.Column(db.Numeric(8, 2))               # 3.3

    # 5. Прогрессивные нормы (обязателен при потреблении >= 1500 т у.т.)
    progressive_norms = db.Column(db.Text)                              # 5.1
    progressive_savings = db.Column(db.Numeric(16, 3))                  # 5.2 т у.т.

    # 6. Реквизиты и отметки
    audit_date_from = db.Column(db.Date, nullable=False)                # 6.1
    audit_date_to = db.Column(db.Date, nullable=False)
    auditor_name = db.Column(db.String(500), nullable=False)            # 6.2
    contract_date = db.Column(db.Date, nullable=False)                  # 6.3
    contract_number = db.Column(db.String(100), nullable=False)
    report_date = db.Column(db.Date, nullable=False)                    # 6.4
    auditor_head = db.Column(db.String(200))                            # подписи: инициалы, фамилия
    auditor_sign_date = db.Column(db.Date)
    client_head = db.Column(db.String(200))
    client_sign_date = db.Column(db.Date)

    # Контакты ответственного за формирование паспорта (ТЗ, п. 3.1.2 — обязательно)
    contact_name = db.Column(db.String(200), nullable=False)
    contact_phone = db.Column(db.String(50), nullable=False)
    contact_email = db.Column(db.String(200), nullable=False)

    measures = db.relationship('PassportMeasure', backref='passport', cascade='all, delete-orphan',
                               order_by='PassportMeasure.position')
    specific_consumption = db.relationship('PassportSpecificConsumption', backref='passport',
                                           cascade='all, delete-orphan',
                                           order_by='PassportSpecificConsumption.year')

    @property
    def balance_total(self):
        return (self.balance_fuel or 0) + (self.balance_heat or 0) + (self.balance_electric or 0)

    @property
    def measures_total(self):
        return sum((m.effect or 0) for m in self.measures)


class PassportSpecificConsumption(db.Model):
    """2.2 Удельный расход ТЭР на единицу продукции (работ, услуг) за 3 года."""
    __tablename__ = 'passport_specific_consumption'

    id = db.Column(db.Integer, primary_key=True)
    passport_id = db.Column(db.Integer, db.ForeignKey('passport.id', ondelete='CASCADE'), nullable=False, index=True)
    year = db.Column(db.Integer, nullable=False)
    value = db.Column(db.Numeric(16, 4))


class PassportMeasure(db.Model):
    """4. Перечень основных энергосберегающих мероприятий."""
    __tablename__ = 'passport_measure'

    id = db.Column(db.Integer, primary_key=True)
    passport_id = db.Column(db.Integer, db.ForeignKey('passport.id', ondelete='CASCADE'), nullable=False, index=True)
    position = db.Column(db.Integer, nullable=False)
    name = db.Column(db.String(1000), nullable=False)
    planned_year = db.Column(db.Integer, nullable=False)
    effect = db.Column(db.Numeric(16, 3), nullable=False)   # т у.т. в год
