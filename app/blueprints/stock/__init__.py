from flask import Blueprint

bp = Blueprint("stock", __name__, url_prefix="/estoque")

from . import routes  # noqa: E402,F401
