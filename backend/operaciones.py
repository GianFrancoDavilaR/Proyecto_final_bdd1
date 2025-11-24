from datetime import datetime
import psycopg2
from psycopg2 import errors
import psycopg2.extras
from .db import Database
import random

db = Database()

# ============================================================
#  UTIL: SINCRONIZAR SECUENCIA DE TRANSACCIONES
# ============================================================
def _sync_transacciones_sequence(cur):
    """
    Sincroniza la secuencia de id_transaccion con el MAX(id_transaccion).
    Esto repara automáticamente cualquier desfase producido por dumps.
    """
    cur.execute("""
        SELECT setval(
            pg_get_serial_sequence('transacciones', 'id_transaccion'),
            COALESCE(MAX(id_transaccion), 0) + 1,
            false
        )
        FROM transacciones;
    """)

def _sync_clientes_sequence(cur):
    """
    Sincroniza la secuencia de id_cliente con el MAX(id_cliente).
    Arregla cualquier desfase causado por cargas de datos (dumps).
    """
    cur.execute("""
        SELECT setval(
            pg_get_serial_sequence('clientes', 'id_cliente'),
            COALESCE(MAX(id_cliente), 0) + 1,
            false
        )
        FROM clientes;
    """)


# ============================================================
#  BUSCAR CLIENTES (AUTOCOMPLETE)
# ============================================================
def buscar_clientes(termino, limit=20):
    conn = db.conn()
    try:
        sql = """
        SELECT id_cliente,
               nombres || ' ' || apellidos AS nombre
        FROM clientes
        WHERE nombres ILIKE %s
           OR apellidos ILIKE %s
        ORDER BY nombres, apellidos
        LIMIT %s;
        """

        patron = f"%{termino}%"

        with conn.cursor(cursor_factory=psycopg2.extras.DictCursor) as cur:
            cur.execute(sql, (patron, patron, limit))
            return [dict(r) for r in cur.fetchall()]
    finally:
        db.release(conn)


# ============================================================
#  BUSCAR CUENTAS PARA AUTOCOMPLETE EN TRANSFERENCIA
# ============================================================
def buscar_cuentas(termino, limit=10):
    conn = db.conn()
    try:
        sql = """
        SELECT numero_cuenta
        FROM cuentas
        WHERE numero_cuenta ILIKE %s
        ORDER BY numero_cuenta
        LIMIT %s;
        """
        patron = f"%{termino}%"

        with conn.cursor(cursor_factory=psycopg2.extras.DictCursor) as cur:
            cur.execute(sql, (patron, limit))
            return [dict(r) for r in cur.fetchall()]
    finally:
        db.release(conn)


# ============================================================
#  CUENTAS DE UN CLIENTE
# ============================================================
def cuentas_cliente(id_cliente):
    conn = db.conn()
    try:
        sql = """
        SELECT numero_cuenta, tipo, moneda, saldo_actual, estado
        FROM cuentas
        WHERE id_cliente = %s;
        """

        with conn.cursor(cursor_factory=psycopg2.extras.DictCursor) as cur:
            cur.execute(sql, (id_cliente,))
            return [dict(r) for r in cur.fetchall()]
    finally:
        db.release(conn)


# ============================================================
#  OBTENER UNA CUENTA POR NÚMERO
# ============================================================
def obtener_cuenta(numero):
    conn = db.conn()
    try:
        sql = """
        SELECT numero_cuenta, saldo_actual, estado
        FROM cuentas
        WHERE numero_cuenta = %s;
        """

        with conn.cursor(cursor_factory=psycopg2.extras.DictCursor) as cur:
            cur.execute(sql, (numero,))
            r = cur.fetchone()
            return dict(r) if r else None
    finally:
        db.release(conn)


# ============================================================
#  DEPÓSITO (CON RECUPERACIÓN AUTOMÁTICA DE SECUENCIA)
# ============================================================
def depositar(cuenta, monto):
    conn = db.conn()
    try:
        with conn.cursor() as cur:
            try:
                # Actualizar saldo
                cur.execute(
                    "UPDATE cuentas SET saldo_actual = saldo_actual + %s WHERE numero_cuenta = %s",
                    (monto, cuenta)
                )

                # Insertar transacción
                cur.execute("""
                    INSERT INTO transacciones
                        (cuenta_origen, tipo, monto, descripcion)
                    VALUES (%s, 'deposito', %s, 'Depósito')
                """, (cuenta, monto))

            except errors.UniqueViolation:
                # Secuencia rota → sincronizamos y reintentamos
                conn.rollback()

                with conn.cursor() as cur2:
                    _sync_transacciones_sequence(cur2)
                conn.commit()

                # Reintento
                with conn.cursor() as cur3:
                    cur3.execute(
                        "UPDATE cuentas SET saldo_actual = saldo_actual + %s WHERE numero_cuenta = %s",
                        (monto, cuenta)
                    )
                    cur3.execute("""
                        INSERT INTO transacciones
                            (cuenta_origen, tipo, monto, descripcion)
                        VALUES (%s, 'deposito', %s, 'Depósito')
                    """, (cuenta, monto))

        conn.commit()

    finally:
        db.release(conn)


# ============================================================
#  RETIRO
# ============================================================
def retirar(cuenta, monto):
    conn = db.conn()
    try:
        with conn.cursor() as cur:
            try:
                # Bloquear cuenta
                cur.execute(
                    "SELECT saldo_actual FROM cuentas WHERE numero_cuenta = %s FOR UPDATE",
                    (cuenta,)
                )

                saldo = cur.fetchone()[0]
                if saldo < monto:
                    raise ValueError("Saldo insuficiente")

                # Actualizar saldo
                cur.execute(
                    "UPDATE cuentas SET saldo_actual = saldo_actual - %s WHERE numero_cuenta = %s",
                    (monto, cuenta)
                )

                # Registrar transacción
                cur.execute("""
                    INSERT INTO transacciones
                        (cuenta_origen, tipo, monto, descripcion)
                    VALUES (%s, 'retiro', %s, 'Retiro')
                """, (cuenta, monto))

            except errors.UniqueViolation:
                conn.rollback()

                with conn.cursor() as cur2:
                    _sync_transacciones_sequence(cur2)
                conn.commit()

                with conn.cursor() as cur3:
                    cur3.execute(
                        "SELECT saldo_actual FROM cuentas WHERE numero_cuenta = %s FOR UPDATE",
                        (cuenta,)
                    )
                    saldo = cur3.fetchone()[0]

                    if saldo < monto:
                        raise ValueError("Saldo insuficiente")

                    cur3.execute(
                        "UPDATE cuentas SET saldo_actual = saldo_actual - %s WHERE numero_cuenta = %s",
                        (monto, cuenta)
                    )
                    cur3.execute("""
                        INSERT INTO transacciones
                            (cuenta_origen, tipo, monto, descripcion)
                        VALUES (%s, 'retiro', %s, 'Retiro')
                    """, (cuenta, monto))

        conn.commit()

    finally:
        db.release(conn)


# ============================================================
#  TRANSFERENCIA
# ============================================================
def transferir(origen, destino, monto):
    conn = db.conn()
    try:
        with conn.cursor() as cur:
            try:
                # Bloquear origen
                cur.execute(
                    "SELECT saldo_actual FROM cuentas WHERE numero_cuenta = %s FOR UPDATE",
                    (origen,)
                )
                saldo_origen = cur.fetchone()[0]

                if saldo_origen < monto:
                    raise ValueError("Saldo insuficiente")

                # Bloquear destino
                cur.execute(
                    "SELECT saldo_actual FROM cuentas WHERE numero_cuenta = %s FOR UPDATE",
                    (destino,)
                )
                if not cur.fetchone():
                    raise ValueError("La cuenta destino no existe.")

                # actualizar ambos saldos
                cur.execute(
                    "UPDATE cuentas SET saldo_actual = saldo_actual - %s WHERE numero_cuenta = %s",
                    (monto, origen)
                )
                cur.execute(
                    "UPDATE cuentas SET saldo_actual = saldo_actual + %s WHERE numero_cuenta = %s",
                    (monto, destino)
                )

                # registrar transacción
                cur.execute("""
                    INSERT INTO transacciones
                        (cuenta_origen, cuenta_destino, tipo, monto, descripcion)
                    VALUES (%s, %s, 'transferencia', %s, 'Transferencia')
                """, (origen, destino, monto))

            except errors.UniqueViolation:
                conn.rollback()

                with conn.cursor() as cur2:
                    _sync_transacciones_sequence(cur2)
                conn.commit()

                # Reintento
                with conn.cursor() as cur3:
                    cur3.execute(
                        "SELECT saldo_actual FROM cuentas WHERE numero_cuenta = %s FOR UPDATE",
                        (origen,)
                    )
                    saldo_origen = cur3.fetchone()[0]

                    if saldo_origen < monto:
                        raise ValueError("Saldo insuficiente")

                    cur3.execute(
                        "SELECT saldo_actual FROM cuentas WHERE numero_cuenta = %s FOR UPDATE",
                        (destino,)
                    )
                    if not cur3.fetchone():
                        raise ValueError("La cuenta destino no existe.")

                    cur3.execute(
                        "UPDATE cuentas SET saldo_actual = saldo_actual - %s WHERE numero_cuenta = %s",
                        (monto, origen)
                    )
                    cur3.execute(
                        "UPDATE cuentas SET saldo_actual = saldo_actual + %s WHERE numero_cuenta = %s",
                        (monto, destino)
                    )
                    cur3.execute("""
                        INSERT INTO transacciones
                            (cuenta_origen, cuenta_destino, tipo, monto, descripcion)
                        VALUES (%s, %s, 'transferencia', %s, 'Transferencia')
                    """, (origen, destino, monto))

        conn.commit()

    finally:
        db.release(conn)


# ============================================================
#  MOVIMIENTOS PAGINADOS
# ============================================================
def movimientos(cuenta, offset=0, limit=50):
    conn = db.conn()
    try:
        sql = """
        SELECT fecha_hora, tipo, monto, descripcion,
               cuenta_origen, cuenta_destino
        FROM transacciones
        WHERE cuenta_origen = %s OR cuenta_destino = %s
        ORDER BY fecha_hora DESC
        LIMIT %s OFFSET %s;
        """

        with conn.cursor(cursor_factory=psycopg2.extras.DictCursor) as cur:
            cur.execute(sql, (cuenta, cuenta, limit, offset))
            return [dict(r) for r in cur.fetchall()]
    finally:
        db.release(conn)


def obtener_cliente(id_cliente):
    """
    Devuelve datos básicos de un cliente (nombres, apellidos, etc.)
    """
    conn = db.conn()
    try:
        sql = """
        SELECT id_cliente, nombres, apellidos
        FROM clientes
        WHERE id_cliente = %s;
        """
        with conn.cursor(cursor_factory=psycopg2.extras.DictCursor) as cur:
            cur.execute(sql, (id_cliente,))
            r = cur.fetchone()
            return dict(r) if r else None
    finally:
        db.release(conn)
def crear_cliente(dni_ce, nombres, apellidos, fecha_nacimiento,
                  email, telefono, direccion):
    """
    Crea un nuevo cliente validando:
    - que el DNI no esté ya registrado
    - que la secuencia de id_cliente no esté desfasada (self-healing)
    """
    conn = db.conn()
    try:
        with conn.cursor() as cur:
            # 1) Validar si ya existe un cliente con ese DNI
            cur.execute(
                "SELECT id_cliente FROM clientes WHERE dni_ce = %s",
                (dni_ce,)
            )
            row = cur.fetchone()
            if row:
                # NO creamos nada, devolvemos un error controlado
                raise ValueError("Ya existe un cliente registrado con ese DNI.")

            # 2) Intentar insertar normalmente
            try:
                cur.execute("""
                    INSERT INTO clientes
                        (dni_ce, nombres, apellidos, fecha_nacimiento,
                         email, telefono, direccion)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    RETURNING id_cliente;
                """, (dni_ce, nombres, apellidos, fecha_nacimiento,
                      email, telefono, direccion))
                id_cliente = cur.fetchone()[0]

            except errors.UniqueViolation:
                # 3) Si falla por PK duplicado, reparamos la secuencia y reintentamos una sola vez
                conn.rollback()
                with conn.cursor() as cur2:
                    _sync_clientes_sequence(cur2)
                conn.commit()

                with conn.cursor() as cur3:
                    # volvemos a validar DNI por seguridad
                    cur3.execute(
                        "SELECT id_cliente FROM clientes WHERE dni_ce = %s",
                        (dni_ce,)
                    )
                    row2 = cur3.fetchone()
                    if row2:
                        raise ValueError("Ya existe un cliente registrado con ese DNI.")

                    cur3.execute("""
                        INSERT INTO clientes
                            (dni_ce, nombres, apellidos, fecha_nacimiento,
                             email, telefono, direccion)
                        VALUES (%s, %s, %s, %s, %s, %s, %s)
                        RETURNING id_cliente;
                    """, (dni_ce, nombres, apellidos, fecha_nacimiento,
                          email, telefono, direccion))
                    id_cliente = cur3.fetchone()[0]

        conn.commit()
        return id_cliente

    finally:
        db.release(conn)



def crear_cuenta_para_cliente(id_cliente, tipo, moneda):
    conn = db.conn()
    try:
        with conn.cursor() as cur:
            numero_cuenta = _generar_numero_cuenta_unico(cur)
            cur.execute("""
                INSERT INTO cuentas
                    (numero_cuenta, id_cliente, tipo, moneda)
                VALUES (%s, %s, %s, %s)
            """, (numero_cuenta, id_cliente, tipo, moneda))
        conn.commit()
        return numero_cuenta
    finally:
        db.release(conn)
def _generar_numero_cuenta_unico(cur):
    """
    Genera un número de cuenta estilo BCP (18 dígitos),
    verificando que no exista ya en la tabla cuentas.
    """
    while True:
        # 10 + 16 dígitos aleatorios -> 18 dígitos
        numero = "10" + "".join(str(random.randint(0, 9)) for _ in range(16))
        cur.execute("SELECT 1 FROM cuentas WHERE numero_cuenta = %s", (numero,))
        if cur.fetchone() is None:
            return numero
def buscar_clientes(termino, limit=20):
    conn = db.conn()
    try:
        sql = """
        SELECT id_cliente,
               dni_ce,
               nombres || ' ' || apellidos AS nombre
        FROM clientes
        WHERE nombres ILIKE %s
           OR apellidos ILIKE %s
           OR (nombres || ' ' || apellidos) ILIKE %s
        ORDER BY nombres, apellidos
        LIMIT %s;
        """

        patron = f"%{termino}%"

        with conn.cursor(cursor_factory=psycopg2.extras.DictCursor) as cur:
            cur.execute(sql, (patron, patron, patron, limit))
            return [dict(r) for r in cur.fetchall()]
    finally:
        db.release(conn)
