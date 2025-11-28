import streamlit as st
import requests
import pandas as pd
from requests.auth import HTTPBasicAuth
import time

# ------------------------------------------------
# CONFIGURAZIONE PRESTASHOP
# ------------------------------------------------
PS_API_URL = "https://shop.maggio3.it/api"
PS_API_KEY = "N5QYXQ726LHD838W1V1GF7HU81JDTWWB"

# ------------------------------------------------
# API CALL
# ------------------------------------------------
def get_orders(limit=200):
    params = {
        "display": "full",
        "sort": "[id_DESC]",
        "limit": f"0,{limit}",
        "output_format": "JSON"
    }
    r = requests.get(f"{PS_API_URL}/orders",
        auth=HTTPBasicAuth(PS_API_KEY, ""), params=params)
    r.raise_for_status()
    return r.json().get("orders", [])


# -------- Convertiamo dati in DataFrame utilizzabile
def to_dataframe(orders):
    rows = []
    for o in orders:
        rows.append({
            "ID": int(o["id"]),
            "Data": pd.to_datetime(o.get("date_add", "")),
            "Prezzo": float(o.get("total_paid_tax_incl", 0)),
            "Stato": o.get("current_state"),
            "Cliente": o.get("id_customer"),
        })
    return pd.DataFrame(rows).sort_values("Data")


# ------------------------------------------------
# UI DASHBOARD
# ------------------------------------------------
st.title("📦 Prestashop Dashboard — Analytics PRO")
refresh = st.slider("⏳ Aggiorna automaticamente ogni (secondi)", 0, 60, 10)
orders = get_orders()
df = to_dataframe(orders)


# FILTRO PER STATO ORDINE
st.subheader("🔍 Filtra per stato ordine")
stati = ["Tutti"] + sorted(df["Stato"].unique())
stato_selezionato = st.selectbox("Seleziona stato", stati)

if stato_selezionato != "Tutti":
    df = df[df["Stato"] == stato_selezionato]


# FILTRO PER RANGE DATE
data_i, data_f = st.date_input(
    "Intervallo date",
    [df["Data"].min().date(), df["Data"].max().date()]
)
df = df[(df["Data"].dt.date >= data_i) & (df["Data"].dt.date <= data_f)]

# ------------------------------
# KPI principali
# ------------------------------
st.subheader("📊 KPI Vendite")
col1, col2, col3 = st.columns(3)
col1.metric("Totale vendite", f"{df['Prezzo'].sum():.2f} €")
col2.metric("Ordini totali", len(df))
col3.metric("AOV medio", f"{df['Prezzo'].mean():.2f} €")


# ------------------------------
# Grafico vendite nel tempo
# ------------------------------
st.subheader("📈 Vendite giornaliere")
grafico = df.groupby(df["Data"].dt.date)["Prezzo"].sum()
st.line_chart(grafico)


# ------------------------------
# CUSTOMER VIEW
# ------------------------------
st.subheader("🧑‍🤝‍🧑 Customer Analytics")
customer_stats = df.groupby("Cliente")["Prezzo"].agg(["count","sum","mean"]).sort_values("sum", ascending=False)
st.dataframe(customer_stats, width="stretch")


# ------------------------------
# PRODUCT ANALYTICS
# ------------------------------
st.subheader("📦 Product Performance")

def get_order_details(order_id):
    r = requests.get(f"{PS_API_URL}/order_details",
        auth=HTTPBasicAuth(PS_API_KEY, ""),
        params={"filter[id_order]": order_id, "display":"full","output_format":"JSON"})
    try:
        return r.json().get("order_details",[])
    except:
        return []

# Estrazione prodotti aggregata
product_rows=[]
for oid in df["ID"]:
    for p in get_order_details(oid):
        product_rows.append({
            "id_product": p["product_id"],
            "name": p["product_name"],
            "qty": float(p["product_quantity"]),
            "total": float(p["total_price_tax_incl"])
        })

if product_rows:
    prod_df = pd.DataFrame(product_rows)
    products = prod_df.groupby("name")[["qty","total"]].sum().sort_values("total", ascending=False)
    st.bar_chart(products["total"])
    st.write(products)


# ------------------------------
# AUTO REFRESH realtime
# ------------------------------
if refresh > 0:
    time.sleep(refresh)
    st.rerun()
