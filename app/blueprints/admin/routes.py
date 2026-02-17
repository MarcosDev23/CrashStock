from flask import render_template, request, redirect, url_for, flash
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import User
from app.utils.decorators import admin_required
from . import bp


@bp.get("/usuarios")
@admin_required
def users_list():
    users = db.session.execute(
        db.select(User).order_by(User.created_at.desc())
    ).scalars().all()
    return render_template("admin/users_list.html", users=users)


@bp.get("/usuarios/novo")
@admin_required
def users_new():
    return render_template("admin/users_form.html")


@bp.post("/usuarios/novo")
@admin_required
def users_create():
    name = (request.form.get("name") or "").strip()
    email = (request.form.get("email") or "").strip().lower()
    password = request.form.get("password") or ""
    password2 = request.form.get("password2") or ""

    if not name:
        flash("Nome é obrigatório.", "error")
        return redirect(url_for("admin.users_new"))

    if not email or "@" not in email:
        flash("E-mail inválido.", "error")
        return redirect(url_for("admin.users_new"))

    if len(password) < 6:
        flash("A senha deve ter pelo menos 6 caracteres.", "error")
        return redirect(url_for("admin.users_new"))

    if password != password2:
        flash("As senhas não conferem.", "error")
        return redirect(url_for("admin.users_new"))

    user = User(name=name, email=email, is_admin=False)
    user.set_password(password)

    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        flash("Já existe um usuário com esse e-mail.", "error")
        return redirect(url_for("admin.users_new"))

    flash("Usuário criado com sucesso.", "success")
    return redirect(url_for("admin.users_list"))
