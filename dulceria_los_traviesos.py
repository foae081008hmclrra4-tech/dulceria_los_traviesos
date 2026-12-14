# dulceria_los_traviesos.py
# Sistema de punto de venta - LOS TRAVIESOS (XAMPP + MySQL)
# Ejecutar con: streamlit run dulceria_los_traviesos.py

import os
import io
import math
import uuid
import base64
import logging
from contextlib import contextmanager
from datetime import datetime, timedelta
from typing import Optional

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
import mysql.connector
from mysql.connector import Error, pooling

# ============================================================
# CONFIGURACIÓN MYSQL / XAMPP
# ============================================================
DB_CONFIG = {
    "host": os.getenv("DB_HOST", "127.0.0.1"),
    "port": int(os.getenv("DB_PORT", 3306)),
    "user": os.getenv("DB_USER", "root"),
    "password": os.getenv("DB_PASSWORD", ""),
    "database": os.getenv("DB_NAME", "dulceria_traviesos"),
    "auth_plugin": "mysql_native_password",
    "charset": "utf8mb4",
    "use_pure": True,
}
DB_POOL_SIZE = 5
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

NEGOCIO = "LOS TRAVIESOS"
UBICACION = "San Mateo Tequixquiac"
LEMA = "¡La diversión más dulce para todos!"

# ============================================================
# CAPA DE BASE DE DATOS
# ============================================================
class DB:
    _pool: Optional[pooling.MySQLConnectionPool] = None

    @classmethod
    def inicializar(cls):
        if cls._pool is not None:
            return
        try:
            cls._pool = pooling.MySQLConnectionPool(
                pool_name="traviesos_pool",
                pool_size=DB_POOL_SIZE,
                pool_reset_session=True,
                **DB_CONFIG,
            )
            logger.info("Pool MySQL inicializado.")
        except Error as e:
            st.error(f"❌ No se pudo conectar a MySQL: {e}")
            raise

    @classmethod
    @contextmanager
    def cursor(cls, dictionary=True, commit=True):
        if cls._pool is None:
            cls.inicializar()
        conn = None
        cur = None
        try:
            conn = cls._pool.get_connection()
            if not conn.is_connected():
                conn.reconnect(attempts=2, delay=1)
            cur = conn.cursor(dictionary=dictionary)
            yield cur
            if commit:
                conn.commit()
        except Error as e:
            if conn:
                conn.rollback()
            raise
        finally:
            if cur:
                cur.close()
            if conn and conn.is_connected():
                conn.close()


def get_df(query: str, params: tuple = ()) -> pd.DataFrame:
    try:
        with DB.cursor(dictionary=True) as cur:
            cur.execute(query, params)
            rows = cur.fetchall()
        return pd.DataFrame(rows)
    except Error as e:
        st.error(f"Error consultando BD: {e}")
        return pd.DataFrame()


def run_query(query: str, params: tuple = ()) -> int:
    with DB.cursor(dictionary=False) as cur:
        cur.execute(query, params)
        return cur.rowcount


# ============================================================
# INICIALIZACIÓN
# ============================================================
st.set_page_config(page_title="Los Traviesos", page_icon="🍬", layout="wide")

if "carrito" not in st.session_state:
    st.session_state.carrito = []
if "ticket_actual" not in st.session_state:
    st.session_state.ticket_actual = None

# Estilos (los mismos colores de tu página)
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Fredoka:wght@400;600;700&family=Grandstander:wght@700;800&display=swap');
.stApp { background: linear-gradient(135deg, #fef2f4 0%, #f7f0ff 100%); font-family: 'Fredoka', sans-serif; }
.top-banner { background: linear-gradient(90deg, #ff007f 0%, #8e44ad 100%); color:#fff; padding:14px 24px; border-radius:15px 15px 0 0;
    display:flex; align-items:center; justify-content:space-between; box-shadow: 0 4px 15px rgba(255, 0, 127, 0.3); }
.top-banner h2 { font-family:'Grandstander', cursive; font-size:2rem; margin:0; text-shadow: 2px 2px 0px #8e44ad; }
.top-banner .tb-right { text-align:right; font-size:.9rem; }
.hazard { height:10px; border-radius:0 0 15px 15px; margin-bottom:20px;
    background: repeating-linear-gradient(45deg, #ffeb3b 0 15px, #ff007f 15px 30px, #00d2ff 30px 45px); }
section[data-testid="stSidebar"] { background:#3a1c5d; }
section[data-testid="stSidebar"] label, section[data-testid="stSidebar"] p { color:#f3e5f5 !important; font-weight:600; }
.stButton > button { border-radius:20px; border:2px solid #ff007f; color:#ff007f; background:#fff; font-weight:700; }
.stButton > button:hover { background:#ffe6f2; border-color:#8e44ad; color:#8e44ad; }
button[kind="primary"] { background: linear-gradient(90deg, #ff007f, #ff4081) !important; color:#fff !important; border:2px solid #8e44ad !important; }
div[data-testid="stMetric"] { background:#fff; border-radius:15px; padding:16px 20px; border-left:8px solid #ff007f; box-shadow:0 4px 10px rgba(0,0,0,.08); }
</style>
""", unsafe_allow_html=True)

st.markdown(f"""
<div class='top-banner'>
  <div><h2>🍬 DULCERÍA {NEGOCIO} 🍭</h2><div style='color:#ffe0f0'>{LEMA}</div></div>
  <div class='tb-right'><b>{UBICACION.upper()}</b><br>Punto de venta dulce</div>
</div>
<div class='hazard'></div>
""", unsafe_allow_html=True)

# ============================================================
# NAVEGACIÓN
# ============================================================
menu = ["📦 Dulce Inventario", "🛒 Punto de Venta", "🚚 Compras a Proveedor",
        "📝 Apartados de Dulces", "📊 Corte de Caja", "📉 Historial", "🛠 Admin Dulcería"]
choice = st.sidebar.radio("Menú", menu, label_visibility="collapsed")
st.sidebar.success("✅ ¡Sistema Activo!")

# ============================================================
# VISTA 1: INVENTARIO
# ============================================================
if choice == "📦 Dulce Inventario":
    st.subheader("Inventario de Golosinas y Dulces")
    df = get_df("SELECT * FROM inventario ORDER BY categoria, producto")
    if df.empty:
        st.info("No hay productos registrados. Ve a 'Admin Dulcería' para agregar.")
    else:
        df["estado"] = df["stock"].apply(lambda s: "AGOTADO" if s <= 0 else ("BAJO" if s <= 15 else "OK"))
        st.dataframe(df[["sku","producto","categoria","marca","unidad","stock","estado","p_compra","p_venta"]],
                     use_container_width=True, hide_index=True)

# ============================================================
# VISTA 2: PUNTO DE VENTA
# ============================================================
elif choice == "🛒 Punto de Venta":
    st.subheader("Nueva Venta Dulce")
    df_inv = get_df("SELECT * FROM inventario WHERE stock > 0 ORDER BY categoria, producto")
    if df_inv.empty:
        st.warning("No hay productos con existencias.")
    else:
        c1, c2 = st.columns(2)
        with c1:
            cats = sorted(df_inv["categoria"].unique().tolist())
            cat_sel = st.selectbox("Categoría", cats)
            df_f = df_inv[df_inv["categoria"] == cat_sel].copy()
            df_f["lbl"] = df_f["sku"] + " - " + df_f["producto"] + " (Stock: " + df_f["stock"].astype(str) + ")"
            sel = st.selectbox("Producto Dulce", df_f["lbl"].tolist())
            item = df_f[df_f["lbl"] == sel].iloc[0]
            cant = st.number_input("Cantidad", 1, int(item["stock"]), 1)
            if st.button("➕ Agregar al Carrito Dulce", use_container_width=True):
                existe = next((x for x in st.session_state.carrito if x["sku"] == item["sku"]), None)
                if existe:
                    existe["cantidad"] += int(cant)
                    existe["subtotal"] = existe["cantidad"] * existe["precio"]
                else:
                    st.session_state.carrito.append({
                        "sku": item["sku"], "producto": item["producto"],
                        "precio": float(item["p_venta"]), "p_compra": float(item["p_compra"]),
                        "cantidad": int(cant), "subtotal": float(item["p_venta"]) * int(cant)
                    })
                st.rerun()
        with c2:
            if st.session_state.carrito:
                df_c = pd.DataFrame(st.session_state.carrito)
                st.dataframe(df_c[["producto","cantidad","precio","subtotal"]], use_container_width=True, hide_index=True)
                total = df_c["subtotal"].sum()
                st.markdown(f"### Total: ${total:,.2f}")
                if st.button("✅ Cobrar e Imprimir", type="primary", use_container_width=True):
                    t_id = "V-" + str(uuid.uuid4())[:6].upper()
                    try:
                        with DB.cursor(dictionary=False) as cur:
                            cur.execute("SELECT sku, stock FROM inventario")
                            stock_actual = {r[0]: r[1] for r in cur.fetchall()}
                            for i in st.session_state.carrito:
                                if stock_actual.get(i["sku"], 0) < i["cantidad"]:
                                    raise ValueError(f"Stock insuficiente de {i['producto']}")
                            now = datetime.now()
                            for i in st.session_state.carrito:
                                cur.execute("""INSERT INTO ventas (transaccion_id, fecha, sku, producto, cantidad, total, p_compra)
                                               VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                                            (t_id, now, i["sku"], i["producto"], i["cantidad"], i["subtotal"], i["p_compra"]))
                                cur.execute("UPDATE inventario SET stock = stock - %s WHERE sku = %s",
                                            (i["cantidad"], i["sku"]))
                        st.success(f"¡Venta registrada! Folio {t_id}")
                        # Generar ticket simple en HTML
                        ticket_html = f"<h4>LOS TRAVIESOS</h4><p>Folio: {t_id}<br>Fecha: {datetime.now()}</p><hr>"
                        for i in st.session_state.carrito:
                            ticket_html += f"<p>{i['cantidad']} x {i['producto']} = ${i['subtotal']:,.2f}</p>"
                        ticket_html += f"<h3>Total: ${total:,.2f}</h3>"
                        st.session_state.ticket_actual = ticket_html
                        st.session_state.carrito = []
                        st.rerun()
                    except Exception as e:
                        st.error(f"Error al vender: {e}")
                if st.button("🗑️ Vaciar Carrito", use_container_width=True):
                    st.session_state.carrito = []
                    st.rerun()
            else:
                st.info("El carrito está vacío.")

        if st.session_state.ticket_actual:
            with st.expander("🧾 Ticket generado", expanded=True):
                components.html(st.session_state.ticket_actual, height=300, scrolling=True)
                if st.button("Cerrar ticket"):
                    st.session_state.ticket_actual = None
                    st.rerun()

# ============================================================
# VISTA 3: COMPRAS A PROVEEDOR
# ============================================================
elif choice == "🚚 Compras a Proveedor":
    st.subheader("Surtido y Compras a Proveedores")
    df_inv = get_df("SELECT * FROM inventario ORDER BY producto")
    if df_inv.empty:
        st.info("No hay productos.")
    else:
        c1, c2 = st.columns(2)
        with c1:
            proveedor = st.text_input("Proveedor", placeholder="Ej. Sabritas")
            df_inv["lbl"] = df_inv["sku"] + " - " + df_inv["producto"] + " (Stock: " + df_inv["stock"].astype(str) + ")"
            sel = st.selectbox("Producto a Surtir", df_inv["lbl"].tolist())
            item = df_inv[df_inv["lbl"] == sel].iloc[0]
            cant = st.number_input("Cantidad que llegó", 1, step=1, value=10)
            costo = st.number_input("Costo Unitario de Compra ($)", min_value=0.0, value=float(item["p_compra"]), step=0.5)
            if st.button("📦 Registrar Entrada", use_container_width=True):
                folio = "C-" + str(uuid.uuid4())[:6].upper()
                run_query("UPDATE inventario SET stock = stock + %s, p_compra = %s WHERE sku = %s",
                          (cant, costo, item["sku"]))
                run_query("""INSERT INTO compras (folio, proveedor, sku, producto, cantidad, costo)
                             VALUES (%s,%s,%s,%s,%s,%s)""",
                          (folio, proveedor or "General", item["sku"], item["producto"], cant, costo))
                st.success(f"¡Stock actualizado y compra registrada! Folio {folio}")
                st.rerun()

# ============================================================
# VISTA 4: APARTADOS
# ============================================================
elif choice == "📝 Apartados de Dulces":
    st.subheader("Apartados de Dulces")
    df_inv = get_df("SELECT * FROM inventario WHERE stock > 0 ORDER BY producto")
    if df_inv.empty:
        st.warning("No hay productos con existencias.")
    else:
        with st.expander("➕ Nuevo apartado", expanded=True):
            c1, c2 = st.columns(2)
            cliente = c1.text_input("Cliente", placeholder="Nombre completo")
            telefono = c2.text_input("Teléfono", placeholder="Teléfono")
            df_inv["lbl"] = df_inv["sku"] + " - " + df_inv["producto"] + " (Stock: " + df_inv["stock"].astype(str) + ")"
            sel = st.selectbox("Producto a Apartar", df_inv["lbl"].tolist())
            item = df_inv[df_inv["lbl"] == sel].iloc[0]
            c3, c4, c5, c6 = st.columns(4)
            cant = c3.number_input("Cantidad", 1, int(item["stock"]), 1)
            anticipo = c4.number_input("Anticipo ($)", 0.0, step=10.0)
            fecha_rec = c5.date_input("Fecha de recogida")
            hora_rec = c6.time_input("Hora de recogida")
            if st.button("💾 Guardar Apartado", type="primary", use_container_width=True):
                if not cliente.strip():
                    st.error("Ingresa el nombre del cliente.")
                else:
                    folio = "AP-" + str(uuid.uuid4())[:4].upper()
                    total = float(item["p_venta"]) * int(cant)
                    run_query("""INSERT INTO apartados (folio, cliente, telefono, sku, producto, cantidad, anticipo, total, fecha_rec, hora_rec, estado)
                                 VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'ACTIVO')""",
                              (folio, cliente.strip(), telefono, item["sku"], item["producto"], int(cant), anticipo, total,
                               fecha_rec, hora_rec))
                    run_query("UPDATE inventario SET stock = stock - %s WHERE sku = %s", (int(cant), item["sku"]))
                    st.success(f"¡Apartado guardado! Folio {folio}")
                    st.rerun()

    st.markdown("### 📋 Apartados Activos")
    df_ap = get_df("SELECT * FROM apartados WHERE estado = 'ACTIVO' ORDER BY fecha_rec, hora_rec")
    if df_ap.empty:
        st.info("No hay apartados activos.")
    else:
        st.dataframe(df_ap[["folio","cliente","producto","cantidad","anticipo","total","fecha_rec","hora_rec"]],
                     use_container_width=True, hide_index=True)

# ============================================================
# VISTA 5: CORTE DE CAJA
# ============================================================
elif choice == "📊 Corte de Caja":
    st.subheader("Corte de Caja (Hoy)")
    hoy = datetime.now().strftime("%Y-%m-%d")
    df_corte = get_df("SELECT * FROM ventas WHERE DATE(fecha) = %s", (hoy,))
    if df_corte.empty:
        st.info("No hay ventas registradas hoy.")
    else:
        ventas = df_corte["total"].sum()
        costos = (df_corte["cantidad"] * df_corte["p_compra"]).sum()
        ganancia = ventas - costos
        c1, c2, c3 = st.columns(3)
        c1.metric("Ventas Totales", f"${ventas:,.2f}")
        c2.metric("Costo de Dulces", f"${costos:,.2f}")
        c3.metric("Ganancia Neta", f"${ganancia:,.2f}")

# ============================================================
# VISTA 6: HISTORIAL
# ============================================================
elif choice == "📉 Historial":
    st.subheader("Historial de Ventas")
    df_h = get_df("SELECT transaccion_id, fecha, producto, cantidad, total FROM ventas ORDER BY fecha DESC LIMIT 50")
    if df_h.empty:
        st.info("No hay ventas registradas.")
    else:
        st.dataframe(df_h, use_container_width=True, hide_index=True)

# ============================================================
# VISTA 7: ADMIN DULCERÍA
# ============================================================
elif choice == "🛠 Admin Dulcería":
    st.subheader("🛠 Registrar Nuevo Dulce")
    st.caption("El SKU y el precio de venta se calculan automáticamente al seleccionar la categoría y escribir el costo.")
    df_inv = get_df("SELECT * FROM inventario")

    c1, c2 = st.columns(2)
    with c1:
        producto = st.text_input("Nombre del Producto", placeholder="Ej. Paleta de Caramelo")
        categoria = st.selectbox("Categoría", ["Chocolates","Paletas","Gomitas y Caramelos","Botanas y Frituras",
                                                "Mazapanes y Tradicionales","Bebidas y Refrescos","Piñatas y Fiestas"])
        marca = st.text_input("Marca", placeholder="Ej. Ricolino")
        unidad = st.selectbox("Unidad", ["Pieza","Caja","Bolsa","Paquete"])
    with c2:
        # Generar SKU automático
        prefijos = {"Chocolates":"CHO","Paletas":"PAL","Gomitas y Caramelos":"GOM","Botanas y Frituras":"BOT",
                    "Mazapanes y Tradicionales":"MAZ","Bebidas y Refrescos":"BEB","Piñatas y Fiestas":"PIÑ"}
        pref = prefijos.get(categoria, "GEN")
        count = len(df_inv[df_inv["categoria"] == categoria]) + 1
        sku_sugerido = f"{pref}-{count:03d}"
        sku = st.text_input("SKU (Sugerido)", value=sku_sugerido)
        stock = st.number_input("Stock Inicial", min_value=0, value=10, step=1)
        p_compra = st.number_input("Costo de Compra ($)", min_value=0.0, value=5.0, step=0.5)
        p_venta = st.number_input("Precio de Venta ($) (40% margen)", min_value=0.0, value=round(p_compra*1.4, 2), step=0.5)

    if st.button("💾 Guardar Producto", type="primary", use_container_width=True):
        if not producto.strip() or not sku.strip():
            st.error("El SKU y el Nombre son obligatorios.")
        else:
            run_query("""INSERT INTO inventario (sku, producto, categoria, marca, unidad, stock, stock_min, p_compra, p_venta)
                         VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
                         ON DUPLICATE KEY UPDATE producto=%s, stock=stock+%s, p_compra=%s, p_venta=%s""",
                      (sku.strip().upper(), producto.strip(), categoria, marca.strip(), unidad, stock, 5, p_compra, p_venta,
                       producto.strip(), stock, p_compra, p_venta))
            st.success("¡Producto guardado en MySQL!")
            st.rerun()
