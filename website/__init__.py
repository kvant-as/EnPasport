import os
from urllib.parse import quote_plus

from dotenv import load_dotenv
from flask import Flask, render_template
from flask_migrate import Migrate, upgrade
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect

load_dotenv()

db = SQLAlchemy()
migrate = Migrate()
csrf = CSRFProtect()

MIGRATIONS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'migrations')


def _env_flag(name, default='false'):
    return os.getenv(name, default).lower() in ('1', 'true', 'yes')


def build_database_uri():
    """Строка подключения к PostgreSQL.

    DATABASE_URL имеет приоритет. Иначе собирается из POSTGRES_*.
    Для совместимости с .env от enPlans понимает и postrgeuser /
    postrgepass / postrgedbname.
    """
    url = os.getenv('DATABASE_URL')
    if url:
        # Явно указываем драйвер psycopg2: postgres:// SQLAlchemy 2 не принимает,
        # а SQLAlchemy 2.1 для postgresql:// по умолчанию ищет psycopg 3.
        for prefix in ('postgres://', 'postgresql://'):
            if url.startswith(prefix):
                url = 'postgresql+psycopg2://' + url[len(prefix):]
        return url

    user = os.getenv('POSTGRES_USER') or os.getenv('postrgeuser') or 'postgres'
    password = os.getenv('POSTGRES_PASSWORD') or os.getenv('postrgepass') or ''
    host = os.getenv('POSTGRES_HOST', 'localhost')
    port = os.getenv('POSTGRES_PORT', '5432')
    name = os.getenv('POSTGRES_DB') or os.getenv('postrgedbname') or 'enpasport'
    auth = quote_plus(user) + (':' + quote_plus(password) if password else '')
    return f'postgresql+psycopg2://{auth}@{host}:{port}/{name}'


def create_app(test_config=None):
    app = Flask(__name__, static_url_path='/static')
    app.config.update(
        SECRET_KEY=os.getenv('SECRET_KEY', 'dev-secret-change-me'),
        SQLALCHEMY_DATABASE_URI=build_database_uri(),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SQLALCHEMY_ENGINE_OPTIONS={'pool_pre_ping': True},
        APP_NAME=os.getenv('APP_NAME', 'EnPasport'),
        AUTO_MIGRATE=_env_flag('AUTO_MIGRATE', 'true'),
        SEND_FILE_MAX_AGE_DEFAULT=0,
        WTF_CSRF_TIME_LIMIT=None,
    )
    if test_config:
        app.config.update(test_config)

    db.init_app(app)
    migrate.init_app(app, db, directory=MIGRATIONS_DIR)
    csrf.init_app(app)

    from . import models  # noqa: F401  (регистрация моделей для Alembic)

    from .routes.views import views
    app.register_blueprint(views, url_prefix='/')

    if app.config['AUTO_MIGRATE']:
        with app.app_context():
            try:
                upgrade(directory=MIGRATIONS_DIR)
            except Exception as exc:  # БД недоступна — приложение всё равно стартует
                app.logger.error('Не удалось применить миграции: %s', exc)

    from .utils.formatting import register_filters
    register_filters(app)

    @app.errorhandler(404)
    def page_not_found(e):
        return render_template('404.html'), 404

    return app
