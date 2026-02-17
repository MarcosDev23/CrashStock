from functools import wraps

from flask import flash, redirect, url_for
from flask_login import login_required, current_user


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if not getattr(current_user, "is_admin", False):
            flash("Acesso restrito: somente administradores.", "error")
            return redirect(url_for("main.home"))
        return view(*args, **kwargs)
    return wrapped
