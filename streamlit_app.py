import streamlit as st
import requests
import pandas as pd
from requests.auth import HTTPBasicAuth
from datetime import datetime, timedelta

# ------------------------------------------------
# CONFIG PRESTASHOP
# ------------------------------------------------
PS_API_URL = "https://villabebegiokids.it/api"
PS_API_KEY = "CXPZQDZXPYZHHI38UZJ4NV4YV91Q7R1G"

# ------------------------------------------------
# API BASE
# ------------------------------------------------
def ps_get(endpoint, params=None):
    r = requests.get(
        f"{PS_API_URL}/{endpoint}",
        auth=HTTPBasicAuth(PS_API_KEY,""),
        params=params
    )
    r.raise_for_status()
    return r.json()

# --- Stato Ordini ---
def get_state_map():
    data = ps_get("order_states",{"display":"full","output_format":"JSON"})
    mapping={}
    for s in data["order_states"]:
        name = s["name"][0]["value"] if isinstance(s["name"],list) else s["name"]
        mapping[int(s["id"])]=name
    return mapping

# --- Clienti ---
def get_customer_map():
    data=ps_get("customers",{"display":"full","output_format":"JSON"})
    mapping={}
    for c in data["customers"]:
        fullname = f"{c.get('firstname','')} {c.get('lastname','')}".strip()
        mapping[int(c["id"])]= c.get("company") or fullname
    return mapping

def get_orders(limit=200):
    data=ps_get("orders",{
        "display":"full",
        "sort":"[id_DESC]",
        "limit":f"0,{limit}",
        "output_format":"JSON"
    })
    return data.get("orders",[])

# COSTRUZIONE DATAFRAME
def build_dataframe(orders,state_map,cust_map):
    rows=[]
    for o in orders:
        rows.append({
            "ID": int(o["id"]),
            "Data": pd.to_datetime(o["date_add"]),
            "Prezzo": float(o["total_paid_tax_incl"]),
            "Stato": state_map.get(int(o["current_state"]),"Sconosciuto"),
            "Cliente": cust_map.get(int(o["id_customer"]),"Cliente")
        })
    return pd.DataFrame(rows).sort_values("Data")

# ------------------------------------------------
# UI DASHBOARD
# ------------------------------------------------
st.title("📦 Prestashop Dashboard — Analytics Pulita")


# === CARICO DATI UNA VOLTA SOLA ===
state_map = get_state_map()
cust_map  = get_customer_map()
orders    = get_orders()
df        = build_dataframe(orders,state_map,cust_map)


# ===== RANGE DATE DEFAULT = ULTIMO MESE =====
oggi = datetime.today().date()
primo_giorno = oggi - timedelta(days=30)

st.subheader("📅 Intervallo ordini (DEFAULT: ultimo mese)")
data_i, data_f = st.date_input(
    "Filtra periodo vendite",
    value=(primo_giorno, oggi),  # << DEFAULT 30 GIORNI
)

df=df[(df["Data"].dt.date>=data_i)&(df["Data"].dt.date<=data_f)]


# ===== STATO ORDINE NOMINATIVO =====
st.subheader("🔍 Filtra per stato")
stati=st.multiselect("Seleziona stati ordine", sorted(df["Stato"].unique()))
if stati:
    df=df[df["Stato"].isin(stati)]


# ===== KPI =====
st.subheader("📊 KPI Vendite")
c1,c2,c3=st.columns(3)
c1.metric("Totale",f"{df['Prezzo'].sum():.2f} €")
c2.metric("Ordini",len(df))
c3.metric("AOV Medio",f"{df['Prezzo'].mean():.2f} €")


# ===== CHART VENDITE =====
st.subheader("📈 Vendite Giorno per Giorno")
chart=df.groupby(df["Data"].dt.date)["Prezzo"].sum()
st.line_chart(chart)


# ===== CUSTOMER VIEW (con nome) =====
st.subheader("🧑‍🤝‍🧑 Customer Performance")
cust=df.groupby("Cliente")["Prezzo"].agg(["count","sum","mean"]).sort_values("sum",ascending=False)
st.write(cust)


# ===== PRODUCT ANALYTICS =====
st.subheader("📦 Product Analytics")

def get_order_details(order_id):
    try:
        data=ps_get("order_details",{
            "display":"full",
            "filter[id_order]":order_id,
            "output_format":"JSON"})
        return data.get("order_details",[])
    except: return []

prod=[]

for oid in df["ID"]:
    for p in get_order_details(oid):
        prod.append({
            "Prodotto":p["product_name"],
            "Qta":float(p["product_quantity"]),
            "Totale":float(p["total_price_tax_incl"])
        })

if prod:
    PDF=pd.DataFrame(prod)
    products=PDF.groupby("Prodotto")[["Qta","Totale"]].sum().sort_values("Totale",ascending=False)
    st.bar_chart(products["Totale"])
    st.write(products)
