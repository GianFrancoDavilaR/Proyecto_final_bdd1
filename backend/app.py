from datetime import date

from flask import (
    Flask,
    render_template,
    request,
    redirect,
    jsonify,
    url_for,
    flash,
)

from . import operaciones as op

app = Flask(
    __name__,
    template_folder="../frontend/templates",
    static_folder="../frontend/static",
)

# Clave para poder usar flash (mensajes) y sesión
app.secret_key = "gian-bcp-superkey-123"


# =========================
#      LOGIN
# =========================

@app.route("/")
def login():
    return render_template("login.html")


@app.route("/buscar_clientes")
def buscar_clientes():
    q = request.args.get("q", "")
    return jsonify(op.buscar_clientes(q))


# =========================
#      REGISTRO CLIENTE NUEVO
# =========================

@app.route("/registro_cliente", methods=["GET", "POST"])
def registro_cliente():
    if request.method == "GET":
        # form_data sirve para repoblar campos si hubo errores
        return render_template("registro_cliente.html", form_data={})

    form = request.form

    dni = form["dni"].strip()
    nombres = form["nombres"].strip()
    apellidos = form["apellidos"].strip()
    fecha_nac = form["fecha_nac"].strip()
    email = form["email"].strip()
    telefono = form["telefono"].strip()
    direccion = form["direccion"].strip()
    tipo = form["tipo_cuenta"]
    moneda = form["moneda"]

    # Para repoblar en caso de error
    form_data = dict(form)

    # Validar fecha
    try:
        fecha_nacimiento = date.fromisoformat(fecha_nac)
    except ValueError:
        flash("La fecha de nacimiento no es válida.", "error")
        return render_template("registro_cliente.html", form_data=form_data)

    try:
        id_cliente = op.crear_cliente(
            dni, nombres, apellidos, fecha_nacimiento,
            email, telefono, direccion
        )
    except ValueError as ve:
        # Por ejemplo: DNI ya existe
        flash(str(ve), "error")
        return render_template("registro_cliente.html", form_data=form_data)
    except Exception as e:
        flash(f"Ocurrió un error al crear el cliente: {e}", "error")
        return render_template("registro_cliente.html", form_data=form_data)

    # Crear la cuenta asociada
    numero_cuenta = op.crear_cuenta_para_cliente(id_cliente, tipo, moneda)

    flash(f"Cliente creado y cuenta {numero_cuenta} abierta.", "success")
    return redirect(url_for("dashboard", id_cliente=id_cliente))


# =========================
#      DASHBOARD
# =========================

@app.route("/dashboard/<int:id_cliente>")
def dashboard(id_cliente):
    cliente = op.obtener_cliente(id_cliente)
    cuentas = op.cuentas_cliente(id_cliente)

    nombre_cliente = ""
    if cliente:
        nombre_cliente = f"{cliente['nombres']} {cliente['apellidos']}"

    return render_template(
        "dashboard.html",
        id_cliente=id_cliente,
        nombre_cliente=nombre_cliente,
        cuentas=cuentas,
    )


@app.route("/logout")
def logout():
    # Por ahora simplemente regresamos al login
    return redirect("/")


# =========================
#      NUEVA CUENTA (cliente existente)
# =========================

@app.route("/nueva_cuenta_view/<int:id_cliente>")
def nueva_cuenta_view(id_cliente):
    cliente = op.obtener_cliente(id_cliente)
    return render_template(
        "nueva_cuenta.html",
        id_cliente=id_cliente,
        cliente=cliente,
    )


@app.route("/nueva_cuenta", methods=["POST"])
def nueva_cuenta():
    id_cliente = int(request.form["id_cliente"])
    tipo = request.form["tipo_cuenta"]
    moneda = request.form["moneda"]

    op.crear_cuenta_para_cliente(id_cliente, tipo, moneda)

    flash("Cuenta creada correctamente.", "success")
    return redirect(url_for("dashboard", id_cliente=id_cliente))


# =========================
#      DEPÓSITO / RETIRO / TRANSFERENCIA
# =========================

@app.route("/deposito_view")
def deposito_view():
    return render_template(
        "deposito.html",
        cuenta=request.args["cuenta"],
        id_cliente=request.args["id_cliente"],
    )


@app.route("/retiro_view")
def retiro_view():
    return render_template(
        "retiro.html",
        cuenta=request.args["cuenta"],
        id_cliente=request.args["id_cliente"],
    )


@app.route("/transferencia_view")
def transferencia_view():
    return render_template(
        "transferencia.html",
        origen=request.args["origen"],
        id_cliente=request.args["id_cliente"],
    )


@app.route("/deposito", methods=["POST"])
def deposito():
    cuenta = request.form["cuenta"]
    monto = float(request.form["monto"])
    id_cliente = int(request.form["id_cliente"])

    op.depositar(cuenta, monto)
    flash("Depósito realizado con éxito.", "success")
    return redirect(url_for("dashboard", id_cliente=id_cliente))


@app.route("/retiro", methods=["POST"])
def retiro():
    cuenta = request.form["cuenta"]
    monto = float(request.form["monto"])
    id_cliente = int(request.form["id_cliente"])

    try:
        op.retirar(cuenta, monto)
        flash("Retiro realizado con éxito.", "success")
    except ValueError as ve:
        flash(str(ve), "error")

    return redirect(url_for("dashboard", id_cliente=id_cliente))


@app.route("/transferencia", methods=["POST"])
def transferencia():
    origen = request.form["origen"]
    destino = request.form["destino"]
    monto = float(request.form["monto"])
    id_cliente = int(request.form["id_cliente"])

    try:
        op.transferir(origen, destino, monto)
        flash("Transferencia realizada con éxito.", "success")
    except ValueError as ve:
        flash(str(ve), "error")

    return redirect(url_for("dashboard", id_cliente=id_cliente))


# =========================
#      MOVIMIENTOS
# =========================

@app.route("/movimientos/<cuenta>")
def ver_movimientos(cuenta):
    page = int(request.args.get("page", 0))
    movs = op.movimientos(cuenta, offset=page * 50, limit=50)
    return render_template(
        "movimientos.html",
        cuenta=cuenta,
        movs=movs,
        page=page,
    )


# =========================
#      AUTOCOMPLETE CUENTAS
# =========================

@app.route("/buscar_cuentas")
def buscar_cuentas():
    q = request.args.get("q", "")
    return jsonify(op.buscar_cuentas(q))
