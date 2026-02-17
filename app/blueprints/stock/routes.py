from datetime import datetime, timedelta

from flask import render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user

from app.extensions import db
from app.models import Product, StockMove
from . import bp


def _parse_date(s: str | None):
    if not s:
        return None
    try:
        return datetime.strptime(s, "%Y-%m-%d").date()
    except ValueError:
        return None


@bp.get("/movimentar/<int:product_id>")
@login_required
def move_form(product_id: int):
    product = db.session.get(Product, product_id)
    if not product:
        flash("Produto não encontrado.", "error")
        return redirect(url_for("products.list_products"))

    return render_template("stock/move.html", product=product)


@bp.post("/movimentar/<int:product_id>")
@login_required
def move_submit(product_id: int):
    product = db.session.get(Product, product_id)
    if not product:
        flash("Produto não encontrado.", "error")
        return redirect(url_for("products.list_products"))

    move_type = (request.form.get("move_type") or "").strip().upper()
    amount_raw = request.form.get("amount") or ""
    note = (request.form.get("note") or "").strip() or None

    # valida tipo
    if move_type not in ("IN", "OUT"):
        flash("Tipo de movimentação inválido.", "error")
        return redirect(url_for("stock.move_form", product_id=product_id))

    # valida quantidade
    try:
        amount = int(amount_raw)
    except ValueError:
        flash("Quantidade inválida.", "error")
        return redirect(url_for("stock.move_form", product_id=product_id))

    if amount <= 0:
        flash("A quantidade deve ser maior que zero.", "error")
        return redirect(url_for("stock.move_form", product_id=product_id))

    # regra: não permitir saída maior que estoque
    if move_type == "OUT" and amount > product.quantity:
        flash("Saída maior que o estoque atual. Operação bloqueada.", "error")
        return redirect(url_for("stock.move_form", product_id=product_id))

    # aplica alteração + cria movimentação (com commit/rollback)
    try:
        if move_type == "IN":
            product.quantity += amount
        else:
            product.quantity -= amount

        move = StockMove(
            product_id=product.id,
            user_id=current_user.id,
            move_type=move_type,
            amount=amount,
            note=note,
        )

        db.session.add(move)
        db.session.commit()

    except Exception:
        db.session.rollback()
        flash("Falha ao registrar movimentação.", "error")
        return redirect(url_for("stock.move_form", product_id=product_id))

    flash("Movimentação registrada.", "success")
    return redirect(url_for("products.list_products"))


@bp.get("/historico")
@login_required
def history():
    move_type = (request.args.get("tipo") or "").strip().upper()  # IN/OUT ou vazio
    product_id_raw = (request.args.get("produto_id") or "").strip()

    start = _parse_date(request.args.get("inicio"))
    end = _parse_date(request.args.get("fim"))

    stmt = db.select(StockMove).order_by(StockMove.created_at.desc())

    if move_type in ("IN", "OUT"):
        stmt = stmt.where(StockMove.move_type == move_type)

    if product_id_raw.isdigit():
        stmt = stmt.where(StockMove.product_id == int(product_id_raw))

    if start:
        stmt = stmt.where(StockMove.created_at >= datetime.combine(start, datetime.min.time()))

    if end:
        # inclui o dia final inteiro
        stmt = stmt.where(
            StockMove.created_at < datetime.combine(end + timedelta(days=1), datetime.min.time())
        )

    moves = db.session.execute(stmt).scalars().all()

    products = db.session.execute(
        db.select(Product).order_by(Product.name.asc())
    ).scalars().all()

    return render_template(
        "stock/history.html",
        moves=moves,
        products=products,
        filters={
            "tipo": move_type,
            "produto_id": product_id_raw,
            "inicio": request.args.get("inicio") or "",
            "fim": request.args.get("fim") or "",
        },
    )
