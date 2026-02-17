from flask import render_template, jsonify
from flask_login import login_required
from sqlalchemy import func

from app.extensions import db
from app.models import Product, StockMove
from . import bp


@bp.get("/")
@login_required
def home():
    total_products = db.session.execute(
        db.select(func.count(Product.id))
    ).scalar_one()

    critical_products = db.session.execute(
        db.select(func.count(Product.id)).where(Product.quantity <= Product.min_stock)
    ).scalar_one()

    latest_moves = db.session.execute(
        db.select(StockMove).order_by(StockMove.created_at.desc()).limit(5)
    ).scalars().all()

    critical_list = db.session.execute(
        db.select(Product)
        .where(Product.quantity <= Product.min_stock)
        .order_by((Product.min_stock - Product.quantity).desc())
        .limit(5)
    ).scalars().all()

    return render_template(
        "home.html",
        total_products=total_products,
        critical_products=critical_products,
        latest_moves=latest_moves,
        critical_list=critical_list,
    )


@bp.get("/health")
def health():
    return jsonify(status="ok")
