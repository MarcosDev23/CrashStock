from datetime import datetime, timedelta

from flask import render_template, request, jsonify
from flask_login import login_required
from sqlalchemy import func, case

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


def _apply_filters(stmt, product_id: int | None, start_date, end_date):
    if product_id is not None:
        stmt = stmt.where(StockMove.product_id == product_id)

    if start_date:
        stmt = stmt.where(StockMove.created_at >= datetime.combine(start_date, datetime.min.time()))

    if end_date:
        stmt = stmt.where(
            StockMove.created_at < datetime.combine(end_date + timedelta(days=1), datetime.min.time())
        )

    return stmt


@bp.get("/")
@login_required
def index():
    products = db.session.execute(
        db.select(Product).order_by(Product.name.asc())
    ).scalars().all()

    return render_template("dashboard/index.html", products=products)


@bp.get("/dados")
@login_required
def data():
    # filtros do request
    product_id_raw = (request.args.get("produto_id") or "").strip()
    product_id = int(product_id_raw) if product_id_raw.isdigit() else None

    start = _parse_date(request.args.get("inicio"))
    end = _parse_date(request.args.get("fim"))

    # se não passar datas: padrão últimos 30 dias
    if not start and not end:
        end_date = datetime.now().date()
        start_date = end_date - timedelta(days=29)
    else:
        # se só um lado vier, completa com 30 dias
        if start and not end:
            start_date = start
            end_date = start_date + timedelta(days=29)
        elif end and not start:
            end_date = end
            start_date = end_date - timedelta(days=29)
        else:
            start_date = start
            end_date = end

    # corrige se vier invertido
    if start_date > end_date:
        start_date, end_date = end_date, start_date

    # ---- CARDS (produtos e críticos) ----
    total_products = db.session.execute(
        db.select(func.count(Product.id))
    ).scalar_one()

    critical_products = db.session.execute(
        db.select(func.count(Product.id)).where(Product.quantity <= Product.min_stock)
    ).scalar_one()

    # ---- TOTALS IN/OUT no período + filtro produto ----
    totals_stmt = db.select(
        func.coalesce(func.sum(case((StockMove.move_type == "IN", StockMove.amount), else_=0)), 0).label("total_in"),
        func.coalesce(func.sum(case((StockMove.move_type == "OUT", StockMove.amount), else_=0)), 0).label("total_out"),
        func.count(StockMove.id).label("total_moves"),
    ).select_from(StockMove)

    totals_stmt = _apply_filters(totals_stmt, product_id, start, end)

    totals = db.session.execute(totals_stmt).one()
    total_in = int(totals.total_in)
    total_out = int(totals.total_out)
    total_moves = int(totals.total_moves)

    # ---- GRÁFICO por dia (ROBUSTO SQLITE) ----
    dialect = db.engine.dialect.name

    if dialect == "sqlite":
        # retorna string "YYYY-MM-DD" sempre
        day_expr = func.strftime("%Y-%m-%d", StockMove.created_at).label("day")
    else:
        # fallback p/ outros bancos
        day_expr = func.date(StockMove.created_at).label("day")

    group_stmt = db.select(
        day_expr,
        func.coalesce(func.sum(case((StockMove.move_type == "IN", StockMove.amount), else_=0)), 0).label("in_sum"),
        func.coalesce(func.sum(case((StockMove.move_type == "OUT", StockMove.amount), else_=0)), 0).label("out_sum"),
    ).select_from(StockMove)

    # aqui o gráfico usa o range start_date/end_date (padrão últimos 30 dias)
    group_stmt = _apply_filters(group_stmt, product_id, start_date, end_date)

    group_stmt = group_stmt.group_by(day_expr).order_by(day_expr.asc())

    rows = db.session.execute(group_stmt).all()

    # mapeia por "YYYY-MM-DD"
    by_day = {str(r.day): (int(r.in_sum), int(r.out_sum)) for r in rows}

    labels = []
    series_in = []
    series_out = []

    d = start_date
    while d <= end_date:
        key = d.isoformat()  # "YYYY-MM-DD"
        in_sum, out_sum = by_day.get(key, (0, 0))

        labels.append(d.strftime("%d/%m"))
        series_in.append(in_sum)
        series_out.append(out_sum)

        d += timedelta(days=1)

    return jsonify(
        cards={
            "total_products": int(total_products),
            "critical_products": int(critical_products),
            "total_in": total_in,
            "total_out": total_out,
            "total_moves": total_moves,
        },
        chart={
            "labels": labels,
            "in": series_in,
            "out": series_out,
        },
    )
