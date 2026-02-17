from __future__ import annotations

from pathlib import Path
from getpass import getpass

import click
from dotenv import load_dotenv
from flask import Flask, request, redirect, url_for
from flask.cli import with_appcontext
from flask_login import current_user

from .config import get_config
from .extensions import db, migrate, login_manager


def create_app() -> Flask:
    load_dotenv()

    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(get_config())

    # Garante a pasta "instance/"
    Path(app.instance_path).mkdir(parents=True, exist_ok=True)

    # Default do banco (se o config/.env vier vazio/None)
    if not app.config.get("SQLALCHEMY_DATABASE_URI"):
        app.config["SQLALCHEMY_DATABASE_URI"] = (
            f"sqlite:///{Path(app.instance_path) / 'crashstock.sqlite'}"
        )

    app.config.setdefault("SQLALCHEMY_TRACK_MODIFICATIONS", False)

    # Extensões
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)

    # Para onde mandar quando exigir login
    login_manager.login_view = "auth.login"

    # Importa models para o Alembic enxergar as tabelas
    from .models import User, Product, StockMove  # noqa: F401

    # user_loader
    @login_manager.user_loader
    def load_user(user_id: str):
        try:
            return db.session.get(User, int(user_id))
        except (TypeError, ValueError):
            return None

    # Detecta mobile (bom o suficiente para o seu caso)
    def _is_mobile() -> bool:
        ua = (request.user_agent.string or "").lower()
        return any(x in ua for x in ["mobi", "android", "iphone", "ipad"])

    # 🔒 Regras de acesso:
    # - Mobile: só pode ver a página pública do produto e o PNG do QR + static
    # - Desktop: pode usar o sistema, mas exige login (auth e static liberados)
    @app.before_request
    def access_control():
        if request.endpoint is None:
            return

        # libera arquivos estáticos sempre
        if request.endpoint.startswith("static"):
            return

        # endpoints públicos (devem funcionar no celular)
        public_endpoints = {
            "products.product_public",
            "products.product_qrcode_png",
        }
        if request.endpoint in public_endpoints:
            return

        # se for mobile: bloqueia todo o resto (inclusive login)
        if _is_mobile():
            return ("Acesso restrito ao desktop.", 403)

        # desktop: libera auth para poder logar
        if request.endpoint.startswith("auth."):
            return

        # desktop: resto exige login
        if current_user.is_authenticated:
            return

        return redirect(url_for("auth.login", next=request.full_path))

    # Blueprints
    from .blueprints.main import bp as main_bp
    from .blueprints.auth import bp as auth_bp
    from .blueprints.products import bp as products_bp
    from .blueprints.stock import bp as stock_bp
    from .blueprints.dashboard import bp as dashboard_bp
    from .blueprints.admin import bp as admin_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(products_bp)
    app.register_blueprint(stock_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(admin_bp)

    # CLI: criar admin
    @app.cli.command("create-admin")
    @with_appcontext
    @click.option("--name", prompt=True)
    @click.option("--email", prompt=True)
    def create_admin(name: str, email: str):
        email = email.strip().lower()

        pwd = getpass("Senha do admin: ")
        pwd2 = getpass("Confirme a senha: ")
        if pwd != pwd2:
            raise click.ClickException("As senhas não conferem.")

        existing = db.session.execute(
            db.select(User).where(User.email == email)
        ).scalar_one_or_none()

        if existing:
            raise click.ClickException("Já existe um usuário com esse e-mail.")

        user = User(name=name.strip(), email=email, is_admin=True)
        user.set_password(pwd)

        db.session.add(user)
        db.session.commit()

        click.echo("Admin criado com sucesso ✅")

    return app
