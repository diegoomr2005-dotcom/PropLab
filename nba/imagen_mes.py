"""Imagen del mes (1080 × 1350, buena para WhatsApp e Instagram) con el balance y el calendario de una persona."""
import calendar
import io
from datetime import date

from PIL import Image, ImageDraw, ImageFont

FUENTES = "C:/Windows/Fonts/"
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
         "noviembre", "diciembre"]
FONDO, CAJA, BORDE = (11, 20, 17), (17, 30, 26), (32, 54, 47)
BLANCO, GRIS, GRIS2 = (232, 245, 239), (143, 169, 160), (90, 100, 97)
VERDE, ROJO, AMBAR = (46, 229, 157), (255, 90, 78), (242, 193, 78)


def _f(nombre, tam):
    try:
        return ImageFont.truetype(FUENTES + nombre, tam)
    except OSError:
        return ImageFont.load_default()


def _eur(x, signo=True):
    s = f"{abs(x):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    if not signo:
        return f"{s} €"
    return f"{'+' if x > 0 else '−' if x < 0 else ''}{s} €"


def generar(df, nombre, anio, mes):
    """df: apuestas de esa persona con columnas fecha (date), importe, cuota, estado, resultado."""
    W, H = 1080, 1600  # se recorta al final según las semanas del mes
    im = Image.new("RGB", (W, H), FONDO)
    d = ImageDraw.Draw(im)
    dm = df[[f.year == anio and f.month == mes for f in df["fecha"]]] if not df.empty else df
    cerr = dm[dm["estado"].isin(["ganada", "perdida"])] if not dm.empty else dm
    neto = float(dm["resultado"].sum()) if not dm.empty else 0.0
    apostado = float(cerr["importe"].sum()) if not cerr.empty else 0.0
    gan = int((cerr["estado"] == "ganada").sum()) if not cerr.empty else 0
    per = int((cerr["estado"] == "perdida").sum()) if not cerr.empty else 0
    col_neto = VERDE if neto > 0 else ROJO if neto < 0 else BLANCO

    # cabecera
    d.text((70, 60), "NBA · MIS APUESTAS", font=_f("seguisb.ttf", 34), fill=VERDE)
    d.text((70, 105), f"{MESES[mes - 1].capitalize()} {anio}", font=_f("seguibl.ttf", 72), fill=BLANCO)
    d.text((70, 195), nombre, font=_f("segoeui.ttf", 40), fill=GRIS)

    # balance grande
    d.rounded_rectangle((60, 270, W - 60, 470), 28, fill=CAJA, outline=BORDE, width=2)
    d.text((100, 295), "Balance del mes", font=_f("segoeui.ttf", 34), fill=GRIS)
    d.text((100, 340), _eur(neto), font=_f("seguibl.ttf", 96), fill=col_neto)

    # tres cajas
    cajas = [("Apostado", _eur(apostado, False)), ("Ganadas / perdidas", f"{gan} / {per}"),
             ("Rentabilidad", f"{neto / apostado:+.0%}" if apostado else "–")]
    ancho = (W - 120 - 40) // 3
    for i, (t, v) in enumerate(cajas):
        x = 60 + i * (ancho + 20)
        d.rounded_rectangle((x, 495, x + ancho, 625), 24, fill=CAJA, outline=BORDE, width=2)
        d.text((x + 24, 515), t, font=_f("segoeui.ttf", 26), fill=GRIS)
        d.text((x + 24, 555), v, font=_f("seguibl.ttf", 44), fill=BLANCO)

    # calendario
    top = 660
    celda_w, celda_h, gap = (W - 120 - 6 * 10) // 7, 92, 10
    for i, dia in enumerate(["L", "M", "X", "J", "V", "S", "D"]):
        d.text((60 + i * (celda_w + gap) + celda_w // 2 - 8, top), dia, font=_f("seguisb.ttf", 26), fill=GRIS)
    y = top + 45
    hoy = date.today()
    for semana in calendar.Calendar(0).monthdatescalendar(anio, mes):
        for i, dia in enumerate(semana):
            if dia.month != mes:
                continue
            x = 60 + i * (celda_w + gap)
            ddia = dm[[f == dia for f in dm["fecha"]]] if not dm.empty else dm
            fill, borde, txt, col = (28, 31, 30), (42, 46, 45), "", GRIS2
            if not ddia.empty:
                n = float(ddia["resultado"].sum())
                cerradas = ddia["estado"].isin(["ganada", "perdida", "nula", "extra", "ajuste"]).any()
                if cerradas and n > 0:
                    fill, borde, txt, col = (15, 51, 38), (31, 107, 78), _eur(n).replace(",00", ""), VERDE
                elif cerradas and n < 0:
                    fill, borde, txt, col = (58, 20, 20), (122, 42, 38), _eur(n).replace(",00", ""), ROJO
                elif not cerradas:
                    fill, borde, txt, col = (46, 40, 20), (107, 90, 34), "pend.", AMBAR
            d.rounded_rectangle((x, y, x + celda_w, y + celda_h), 16, fill=fill,
                                outline=VERDE if dia == hoy else borde, width=3 if dia == hoy else 2)
            d.text((x + 12, y + 8), str(dia.day), font=_f("seguisb.ttf", 22),
                   fill=BLANCO if txt else GRIS2)
            if txt:
                f = _f("seguibl.ttf", 22 if len(txt) > 7 else 26)
                tw = d.textlength(txt, font=f)
                d.text((x + (celda_w - tw) / 2, y + 48), txt, font=f, fill=col)
        y += celda_h + gap

    # mejor día
    if not cerr.empty:
        por_dia = dm[dm["estado"].isin(["ganada", "perdida", "nula", "extra", "ajuste"])].groupby("fecha")["resultado"].sum()
        mejor = por_dia.idxmax()
        d.text((70, y + 20), f"Mejor día: {mejor:%d/%m}  {_eur(por_dia.max())}", font=_f("seguisb.ttf", 32),
               fill=VERDE if por_dia.max() > 0 else GRIS)
    im = im.crop((0, 0, W, max(y + 100, 1350)))
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()
