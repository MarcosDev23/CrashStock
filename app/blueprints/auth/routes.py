from flask import render_template, request, redirect, url_for, flash
from flask_login import login_user, logout_user, login_required

from app.extensions import db
from app.models import User
from . import bp


@bp.get("/login")
def login():
    return render_template("auth/login.html")


@bp.post("/login")
def login_post():
    email = (request.form.get("email") or "").strip().lower()
    password = request.form.get("password") or ""

    if not email or not password:
        flash("Preencha e-mail e senha.", "error")
        return redirect(url_for("auth.login"))

    user = db.session.execute(
        db.select(User).where(User.email == email)
    ).scalar_one_or_none()

    if not user or not user.check_password(password):
        flash("Credenciais inválidas.", "error")
        return redirect(url_for("auth.login"))

    login_user(user)

    next_url = request.args.get("next")
    return redirect(next_url or url_for("main.home"))


@bp.get("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("main.home"))
