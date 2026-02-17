from flask import render_template, request, redirect, url_for, flash, send_file, current_app, abort
from flask_login import login_required
from sqlalchemy.exc import IntegrityError
from app.utils.decorators import admin_required
from app.extensions import db
from app.models import Product, StockMove  
from . import bp
from qrcode.constants import ERROR_CORRECT_M
import io
import qrcode
import os
import uuid
from werkzeug.utils import secure_filename

ALLOWED_EXTS = {".png", ".jpg", ".jpeg", ".webp"}

# rota para listar produtos, exige login
@bp.get("/")
@login_required
def list_products():
    q = (request.args.get("q") or "").strip()

    stmt = db.select(Product).order_by(Product.name.asc())
    if q:
        like = f"%{q}%"
        stmt = stmt.where((Product.name.ilike(like)) | (Product.code.ilike(like)))

    products = db.session.execute(stmt).scalars().all()
    return render_template("products/list.html", products=products, q=q)

# função para obter diretório de uploads dos produtos
def _uploads_dir_products() -> str:
    # mais robusto do que bp.root_path + ".."
    return os.path.join(current_app.static_folder, "uploads", "products")

# função para deletar imagem do produto, ignorando se não existir
def _delete_product_image(filename: str | None) -> None:
    if not filename:
        return
    path = os.path.join(_uploads_dir_products(), filename)
    try:
        os.remove(path)
    except FileNotFoundError:
        pass

# função para salvar imagem do produto, retorna (filename, error)
def _save_product_image(file_storage):
    if not file_storage or not file_storage.filename:
        return None, None  # (filename, error)

    filename = secure_filename(file_storage.filename)
    _, ext = os.path.splitext(filename.lower())

    if ext not in ALLOWED_EXTS:
        return None, "Formato de imagem inválido. Use PNG/JPG/JPEG/WEBP."

    new_name = f"{uuid.uuid4().hex}{ext}"
    upload_dir = _uploads_dir_products()
    os.makedirs(upload_dir, exist_ok=True)

    file_storage.save(os.path.join(upload_dir, new_name))
    return new_name, None

# rota para criar produto (processar formulário), exige login
@bp.get("/novo")
@login_required
# se quiser travar só admin:
# @admin_required
def new_product():
    return render_template("products/form.html", product=None)

# rota para criar produto, exige login
@bp.post("/novo")
@login_required
# se quiser travar só admin:
# @admin_required
def create_product():
    name = (request.form.get("name") or "").strip()
    code = (request.form.get("code") or "").strip()
    quantity = request.form.get("quantity") or "0"
    min_stock = request.form.get("min_stock") or "0"
    location = (request.form.get("location") or "").strip() or None

    if not name:
        flash("Nome é obrigatório.", "error")
        return redirect(url_for("products.new_product"))
    if not code:
        flash("Código é obrigatório.", "error")
        return redirect(url_for("products.new_product"))

    try:
        quantity_i = int(quantity)
        min_stock_i = int(min_stock)
    except ValueError:
        flash("Quantidade e estoque mínimo devem ser números inteiros.", "error")
        return redirect(url_for("products.new_product"))

    if quantity_i < 0 or min_stock_i < 0:
        flash("Quantidade e estoque mínimo não podem ser negativos.", "error")
        return redirect(url_for("products.new_product"))

    # ---- imagem (opcional) ----
    img_file = request.files.get("image")
    image_filename, err = _save_product_image(img_file)
    if err:
        flash(err, "error")
        return redirect(url_for("products.new_product"))

    product = Product(
        name=name,
        code=code,
        quantity=quantity_i,
        min_stock=min_stock_i,
        location=location,
        image_filename=image_filename,
    )

    db.session.add(product)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        # se salvou imagem, remove para não ficar órfã
        _delete_product_image(image_filename)
        flash("Já existe um produto com esse código.", "error")
        return redirect(url_for("products.new_product"))

    flash("Produto criado com sucesso.", "success")
    return redirect(url_for("products.list_products"))


@bp.post("/<int:product_id>/atualizar")
@login_required
# se quiser travar só admin:
# @admin_required
def update_product(product_id: int):
    product = db.session.get(Product, product_id)
    if not product:
        flash("Produto não encontrado.", "error")
        return redirect(url_for("products.list_products"))

    name = (request.form.get("name") or "").strip()
    code = (request.form.get("code") or "").strip()
    quantity = request.form.get("quantity") or "0"
    min_stock = request.form.get("min_stock") or "0"
    location = (request.form.get("location") or "").strip() or None

    if not name:
        flash("Nome é obrigatório.", "error")
        return redirect(url_for("products.edit_product", product_id=product_id))
    if not code:
        flash("Código é obrigatório.", "error")
        return redirect(url_for("products.edit_product", product_id=product_id))

    try:
        quantity_i = int(quantity)
        min_stock_i = int(min_stock)
    except ValueError:
        flash("Quantidade e estoque mínimo devem ser números inteiros.", "error")
        return redirect(url_for("products.edit_product", product_id=product_id))

    if quantity_i < 0 or min_stock_i < 0:
        flash("Quantidade e estoque mínimo não podem ser negativos.", "error")
        return redirect(url_for("products.edit_product", product_id=product_id))

    # ---- imagem (opcional) ----
    img_file = request.files.get("image")
    new_image_filename = None
    if img_file and img_file.filename:
        new_image_filename, err = _save_product_image(img_file)
        if err:
            flash(err, "error")
            return redirect(url_for("products.edit_product", product_id=product_id))

    product.name = name
    product.code = code
    product.quantity = quantity_i
    product.min_stock = min_stock_i
    product.location = location

    old_image = product.image_filename
    if new_image_filename:
        product.image_filename = new_image_filename

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        # remove a nova imagem se salvou e falhou
        _delete_product_image(new_image_filename)
        flash("Já existe um produto com esse código.", "error")
        return redirect(url_for("products.edit_product", product_id=product_id))

    # se trocou imagem e commit deu certo, apaga a antiga
    if new_image_filename:
        _delete_product_image(old_image)

    flash("Produto atualizado com sucesso.", "success")
    return redirect(url_for("products.list_products"))

# rota para excluir produto, exige admin
@bp.post("/<int:product_id>/excluir")
@admin_required
def delete_product(product_id: int):
    product = db.session.get(Product, product_id)
    if not product:
        flash("Produto não encontrado.", "error")
        return redirect(url_for("products.list_products"))

    # regra segura: não excluir se já tem histórico
    moves_count = db.session.execute(
        db.select(db.func.count(StockMove.id)).where(StockMove.product_id == product_id)
    ).scalar_one()

    if moves_count > 0:
        flash("Não é possível excluir: existe histórico de movimentações. Arquive o produto em vez de excluir.", "error")
        return redirect(url_for("products.list_products"))

    # apaga arquivo de imagem junto
    _delete_product_image(product.image_filename)

    db.session.delete(product)
    db.session.commit()

    flash("Produto excluído.", "success")
    return redirect(url_for("products.list_products"))

# rota pública para gerar QR code do produto, sem exigir login
@bp.get("/<int:product_id>/qrcode.png")
def product_qrcode_png(product_id: int):
    product = db.session.get(Product, product_id)
    if not product:
        flash("Produto não encontrado.", "error")
        return redirect(url_for("products.list_products"))

    # Base pública (IP da sua máquina na rede)
    base = (current_app.config.get("PUBLIC_BASE_URL") or "").rstrip("/")
    if not base:
        # fallback: usa o host da requisição atual
        base = request.url_root.rstrip("/")

    # Caminho interno da etiqueta
    label_path = url_for("products.product_public", product_id=product.id)
    payload = f"{base}{label_path}"

    # URL final que o celular vai abrir
    payload = f"{base}{label_path}"

    # QR Code com qualidade melhor
    qr = qrcode.QRCode(
        version=None,
        error_correction=ERROR_CORRECT_M,
        box_size=10,
        border=4,
    )
    qr.add_data(payload)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")

    # Retorna PNG
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)

    filename = f"qrcode_{product.code}.png"
    return send_file(buf, mimetype="image/png", download_name=filename)

# rota pública para mostrar etiqueta do produto, sem exigir login
@bp.get("/<int:product_id>/etiqueta")
def product_label(product_id: int):
    product = db.session.get(Product, product_id)
    if not product:
        flash("Produto não encontrado.", "error")
        return redirect(url_for("products.list_products"))

    return render_template("products/label.html", product=product)

# rota para editar produto (página de formulário), exige login
@bp.get("/<int:product_id>/editar")
@login_required
def edit_product(product_id: int):
    product = db.session.get(Product, product_id)
    if not product:
        flash("Produto não encontrado.", "error")
        return redirect(url_for("products.list_products"))

    return render_template("products/form.html", product=product)

# rota pública para mostrar detalhes essenciais do produto, sem exigir login
@bp.get("/<int:product_id>/publico")
def product_public(product_id: int):
    product = db.session.get(Product, product_id)
    if not product:
        abort(404)

    # só o necessário para o público
    return render_template("products/public.html", product=product)