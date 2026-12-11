from flask import Blueprint, abort, flash, jsonify, redirect, render_template, request, url_for
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from website import db
from website.models import Passport
from website.utils.dictionaries import NORMS_COMPLIANCE, PROGRESSIVE_NORMS_THRESHOLD, REGIONS, REGION_NAMES
from website.utils.passport_form import (apply_to_passport, empty_form, form_from_passport,
                                         form_from_request, validate)

views = Blueprint('views', __name__)


def db_status():
    try:
        db.session.execute(text('SELECT 1'))
        return True, None
    except SQLAlchemyError as exc:
        db.session.rollback()
        return False, str(exc.__cause__ or exc).splitlines()[0]


def recent_passports(limit=20):
    try:
        return Passport.query.order_by(Passport.updated_at.desc()).limit(limit).all()
    except SQLAlchemyError:
        db.session.rollback()
        return []


def render_page(form, errors=None, passport=None, status=200):
    connected, db_error = db_status()
    return render_template(
        'passport.html',
        form=form,
        errors=errors or {},
        passport=passport,
        passports=recent_passports() if connected else [],
        db_connected=connected,
        db_error=db_error,
        regions=REGIONS,
        region_names=REGION_NAMES,
        norms_compliance=NORMS_COMPLIANCE,
        threshold=PROGRESSIVE_NORMS_THRESHOLD,
    ), status


@views.route('/', methods=['GET'])
def passport_page():
    passport_id = request.args.get('id', type=int)
    if passport_id:
        try:
            passport = db.session.get(Passport, passport_id)
        except SQLAlchemyError:
            db.session.rollback()
            passport = None
            flash('Нет подключения к базе данных', 'error')
        if passport is None:
            abort(404)
        return render_page(form_from_passport(passport), passport=passport)
    return render_page(empty_form())


@views.route('/', methods=['POST'])
def passport_save():
    form = form_from_request(request.form)
    passport_id = request.form.get('passport_id', type=int)
    passport = None
    if passport_id:
        try:
            passport = db.session.get(Passport, passport_id)
        except SQLAlchemyError:
            db.session.rollback()
        if passport is None:
            flash('Паспорт для изменения не найден', 'error')
            return render_page(form, status=404)

    clean, errors = validate(form)
    if errors:
        flash('Паспорт не сохранен, исправьте отмеченные поля', 'error')
        return render_page(form, errors, passport, status=422)

    try:
        is_new = passport is None
        passport = apply_to_passport(passport or Passport(), clean)
        if is_new:
            db.session.add(passport)
        db.session.commit()
    except SQLAlchemyError as exc:
        db.session.rollback()
        flash(f'Ошибка базы данных: {str(exc.__cause__ or exc).splitlines()[0]}', 'error')
        return render_page(form, errors, passport if passport_id else None, status=500)

    flash(f'Паспорт № {passport.id} {"сохранен" if is_new else "обновлен"}', 'success')
    return redirect(url_for('views.passport_page', id=passport.id))


@views.route('/health')
def health():
    connected, error = db_status()
    return jsonify({'app': 'ok', 'database': 'ok' if connected else 'error', 'error': error}), \
        200 if connected else 503
