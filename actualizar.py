"""Altoids AI: genera data.json con mercados y noticias."""
import json
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

import pandas as pd
import requests
import yfinance as yf

ACTIVOS = {
    "SPY": "EE.UU. S&P 500", "QQQ": "EE.UU. Nasdaq 100", "IWM": "EE.UU. pequeñas",
    "VGK": "Europa", "EWJ": "Japón", "MCHI": "China", "INDA": "India",
    "EEM": "Emergentes", "ILF": "Latinoamérica", "EPU": "Perú",
    "TLT": "Bonos EE.UU. largos", "SHY": "Bonos EE.UU. cortos",
    "GLD": "Oro", "USO": "Petróleo", "CPER": "Cobre", "VNQ": "Inmobiliario",
    "UUP": "Dólar", "BTC-USD": "Bitcoin", "ETH-USD": "Ethereum",
}

# (seccion, busqueda, idioma, pais, edicion)
BUSQUEDAS = [
    ("Mundo", "(site:reuters.com OR site:apnews.com OR site:cnbc.com) markets", "en-US", "US", "US:en"),
    ("Economía", "(site:reuters.com OR site:apnews.com OR site:ft.com) economy central bank", "en-US", "US", "US:en"),
    ("Perú", "(site:gestion.pe OR site:andina.pe) economía", "es-419", "PE", "PE:es-419"),
]

def cambio(p, dias):
    antes = p[p.index <= p.index[-1] - pd.Timedelta(days=dias)]
    return None if antes.empty else round(float(p.iloc[-1] / antes.iloc[-1] - 1) * 100, 2)

def mercados():
    salida = []
    for ticker, nombre in ACTIVOS.items():
        try:
            p = yf.Ticker(ticker).history(period="6y", auto_adjust=True)["Close"].dropna()
            if len(p) < 200:
                print("Pocos datos:", ticker)
                continue
            c5 = cambio(p, 1826)
            salida.append({
                "ticker": ticker, "nombre": nombre,
                "fecha": str(p.index[-1].date()),
                "d1": round(float(p.iloc[-1] / p.iloc[-2] - 1) * 100, 2),
                "m1": cambio(p, 30), "a1": cambio(p, 365),
                "a5": None if c5 is None else round(((1 + c5 / 100) ** 0.2 - 1) * 100, 2),
                "sobre50": bool(p.iloc[-1] > p.tail(50).mean()),
                "sobre200": bool(p.iloc[-1] > p.tail(200).mean()),
            })
        except Exception as e:
            print("Error:", ticker, e)
    return salida

def noticias():
    limite = datetime.now(timezone.utc) - timedelta(days=2)
    salida, vistos = [], set()
    for seccion, consulta, hl, gl, ceid in BUSQUEDAS:
        try:
            r = requests.get(
                "https://news.google.com/rss/search",
                params={"q": consulta + " when:1d", "hl": hl, "gl": gl, "ceid": ceid},
                timeout=30,
            )
            r.raise_for_status()
            items = []
            for i in ET.fromstring(r.content).findall(".//item"):
                titulo, enlace = i.findtext("title", ""), i.findtext("link", "")
                fecha = parsedate_to_datetime(i.findtext("pubDate"))
                if titulo and titulo not in vistos and fecha >= limite:
                    vistos.add(titulo)
                    items.append({"seccion": seccion, "titulo": titulo,
                                  "enlace": enlace, "fecha": fecha.isoformat()})
            salida += sorted(items, key=lambda x: x["fecha"], reverse=True)[:8]
        except Exception as e:
            print("Error de noticias:", seccion, e)
    return salida

if __name__ == "__main__":
    activos, titulares = mercados(), noticias()
    # Si casi todo falla, se detiene y queda publicada la version anterior
    if len(activos) < 10:
        raise SystemExit("Muy pocos datos de mercado; no se publica.")
    lima = timezone(timedelta(hours=-5))
    with open("data.json", "w", encoding="utf-8") as f:
        json.dump({"generado": datetime.now(lima).strftime("%d/%m/%Y %H:%M (Lima)"),
                   "activos": activos, "noticias": titulares},
                  f, ensure_ascii=False, allow_nan=False)
    print("Activos:", len(activos), "| Noticias:", len(titulares))
