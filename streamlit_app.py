import streamlit as st
import requests
import pandas as pd
from requests.auth import HTTPBasicAuth
from datetime import datetime, timedelta
from io import StringIO

# ======================================================
# 🔧 CONFIG PRESTASHOP (MODIFICA QUI)
# ======================================================
PS_API_URL = "https://shop.maggio3.it/api"   # URL API del tuo shop
PS_API_KEY = "N5QYXQ726LHD838W1V1GF7HU81JDTWWB"             # API KEY con permessi lettura


# ======================================================
# 🔌 FUNZIONI API BASE
# ======================================================
def ps_get(endpoint, params=None):
    """Chiamata generica al WebService Prestashop."""
    r = requests.get(
        f"{PS_API_URL}/{endpoint}",
        auth=HTTPBasicAuth(PS_API_KEY, ""),
        params=params
    )
    r.raise_for_status()
    return r.json()


def get_state_map():
    """Mappa id_state -> nome stato (stringa)."""
    data = ps_get("order_states", {"display": "full", "output_format": "JSON"})
    mapping = {}
    for s in data["order_states"]:
        name = s["name"][0]["value"] if isinstance(s["name"], list) else s["name"]
        mapping[int(s["id"])] = name
    return mapping


def get_customer_map():
    """Mappa id_customer -> ragione sociale / nome cognome."""
    data = ps_get("customers", {"display": "full", "output_format": "JSON"})
    mapping = {}
    for c in data["customers"]:
        fullname = f"{c.get('firstname','')} {c.get('lastname','')}".strip()
        mapping[int(c["id"])] = c.get("company") or fullname or "Senza nome"
    return mapping


def get_orders(limit=200):
    """Recupera ultimi N ordini (full)."""
    data = ps_get("orders", {
        "display": "full",
        "sort": "[id_DESC]",
        "limit": f"0,{limit}",
        "output_format": "JSON"
    })
    return data.get("orders", [])


def get_order_details(order_id):
    """Dettagli di riga per un ordine (prodotti)."""
    try:
        data = ps_get("order_details", {
            "display": "full",
            "filter[id_order]": order_id,
            "output_format": "JSON"
        })
        return data.get("order_details", [])
    except Exception:
        return []


# ======================================================
# 📊 COSTRUZIONE DATAFRAME BASE
# ======================================================
def build_dataframe(orders, state_map, cust_map):
    rows = []
    for o in orders:
        try:
            prezzo = float(o.get("total_paid_tax_incl", 0))
        except Exception:
            prezzo = 0.0

        rows.append({
            "ID": int(o["id"]),
            "Data": pd.to_datetime(o["date_add"]),
            "Prezzo": prezzo,
            "Stato": state_map.get(int(o["current_state"]), "Sconosciuto"),
            "Cliente": cust_map.get(int(o["id_customer"]), "Cliente"),
        })

    if not rows:
        return pd.DataFrame(columns=["ID", "Data", "Prezzo", "Stato", "Cliente"])

    return pd.DataFrame(rows).sort_values("Data")


# ======================================================
# 🚀 UI STREAMLIT
# ======================================================
st.set_page_config(page_title="Prestashop Dashboard", layout="wide")
st.title("📦 Prestashop Dashboard — Analytics Completa")

# 1) Carico dati API
with st.spinner("Caricamento dati da Prestashop..."):
    state_map = get_state_map()
    cust_map = get_customer_map()
    orders = get_orders()
    df_base = build_dataframe(orders, state_map, cust_map)

if df_base.empty:
    st.error("Nessun ordine trovato. Controlla API URL, API KEY e permessi WebService.")
    st.stop()

# 2) Filtri globali
oggi = datetime.today().date()
default_start = oggi - timedelta(days=30)

st.subheader("📅 Intervallo temporale")
date_i, date_f = st.date_input(
    "Seleziona range date",
    value=(default_start, oggi),
)

df = df_base[(df_base["Data"].dt.date >= date_i) & (df_base["Data"].dt.date <= date_f)]

st.subheader("🔍 Filtri aggiuntivi")
col_f1, col_f2 = st.columns(2)

with col_f1:
    stati = st.multiselect("Filtra per stato ordine", sorted(df_base["Stato"].unique()))
with col_f2:
    clienti = st.multiselect("Filtra per cliente", sorted(df_base["Cliente"].unique()))

if stati:
    df = df[df["Stato"].isin(stati)]
if clienti:
    df = df[df["Cliente"].isin(clienti)]

if df.empty:
    st.warning("Nessun ordine corrisponde ai filtri selezionati.")
    st.stop()

# ======================================================
# 📊 KPI
# ======================================================
st.subheader("📊 KPI sul periodo filtrato")
k1, k2, k3, k4 = st.columns(4)

totale = df["Prezzo"].sum()
num_ordini = len(df)
avg_order = df["Prezzo"].mean()
giorni = max((date_f - date_i).days, 1)
media_giornaliera = totale / giorni

k1.metric("Totale Vendite", f"{totale:.2f} €")
k2.metric("Ordini Totali", num_ordini)
k3.metric("AOV Medio", f"{avg_order:.2f} €")
k4.metric("Media giornaliera", f"{media_giornaliera:.2f} €/giorno")

# ======================================================
# 📈 Grafici vendite e stati
# ======================================================
col_g1, col_g2 = st.columns(2)

with col_g1:
    st.subheader("📈 Vendite giornaliere")
    chart = df.groupby(df["Data"].dt.date)["Prezzo"].sum()
    st.line_chart(chart)

with col_g2:
    st.subheader("📊 Distribuzione per stato ordine")
    status_count = df.groupby("Stato")["ID"].count().sort_values(ascending=False)
    st.bar_chart(status_count)

# ======================================================
# 📋 Tabella ordini + export
# ======================================================
st.subheader("📋 Ordini (dettaglio)")

st.dataframe(
    df[["ID", "Data", "Cliente", "Stato", "Prezzo"]].sort_values("Data", ascending=False),
    width="stretch"
)

csv_buffer = StringIO()
df.to_csv(csv_buffer, index=False)
st.download_button(
    label="⬇️ Scarica ordini filtrati in CSV",
    data=csv_buffer.getvalue(),
    file_name=f"ordini_{date_i}_{date_f}.csv",
    mime="text/csv"
)

# ======================================================
# 🧑‍🤝‍🧑 Customer Performance (ordinata per totale speso)
# ======================================================
st.subheader("🧑‍🤝‍🧑 Customer Performance (Top Spender)")

customer_stats = (
    df.groupby("Cliente")["Prezzo"]
    .agg(["count", "sum", "mean"])
    .sort_values("sum", ascending=False)
    .rename(columns={
        "count": "N° Ordini",
        "sum":   "Totale Speso (€)",
        "mean":  "AOV (€)"
    })
)

st.dataframe(customer_stats, width="stretch")

csv_cust = StringIO()
customer_stats.to_csv(csv_cust)
st.download_button(
    label="⬇️ Scarica customer performance (CSV)",
    data=csv_cust.getvalue(),
    file_name=f"customer_performance_{date_i}_{date_f}.csv",
    mime="text/csv"
)

# ======================================================
# 📦 Product Analytics (totale e qty, ordine DESC)
# ======================================================
st.subheader("📦 Product Analytics (Top Selling)")

prod_rows = []
for oid in df["ID"]:
    details = get_order_details(oid)
    for p in details:
        try:
            qty = float(p.get("product_quantity", 0))
        except Exception:
            qty = 0.0
        try:
            tot = float(p.get("total_price_tax_incl", 0))
        except Exception:
            tot = 0.0

        prod_rows.append({
            "Prodotto": p["product_name"],
            "Qta": qty,
            "Totale (€)": tot
        })

if prod_rows:
    PDF = pd.DataFrame(prod_rows)

    products = (
        PDF.groupby("Prodotto")[["Qta", "Totale (€)"]]
        .sum()
        .sort_values("Totale (€)", ascending=False)
    )

    st.bar_chart(products["Totale (€)"])
    st.dataframe(products, width="stretch")

    csv_prod = StringIO()
    products.to_csv(csv_prod)
    st.download_button(
        label="⬇️ Scarica product analytics (CSV)",
        data=csv_prod.getvalue(),
        file_name=f"product_analytics_{date_i}_{date_f}.csv",
        mime="text/csv"
    )
else:
    st.info("Nessun prodotto nel periodo selezionato.")


# ======================================================
# 💡 INSIGHT RAPIDI
# ======================================================
st.subheader("💡 Insight automatici")

insights = []

# top cliente
top_client_row = customer_stats.head(1)
if not top_client_row.empty:
    top_client = top_client_row.index[0]
    top_client_spent = top_client_row["Totale Speso (€)"].iloc[0]
    insights.append(f"• Il cliente 🔝 è **{top_client}** con un totale di **{top_client_spent:.2f} €** nel periodo selezionato.")

# top prodotto
if prod_rows:
    top_product_row = products.head(1)
    if not top_product_row.empty:
        top_prod = top_product_row.index[0]
        top_prod_val = top_product_row["Totale (€)"].iloc[0]
        top_prod_qty = top_product_row["Qta"].iloc[0]
        insights.append(
            f"• Il prodotto più venduto è **{top_prod}** con **{top_prod_qty:.0f} pezzi** e **{top_prod_val:.2f} €** di fatturato."
        )

# media giornaliera
insights.append(
    f"• Nel periodo selezionato stai fatturando in media **{media_giornaliera:.2f} €/giorno**."
)

for line in insights:
    st.write(line)
