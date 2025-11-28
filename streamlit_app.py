import streamlit as st
import requests
import pandas as pd
from requests.auth import HTTPBasicAuth

# ------------------------------------
# CONFIGURAZIONE PRESTASHOP
# ------------------------------------
PS_API_URL = "https://shop.maggio3.it/api"   # <<--- sostituisci con tuo shop
PS_API_KEY = "N5QYXQ726LHD838W1V1GF7HU81JDTWWB"             # <<--- metti qui la tua key

# ------------------------------------
# FUNZIONI API PRESTASHOP
# ------------------------------------
def get_orders(limit=100):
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


def to_dataframe(orders):
    rows = []
    for o in orders:
        rows.append({
            "ID": int(o["id"]),
            "Data": o.get("date_add",""),
            "Prezzo": float(o.get("total_paid_tax_incl",0)),
            "Stato": o.get("current_state"),
            "Cliente": o.get("id_customer")
        })
    df = pd.DataFrame(rows)
    df["Data"] = pd.to_datetime(df["Data"])
    return df.sort_values("Data")


# ------------------------------------
# UI STREAMLIT STYLE TIPO TEMPLATE GDP
# ------------------------------------
st.title("📦 Prestashop Order Dashboard")
st.write("Dashboard basata su template GDP Streamlit")

orders = get_orders(100)
df = to_dataframe(orders)

# 💥 SLIDER RANGE DATE (come GDP YEARS)
date_min, date_max = st.slider(
    "Intervallo date",
    min_value=df["Data"].min().date(),
    max_value=df["Data"].max().date(),
    value=(df["Data"].min().date(), df["Data"].max().date())
)

# filtra dataset
filtro = df[(df["Data"].dt.date >= date_min) & (df["Data"].dt.date <= date_max)]

# 👁️ tabella ordini
st.subheader("📋 Ordini filtrati")
st.dataframe(filtro, width="stretch")

# 📈 GRAFICO ORDINI (→ rimpiazza GDP chart)
st.subheader("📊 Valore ordini nel tempo")
grafico = filtro.groupby("Data")["Prezzo"].sum()
st.line_chart(grafico)

# CARDS KPI tipo dashboard
st.subheader("📌 KPI sintetici")
col1, col2, col3 = st.columns(3)
col1.metric("Totale vendite", f"{grafico.sum():.2f} €")
col2.metric("N° ordini", len(filtro))
col3.metric("Media scontrino", f"{grafico.mean():.2f} €")
