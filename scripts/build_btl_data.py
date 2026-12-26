"""Build interno/datos/btl-metricas.js for the BTL strategy dashboard (index.html).

Inputs (never modified):
  BTL Medical/metricas/{facebook,instagram}/*.csv   Meta Business Suite exports (daily)
  BTL Estetica/metricas/{facebook,instagram}/*.csv
  interno/fuentes/metricool/*.json                  Metricool MCP extractions (verbatim)

Output:
  interno/datos/btl-metricas.js   window.BTL_METRICS = {...}

Rules: no estimates, no gap filling. A month is "complete" only if every calendar
day is present in the source. Unique-person metrics (reach, viewers) are never
summed across days; they are reported as a daily average. Facebook and Instagram
values are never added together.

Run:  python -I scripts/build_btl_data.py   (from the repository root)
"""
import calendar
import re
import csv
import io
import json
import os
import sys
from collections import defaultdict
from datetime import date, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MC = os.path.join(ROOT, "interno", "fuentes", "metricool")
OUT = os.path.join(ROOT, "interno", "datos", "btl-metricas.js")

YEAR = 2026
TODAY = date(2026, 11, 6)  # date of extraction; update when refreshing data
# Last day complete in EVERY source. Estética CSVs were exported during 5 Nov and
# Metricool leaves followersGained empty on 5 Nov, so 5 Nov is excluded.
DATA_END = date(2026, 11, 4)

BRANDS = {
    "medical": {"label": "BTL Medical El Salvador", "folder": "BTL Medical", "metricool": "7335670",
                 "ig": "btlmedicalelsalvador", "fbPageId": "391124301041783"},
    "estetica": {"label": "BTL Estética El Salvador", "folder": "BTL Estetica", "metricool": "7335674",
                  "ig": "btlestetica_elsalvador", "fbPageId": "113169120529234"},
}

# CSV file -> (metric key, aggregation, label, definition)
CSV_METRICS = {
    "facebook": {
        "Visualizaciones.csv": ("views", "sum", "Visualizaciones", "Veces que se mostró el contenido de la página (Meta Business Suite)."),
        "Espectadores.csv": ("viewers", "avg", "Espectadores (promedio diario)", "Personas únicas por día que vieron contenido. Es un conteo único diario: no se suma entre días."),
        "Interacciones.csv": ("interactions", "sum", "Interacciones con el contenido", "Reacciones, comentarios, compartidos y otras interacciones (Meta Business Suite)."),
        "Visitas.csv": ("visits", "sum", "Visitas a la página", "Visitas a la página de Facebook."),
        "Seguidores.csv": ("follows", "sum", "Nuevos seguidores", "Seguimientos nuevos del período (no es el total de seguidores)."),
        "Clics en el enlace.csv": ("linkClicks", "sum", "Clics en el enlace", "Clics en enlaces del contenido."),
    },
    "instagram": {
        "Visualizaciones.csv": ("views", "sum", "Visualizaciones", "Veces que se mostró el contenido (Meta Business Suite)."),
        "Alcance.csv": ("reach", "avg", "Alcance (promedio diario)", "Cuentas únicas alcanzadas por día. Conteo único diario: no se suma entre días."),
        "Interacciones.csv": ("interactions", "sum", "Interacciones con el contenido", "Me gusta, comentarios, guardados, compartidos y otras interacciones."),
        "Visitas.csv": ("visits", "sum", "Visitas al perfil", "Visitas al perfil de Instagram."),
        "Seguidores.csv": ("follows", "sum", "Nuevos seguidores", "Seguimientos nuevos. La exportación omite los días sin seguimientos nuevos (cuentan como 0)."),
        "Clics en el enlace.csv": ("linkClicks", "sum", "Clics en el enlace", "Clics en el enlace del perfil/contenido."),
    },
}
SPARSE_OK = {("instagram", "follows")}  # files that legitimately omit zero days


def read_text(path):
    raw = open(path, "rb").read()
    enc = "utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig"
    return raw.decode(enc)


def read_daily_csv(path):
    out = {}
    for row in csv.reader(io.StringIO(read_text(path))):
        if len(row) >= 2 and row[0].startswith(str(YEAR)):
            d = row[0][:10]
            if d > DATA_END.isoformat():  # incomplete days are excluded
                continue
            out[d] = float(row[1])
    return out


def read_daily_csv_all(path):
    """Dates present in a daily CSV, without the DATA_END cut (to report export coverage)."""
    return [row[0][:10] for row in csv.reader(io.StringIO(read_text(path))) if len(row) >= 2 and row[0].startswith(str(YEAR))]


def read_public_csv(path):
    """Público.csv: age/sex %, top cities %, top countries % (snapshot)."""
    lines = list(csv.reader(io.StringIO(read_text(path))))
    res = {"ageSex": [], "cities": [], "countries": []}
    i = 0
    while i < len(lines):
        row = lines[i]
        if row and row[0] == "Edad y sexo":
            i += 2
            while i < len(lines) and lines[i] and lines[i][0]:
                r = lines[i]
                res["ageSex"].append({"age": r[0], "women": float(r[1]), "men": float(r[2])})
                i += 1
        elif row and row[0] in ("Principales ciudades", "Principales países"):
            key = "cities" if row[0] == "Principales ciudades" else "countries"
            names, vals = lines[i + 1], lines[i + 2]
            res[key] = [{"name": n, "pct": float(v)} for n, v in zip(names, vals) if n]
            i += 3
        else:
            i += 1
    return res


def month_days(m):
    return calendar.monthrange(YEAR, m)[1]


def last_day_available(m):
    if date(YEAR, m, 1) > DATA_END:
        return 0
    if m == DATA_END.month:
        return DATA_END.day
    return month_days(m)


def month_status(m):
    if date(YEAR, m, 1) > DATA_END:
        return "future"
    if m == DATA_END.month and DATA_END.day < month_days(m):
        return "partial"
    return "complete"


def aggregate(daily, agg, sparse, m, upto_day=None):
    """Aggregate a daily dict for month m (optionally days 1..upto_day)."""
    last = upto_day if upto_day else last_day_available(m)
    if last == 0:
        return None
    days = [f"{YEAR}-{m:02d}-{d:02d}" for d in range(1, last + 1)]
    present = [d for d in days if d in daily]
    if not sparse and len(present) < len(days):
        return {"value": None, "days": len(present), "expected": len(days), "note": "faltan días"}
    vals = [daily.get(d, 0.0) for d in days]
    v = sum(vals) if agg == "sum" else sum(vals) / len(vals)
    return {"value": round(v, 2), "days": len(days), "expected": month_days(m)}


def load_mc(name):
    return json.load(open(os.path.join(MC, name), encoding="utf-8"))


def num(x):
    return None if x is None else float(x)


def mc_daily(js):
    cols = [c.split(" ")[1] for c in js["columns"][:-1]]
    daily = {}
    for r in js["rows"]:
        d = r[-1]
        daily[f"{d[:4]}-{d[4:6]}-{d[6:]}"] = {c: num(v) for c, v in zip(cols, r[:-1])}
    return daily


def ts(s):
    return datetime.strptime(s, "%Y%m%d%H%M%S")


# Topic rules (applied in order; first match wins). Transparent keyword rules,
# not a judgement score. "tags" add the specialist/creator flag independently.
# Client and specialist names are private: this repository is public.
with open(os.path.join(ROOT, "interno", "fuentes", "nombres-temas.json"), encoding="utf-8") as _f:
    PRIVATE = json.load(_f)

TOPIC_RULES = [
    ("Contenido global traducido", r"contenido global|testimonio global"),
    ("Caso de cliente / instalación", r"cliente|adquisici|entregamos|jornada de entrega|suma EMFUSION|nuevo equipo|ecosistema|da la bienvenida|equipo combinado|BTL 4000 Premium|" + PRIVATE["clientes"]),
    ("Evento, congreso o formación", r"Congreso|Summit|SUMMIT|taller|Taller|webinar|Webinar|IMCAS|ponencia|jornada|cena|evento|Masterclass|PRODERMA|AMLAR|NeuroLATAM|Neuro LATAM|rifa|apacitaci|IAOMS|actualizaci"),
    ("Efeméride con producto", r"(D[ií]a (Mundial|Internacional|Nacional)|Semana Mundial|día internacional).*(EXOMIND|EMSELLA|EMFEMME|EMFUSION|EXION|EMSCULPT|EMFACE|Holter|ABPM|Magnetotherapy|SPINAL|HeartSave|Onda|HIL|ondas|demo)"),
    ("Efeméride institucional", r"D[ií]a|Feliz|#8M|#DíaDeLaMadre|Bienvenido 2026|SAN VALENT|Independencia|enfermer|quirófano|cáncer de mama|mujeres que|conmemoramos"),
    ("Producto / tecnología", r"."),
]
SPECIALIST = r"Dr\.|Dra\.|@\w+md|Máster|MSc\.|Lic\.|Licda\.|" + PRIVATE["especialistas"]


def classify(caption):
    for name, rx in TOPIC_RULES:
        flags = re.S | (re.I if name.startswith("Evento") else 0)
        if re.search(rx, caption or "", flags=flags):
            return name
    return "Sin texto"


def build_brand(key, b):
    base = os.path.join(ROOT, b["folder"], "metricas")
    res = {"label": b["label"], "metricoolId": b["metricool"], "instagram": b["ig"], "facebookPageId": b["fbPageId"],
           "networks": {}, "audience": {}, "content": [], "discrepancies": [], "stories": [], "followers": {}}

    # ---- CSV monthly series -------------------------------------------------
    daily_by = {}
    for net, files in CSV_METRICS.items():
        netres = {"metrics": {}}
        for fname, (mkey, agg, label, definition) in files.items():
            daily = read_daily_csv(os.path.join(base, net, fname))
            daily_by[(net, mkey)] = daily
            months = {}
            for m in range(1, 13):
                a = aggregate(daily, agg, (net, mkey) in SPARSE_OK, m)
                months[m] = a
            # equal-period comparison for the partial month: days 1..N of each month
            n = last_day_available(DATA_END.month)
            same_period = {m: aggregate(daily, agg, (net, mkey) in SPARSE_OK, m, upto_day=n) for m in range(1, DATA_END.month + 1)}
            netres["metrics"][mkey] = {
                "label": label, "agg": agg, "definition": definition,
                "source": f"CSV Meta Business Suite · {b['folder']}/metricas/{net}/{fname}",
                "monthly": months, "firstDays": {"days": n, "values": same_period},
                "daily": {d: v for d, v in sorted(daily.items())},
            }
        res["networks"][net] = netres
        res["audience"][net] = read_public_csv(os.path.join(base, net, "Público.csv"))
        res["audience"][net]["source"] = f"CSV Meta Business Suite · {b['folder']}/metricas/{net}/Público.csv (instantánea a la fecha de exportación)"

    # ---- Metricool IG evolution (extra metrics + cross-check) ---------------
    ev = mc_daily(load_mc(f"{key}_ig_evolution.json"))
    extra = {
        "accountsEngaged": ("Cuentas que interactuaron (suma diaria)", "sum", "Metricool IGEV42. Suma de valores diarios: una misma cuenta puede contarse en varios días."),
        "followersGained": ("Seguidores ganados", "sum", "Metricool IGEV43."),
        "followersLost": ("Seguidores perdidos", "sum", "Metricool IGEV44."),
        "views": ("Visualizaciones (Metricool)", "sum", "Metricool IGEV05: todos los formatos + perfil. Definición distinta a la exportación de Meta; no se mezcla."),
        "reach": ("Alcance diario (Metricool)", "avg", "Metricool IGEV06."),
    }
    mcm = {}
    for mkey, (label, agg, definition) in extra.items():
        daily = {d: v[mkey] for d, v in ev.items() if v.get(mkey) is not None and d <= DATA_END.isoformat()}
        months = {m: aggregate(daily, agg, False, m) for m in range(1, 13)}
        mcm[mkey] = {"label": label, "agg": agg, "definition": definition,
                     "source": f"Metricool MCP · brand {b['metricool']} · interno/fuentes/metricool/{key}_ig_evolution.json",
                     "monthly": months}
    # accountsEngaged reads 0 every day until the series really starts: days before
    # the first non-zero value are unavailable, and so is the month containing it.
    ae_days = sorted(d for d, v in ev.items() if (v.get("accountsEngaged") or 0) > 0)
    if ae_days:
        first = ae_days[0]
        for m in range(1, int(first[5:7]) + 1):
            mcm["accountsEngaged"]["monthly"][m] = {"value": None, "days": 0, "expected": month_days(m),
                                                    "note": f"Metricool devuelve 0 hasta el {first}: serie no disponible antes"}
        mcm["accountsEngaged"]["seriesStart"] = first
    res["networks"]["instagram"]["metricool"] = mcm
    fol = [(d, v["followers"]) for d, v in sorted(ev.items()) if v.get("followers") is not None]
    res["followers"]["instagram"] = {"series": fol, "source": "Metricool IGEV01 (solo desde la conexión, 2026-10-08)"}

    # cross-checks CSV vs Metricool
    for m in range(1, DATA_END.month + 1):
        def s(daily):
            return sum(daily.get(f"{YEAR}-{m:02d}-{d:02d}", 0) for d in range(1, last_day_available(m) + 1))
        csv_reach = s(daily_by[("instagram", "reach")])
        mc_reach = s({d: v["reach"] for d, v in ev.items() if v.get("reach") is not None})
        csv_views = s(daily_by[("instagram", "views")])
        mc_views = s({d: v["views"] for d, v in ev.items() if v.get("views") is not None})
        csv_fol = s(daily_by[("instagram", "follows")])
        mc_fol = s({d: v["followersGained"] for d, v in ev.items() if v.get("followersGained") is not None})
        res["discrepancies"].append({"month": m, "reachCsvSum": csv_reach, "reachMcSum": mc_reach,
                                     "viewsCsv": csv_views, "viewsMc": mc_views,
                                     "followsCsv": csv_fol, "followsMc": mc_fol, "partial": month_status(m) == "partial"})
    # Partial month: if CSV new-follows disagree with Metricool, the CSV export is
    # incomplete for those days (its file is sparse), so the CSV value is withheld.
    last = res["discrepancies"][-1]
    if last["partial"] and last["followsCsv"] != last["followsMc"]:
        fm = res["networks"]["instagram"]["metrics"]["follows"]
        note = (f"El CSV de seguidores ({last['followsCsv']:.0f}) no coincide con Metricool "
                f"({last['followsMc']:.0f}) en el mes parcial; ver «Fuentes y método»")
        fm["monthly"][last["month"]] = {"value": None, "days": 0, "expected": month_days(last["month"]), "note": note}
        fm["firstDays"]["values"][last["month"]] = {"value": None, "days": 0, "expected": month_days(last["month"]), "note": note}
    res["csvLastDate"] = {f"{net}/{fname}": max(read_daily_csv_all(os.path.join(base, net, fname)))
                          for net, files in CSV_METRICS.items() for fname in files}

    # ---- Content (post level) -------------------------------------------------
    def add_rows(js, net, fmt_fn, fields):
        cols = [c.split(" ")[1] for c in js["columns"]]
        for r in js["rows"]:
            row = dict(zip(cols, r))
            item = {"net": net, "date": ts(row["datetime"]).strftime("%Y-%m-%d %H:%M"), "format": fmt_fn(row),
                    "url": row.get("url") or row.get("link"), "caption": row.get("content", "")}
            for k_out, k_in in fields.items():
                item[k_out] = num(row.get(k_in))
            res["content"].append(item)

    igfmt = {"FEED_CAROUSEL_ALBUM": "Carrusel", "FEED_IMAGE": "Imagen", "FEED_VIDEO": "Video"}
    add_rows(load_mc(f"{key}_ig_reels.json"), "instagram", lambda r: "Reel",
             {"reach": "reach", "views": "views", "likes": "likes", "comments": "comments", "saves": "saved",
              "shares": "shares", "interactions": "interactions", "engagement": "engagement", "avgWatch": "avgWatchTime"})
    add_rows(load_mc(f"{key}_ig_posts.json"), "instagram", lambda r: igfmt.get(r["type"], r["type"]),
             {"reach": "reach", "views": "views", "likes": "likes", "comments": "comments", "saves": "saved",
              "shares": "shares", "interactions": "interactions", "engagement": "engagement", "follows": "follows"})
    fbfmt = {"album": "Álbum/carrusel", "photo": "Imagen", "video": "Video"}
    add_rows(load_mc(f"{key}_fb_posts.json"), "facebook", lambda r: fbfmt.get(r["type"], r["type"]),
             {"reach": "reach", "impressions": "impressions", "reactions": "reactions", "comments": "comments",
              "shares": "shares", "clicks": "clicks", "engagement": "engagement"})
    add_rows(load_mc(f"{key}_fb_reels.json"), "facebook", lambda r: "Reel",
             {"views": "videoViews", "likes": "likes", "actions": "actions", "avgWatch": "avgTimeWatched"})
    for c in res["content"]:
        # Metricool returns reach 0 when it has no reach for the item: mark unavailable
        if c["net"] == "facebook" and c.get("reach") == 0:
            c["reach"] = None
            c["engagement"] = None
        if c["net"] == "facebook" and c["format"] == "Reel" and c.get("views") == 0 and c.get("likes") == 0:
            c["views"] = None
        if c["net"] == "facebook" and c["format"] != "Reel":
            c["interactions"] = sum(c.get(k) or 0 for k in ("reactions", "comments", "shares"))
        if c["net"] == "facebook" and c["format"] == "Reel":
            c["interactions"] = None  # likes only; not comparable
    res["content"].sort(key=lambda c: c["date"])
    # Facebook items have no caption in the extraction: inherit caption/topic from the
    # Instagram piece published the same day (same format family), and record it.
    ig = [c for c in res["content"] if c["net"] == "instagram"]
    for c in res["content"]:
        if c["net"] == "facebook" and not c["caption"]:
            same = [i for i in ig if i["date"][:10] == c["date"][:10] and ((i["format"] == "Reel") == (c["format"] == "Reel"))]
            if same:
                c["caption"] = same[0]["caption"]
                c["captionFrom"] = "Instagram del mismo día"
    for c in res["content"]:
        c["topic"] = classify(c["caption"]) if c["caption"] else "Sin texto"
        c["specialist"] = bool(re.search(SPECIALIST, c["caption"] or ""))

    st = load_mc("stories_y_seguidores_fb.json")
    cols = [c.split(" ")[1] for c in st["ig_stories"]["columns"]]
    for r in st["ig_stories"][key]["rows"]:
        row = dict(zip(cols, r))
        reach = num(row["reach"])
        res["stories"].append({"date": ts(row["datetime"]).strftime("%Y-%m-%d %H:%M"), "type": row["type"],
                               "reach": None if reach == 0 else reach,
                               "impressions": None if reach == 0 else num(row["impressions"]),
                               "replies": num(row["replies"]), "exits": num(row["exits"]),
                               "tapsForward": num(row["tapsForward"]), "tapsBack": num(row["tapsBack"])})
    fb = st["fb_followers"][key]["rows"]
    res["followers"]["facebook"] = {"series": sorted([(f"{r[4][:4]}-{r[4][4:6]}-{r[4][6:]}", float(r[0])) for r in fb]),
                                    "source": "Metricool FBEV17 (solo desde la conexión, 2026-10-09)"}

    demo = load_mc("demografia_ig.json")
    res["audience"]["instagramMetricool"] = {
        "ageGender": [{"age": a, "gender": g, "followers": float(v)} for a, g, v in demo[f"{key}_age_gender"]],
        "cities": [{"name": n.split(",")[0], "share": round(float(v) * 100, 2)} for n, v in demo[f"{key}_cities"]],
        "source": "Metricool IGAG/IGDC, instantánea 2026-11-05",
    }
    bt = load_mc("best_time_ig.json")
    res["audience"]["bestTimeInstagram"] = {"matrix": bt[key], "source": "Metricool getBestTimeToPostByNetwork (índice relativo)", "dayNote": bt["note"]}
    return res


def main():
    data = {
        "generated": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "today": TODAY.isoformat(),
        "dataEnd": DATA_END.isoformat(),
        "year": YEAR,
        "months": {m: {"status": month_status(m), "daysAvailable": last_day_available(m), "daysInMonth": month_days(m)} for m in range(1, 13)},
        "brands": {k: build_brand(k, b) for k, b in BRANDS.items()},
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("/* Generado por scripts/build_btl_data.py — no editar a mano. Datos internos: no publicar. */\n")
        f.write("window.BTL_METRICS = ")
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
        f.write(";\n")
    print("OK", OUT, os.path.getsize(OUT), "bytes")


if __name__ == "__main__":
    sys.exit(main())
