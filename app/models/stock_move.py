from app.extensions import db


class StockMove(db.Model):
    __tablename__ = "stock_moves"

    id = db.Column(db.Integer, primary_key=True)

    product_id = db.Column(db.Integer, db.ForeignKey("products.id"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)

    # "IN" (entrada) ou "OUT" (saída)
    move_type = db.Column(db.String(3), nullable=False, index=True)

    amount = db.Column(db.Integer, nullable=False)  # sempre > 0
    note = db.Column(db.String(255), nullable=True)

    created_at = db.Column(db.DateTime, nullable=False, server_default=db.func.now(), index=True)

    product = db.relationship("Product", backref="moves")
    user = db.relationship("User", backref="moves")

    __table_args__ = (
        db.CheckConstraint("move_type in ('IN','OUT')", name="ck_stock_moves_type"),
        db.CheckConstraint("amount > 0", name="ck_stock_moves_amount_positive"),
    )
