"""Generación de PDF (ReportLab). Tamaños carta (216×279 mm) y A4 (210×297 mm)."""
import io
import json
import re
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, LETTER
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.platypus.flowables import Flowable

from .util import age, fmt_birth, label, parse_utc
from zoneinfo import ZoneInfo

INK = colors.HexColor("#1d2b36")
MUTED = colors.HexColor("#5b6b77")
ACCENT = colors.HexColor("#0f6e66")

_base = dict(fontName="Helvetica", fontSize=12, leading=18, textColor=INK)   # v0.31: más espacio entre líneas (pedido 8-dic-2026)   # v0.22: letra 12 a pedido del Dr. Lainez (antes 10)
ST = {
    "doctor": ParagraphStyle("doctor", **{**_base, "fontName": "Helvetica-Bold", "fontSize": 17, "leading": 21}),
    "sub": ParagraphStyle("sub", **{**_base, "fontSize": 11, "leading": 14, "textColor": MUTED}),
    "title": ParagraphStyle("title", **{**_base, "fontName": "Helvetica-Bold", "fontSize": 13.5, "leading": 17.5, "textColor": ACCENT}),
    "body": ParagraphStyle("body", **_base),
    "med": ParagraphStyle("med", **{**_base, "fontName": "Helvetica-Bold", "fontSize": 13, "leading": 16.5}),
    "subr": ParagraphStyle("subr", **{**_base, "fontSize": 11, "leading": 14, "textColor": MUTED, "alignment": 2}),
    "item9": ParagraphStyle("item9", **{**_base, "fontSize": 11, "leading": 14}),
    "small": ParagraphStyle("small", **{**_base, "fontSize": 10, "leading": 12.5, "textColor": MUTED}),
}


def _img_flowable(data: bytes, max_w, max_h):
    from PIL import Image as PILImage
    from reportlab.platypus import Image as RLImage
    w, h = PILImage.open(io.BytesIO(data)).size
    k = min(max_w / w, max_h / h)
    return RLImage(io.BytesIO(data), width=w * k, height=h * k)


def _logos(assets) -> list:
    """Logos cargados en Ajustes, en orden (logo 1, 2 y 3). v0.27.0: hasta 3."""
    return [assets[k] for k in ("logo", "logo2", "logo3") if assets and assets.get(k)]


def _logo_row(logos, width, max_h):
    """Fila con 2 o 3 logos grandes, repartidos a lo ancho de la hoja."""
    n = len(logos)
    cw = width / n
    imgs = [_img_flowable(data, cw - 8 * mm, max_h) for data in logos]
    t = Table([imgs], colWidths=[cw] * n)
    t.setStyle(TableStyle([("ALIGN", (0, 0), (-1, -1), "CENTER"), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                           ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                           ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
    return t


LOGO_POSITIONS = {"izquierda": "Izquierda", "centro": "Centro", "derecha": "Derecha"}
LOGO_SIZES = {"pequeno": ("Pequeño", 18), "mediano": ("Mediano", 26), "grande": ("Grande", 34),
              "muy_grande": ("Muy grande", 44)}   # alto máximo en el informe (mm)


def _layout(assets):
    """Colocación elegida en Ajustes (v0.28.0) o None si el médico no eligió (se usa la colocación automática)."""
    lay = (assets or {}).get("_layout")
    return lay if isinstance(lay, dict) and lay else None


class _Shifted:
    """Imagen movida unos milímetros (arriba/abajo, izquierda/derecha) sin cambiar el espacio que ocupa (v0.28.0)."""
    def __new__(cls, img, dx_mm=0, dy_mm=0):
        from reportlab.platypus.flowables import Flowable

        class Shifted(Flowable):
            def __init__(self):
                super().__init__()
                self.img, self.dx, self.dy = img, dx_mm * mm, dy_mm * mm
                self.hAlign = getattr(img, "hAlign", "LEFT")

            def wrap(self, aw, ah):
                self.width, self.height = self.img.wrap(aw, ah)
                return self.width, self.height

            def draw(self):
                # dy positivo = bajar; en PDF el eje Y crece hacia arriba
                self.img.drawOn(self.canv, self.dx, -self.dy)

        return Shifted()


LOGO_OFFSET_MAX = 20     # mm que se puede mover cada logo en cada dirección


def _letterhead(text, assets, width, big):
    """Encabezado con los logos donde el médico los puso: izquierda / centro / derecha.

    - Centro libre: [logos izq.] [nombre y datos] [logos der.].
    - Con logo al centro: fila [izq. | centro | der.] y debajo el nombre y los datos."""
    lay = _layout(assets)
    slots = {"izquierda": [], "centro": [], "derecha": []}
    scale = 1 if big else 0.65

    def num(v):
        try:
            return max(-LOGO_OFFSET_MAX, min(LOGO_OFFSET_MAX, float(v or 0)))
        except (TypeError, ValueError):
            return 0.0

    for k in ("logo", "logo2", "logo3"):
        if assets and assets.get(k):
            size = LOGO_SIZES.get(lay.get(f"{k}_size") or lay.get("size"), LOGO_SIZES["grande"])[1]
            slots[lay.get(k) if lay.get(k) in slots else "izquierda"].append(
                (assets[k], size * scale * mm, num(lay.get(f"{k}_dx")) * scale, num(lay.get(f"{k}_dy")) * scale))

    def cell(imgs, w, align):
        if not imgs:
            return ""
        each = (w - 2 * mm * (len(imgs) - 1)) / len(imgs)
        flow = []
        for d, h, dx, dy in imgs:
            im = _img_flowable(d, each, h)
            im.hAlign = align
            flow.append(_Shifted(im, dx, dy) if (dx or dy) else im)
        if len(flow) == 1:
            flow[0].hAlign = align
            return flow[0]
        t = Table([flow], colWidths=[each + 2 * mm] * len(flow))
        t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                               ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
        t.hAlign = align
        return t

    def centered(flows):
        out = []
        for f in flows:
            if isinstance(f, Paragraph):
                st = ParagraphStyle(f.style.name + "-c", parent=f.style, alignment=1)
                out.append(Paragraph(f.text, st))
            else:
                out.append(f)
        return out

    base = [("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0)]
    L, C, R = slots["izquierda"], slots["centro"], slots["derecha"]
    if not (L or C or R):
        return text
    if C:
        third = width / 3
        row = Table([[cell(L, third - 4 * mm, "LEFT"), cell(C, third, "CENTER"), cell(R, third - 4 * mm, "RIGHT")]],
                    colWidths=[third] * 3)
        row.setStyle(TableStyle(base + [("ALIGN", (0, 0), (0, 0), "LEFT"), ("ALIGN", (1, 0), (1, 0), "CENTER"),
                                        ("ALIGN", (2, 0), (2, 0), "RIGHT")]))
        return [row, Spacer(1, 2 * mm)] + (centered(text) if text else [])
    side = width * (0.26 if big else 0.22)
    cols, widths = [], []
    if L:
        cols.append(cell(L, side - 3 * mm, "LEFT")); widths.append(side)
    cols.append(centered(text) if (L and R) else text); widths.append(width - side * ((1 if L else 0) + (1 if R else 0)))
    if R:
        cols.append(cell(R, side - 3 * mm, "RIGHT")); widths.append(side)
    t = Table([cols], colWidths=widths)
    t.setStyle(TableStyle(base + ([("ALIGN", (-1, 0), (-1, 0), "RIGHT")] if R else [])))
    return [t]


def _with_logo(story, assets, width, big=False):
    """Logos de la clínica en el encabezado. Uno: a la izquierda del nombre. Dos o tres: fila arriba, grandes.
    Si el médico eligió posiciones en Ajustes (v0.28.0), se respetan."""
    logos = _logos(assets)
    if not logos:
        return story
    if _layout(assets):
        return _letterhead(story, assets, width, big)
    if len(logos) > 1:
        return [_logo_row(logos, width, (30 if big else 20) * mm), Spacer(1, 2 * mm)] + story
    lw, lh = ((48, 32) if big else (30, 22))
    logo = _img_flowable(logos[0], lw * mm, lh * mm)
    t = Table([[logo, story]], colWidths=[(lw + 4) * mm, width - (lw + 4) * mm])
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    return [t]


def _sig_img(assets):
    """Imagen de firma escaneada (no es una firma electrónica verificable)."""
    if not assets or not assets.get("firma"):
        return ""
    return _img_flowable(assets["firma"], 60 * mm, 15 * mm)


# v0.24.1: los documentos NO llevan pie con «Generado con GastroMed Pro» ni el titular de la licencia (pedido del Dr. Lainez).


def _e(s) -> str:
    return escape(str(s or ""))


def prescription_pdf(r, items, p, s, size: str, allergies, assets=None) -> bytes:
    buf = io.BytesIO()
    pagesize = LETTER if size == "carta" else A4
    doc = SimpleDocTemplate(buf, pagesize=pagesize, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm,
                            bottomMargin=22 * mm, title="Receta médica", author=s["doctor_display_name"],
                            subject="Receta", creator="GastroMed Pro")
    tz = ZoneInfo(s["timezone"])
    issued = parse_utc(r["issued_at"]).astimezone(tz)
    width = pagesize[0] - 36 * mm

    story = [Paragraph(_e(s["doctor_display_name"]), ST["doctor"])]
    sub = [x for x in [s["specialty"], f"Colegiación: {s['license_number']}" if s["license_number"] else None] if x]
    if sub:
        story.append(Paragraph(_e(" · ".join(sub)), ST["sub"]))
    contact = [x for x in [s["address"], f"Tel.: {s['phones']}" if s["phones"] else None, s["contact_email"]] if x]
    if contact:
        story.append(Paragraph(_e(" · ".join(contact)), ST["sub"]))
    story = _with_logo(story, assets, width)
    story.append(Spacer(1, 4 * mm))

    head = Table([[Paragraph("RECETA MÉDICA", ST["title"]),
                   Paragraph(f"Fecha: {issued:%d/%m/%Y}", ST["subr"])]],
                 colWidths=[width * 0.6, width * 0.4])
    head.setStyle(TableStyle([("LINEABOVE", (0, 0), (-1, 0), 1.2, ACCENT), ("ALIGN", (1, 0), (1, 0), "RIGHT"),
                              ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 6), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                              ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    story.append(head)

    if p["allergy_status"] == "con_alergias" and allergies:
        alg = "; ".join(f"{a['substance']} ({label('severity', a['severity']).lower()})" for a in allergies)
    else:
        alg = label("allergy_status", p["allergy_status"])
    doc_line = "" if p["document_type"] == "sin_documento" else f" · {label('document_type', p['document_type'])}: {_e(p['document_number'])}"
    pt = Table([[Paragraph(f"<b>Paciente:</b> {_e(p['first_names'])} {_e(p['last_names'])}", ST["body"]),
                 Paragraph(f"<b>Edad:</b> {_e(age(p['birth_date'], issued.date()))}", ST["body"])],
                [Paragraph(f"<b>Expediente:</b> {_e(p['mrn'])}{doc_line}", ST["sub"]),
                 Paragraph(f"<b>Nac.:</b> {_e(fmt_birth(p['birth_date']))}", ST["sub"])],
                [Paragraph(f"<b>Alergias:</b> {_e(alg)}", ST["body"]), ""]],
               colWidths=[width * 0.7, width * 0.3])
    pt.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#eef4f3")), ("SPAN", (0, 2), (1, 2)),
                            ("LEFTPADDING", (0, 0), (-1, -1), 6), ("TOPPADDING", (0, 0), (-1, -1), 3),
                            ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
    story += [Spacer(1, 3 * mm), pt, Spacer(1, 5 * mm)]

    for i, it in enumerate(items, 1):
        name = _e(it["active_ingredient"]) + (f" — {_e(it['presentation'])}" if it["presentation"] else "")
        detail = (f"<b>Dosis:</b> {_e(it['dose'])} {_e(it['dose_unit'])} &nbsp;·&nbsp; <b>Vía:</b> {_e(it['route'])} &nbsp;·&nbsp; "
                  f"<b>Frecuencia:</b> {_e(it['frequency'])} &nbsp;·&nbsp; <b>Duración:</b> {_e(it['duration'])} &nbsp;·&nbsp; "
                  f"<b>Cantidad:</b> {_e(it['quantity'])}")
        block = [Paragraph(f"{i}. {name}", ST["med"]), Paragraph(detail, ST["body"])]
        if it["instructions"]:
            block.append(Paragraph(f"<i>Indicaciones:</i> {_e(it['instructions'])}".replace("\n", "<br/>"), ST["body"]))
        block.append(Spacer(1, 3.5 * mm))
        story.append(KeepTogether(block))

    if r["general_instructions"]:
        story += [Spacer(1, 2 * mm), Paragraph("Indicaciones generales", ST["title"]),
                  Paragraph(_e(r["general_instructions"]).replace("\n", "<br/>"), ST["body"])]

    sig = Table([[_sig_img(assets)], [Paragraph(f"<b>{_e(s['doctor_display_name'])}</b><br/>Firma y sello", ST["sub"])]],
                colWidths=[70 * mm], rowHeights=[18 * mm, None])
    sig.setStyle(TableStyle([("LINEBELOW", (0, 0), (0, 0), 0.8, INK), ("ALIGN", (0, 1), (0, 1), "CENTER"),
                             ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    outer = Table([[sig]], colWidths=[width])
    outer.setStyle(TableStyle([("ALIGN", (0, 0), (0, 0), "RIGHT")]))
    story += [Spacer(1, 10 * mm), KeepTogether([outer])]

    voided = r["status"] == "anulada"

    def on_page(canvas, d):
        canvas.saveState()
        canvas.setFont("Helvetica", 8.5)
        canvas.setFillColor(MUTED)
        canvas.drawRightString(pagesize[0] - 18 * mm, 12 * mm, f"Página {d.page}")
        if voided:
            canvas.setFont("Helvetica-Bold", 64)
            canvas.setFillColor(colors.Color(0.75, 0.1, 0.1, alpha=0.25))
            canvas.translate(pagesize[0] / 2, pagesize[1] / 2)
            canvas.rotate(35)
            canvas.drawCentredString(0, 0, "ANULADA")
        canvas.restoreState()

    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    return buf.getvalue()


def _g(it):
    try:
        return it["grp"]
    except (KeyError, IndexError):
        return None


def order_pdf(o, items, p, s, size: str, type_label: str, priority_label: str, assets=None) -> bytes:
    """Solicitud de laboratorio, imagen o endoscopia."""
    buf = io.BytesIO()
    pagesize = LETTER if size == "carta" else A4
    doc = SimpleDocTemplate(buf, pagesize=pagesize, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm,
                            bottomMargin=22 * mm, title=f"Solicitud de {type_label}", author=s["doctor_display_name"],
                            creator="GastroMed Pro")
    tz = ZoneInfo(s["timezone"])
    issued = parse_utc(o["created_at"]).astimezone(tz)
    width = pagesize[0] - 36 * mm
    story = [Paragraph(_e(s["doctor_display_name"]), ST["doctor"])]
    sub = [x for x in [s["specialty"], f"Colegiación: {s['license_number']}" if s["license_number"] else None] if x]
    if sub:
        story.append(Paragraph(_e(" · ".join(sub)), ST["sub"]))
    contact = [x for x in [s["address"], f"Tel.: {s['phones']}" if s["phones"] else None] if x]
    if contact:
        story.append(Paragraph(_e(" · ".join(contact)), ST["sub"]))
    story = _with_logo(story, assets, width)
    story.append(Spacer(1, 4 * mm))
    head = Table([[Paragraph(f"SOLICITUD DE {_e(type_label.upper())}", ST["title"]),
                   Paragraph(f"Fecha: {issued:%d/%m/%Y}<br/>Prioridad: {_e(priority_label)}", ST["subr"])]],
                 colWidths=[width * 0.6, width * 0.4])
    head.setStyle(TableStyle([("LINEABOVE", (0, 0), (-1, 0), 1.2, ACCENT), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                              ("TOPPADDING", (0, 0), (-1, -1), 6), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    story.append(head)
    doc_line = "" if p["document_type"] == "sin_documento" else f" · {_e(p['document_number'])}"
    pt = Table([[Paragraph(f"<b>Paciente:</b> {_e(p['first_names'])} {_e(p['last_names'])}", ST["body"]),
                 Paragraph(f"<b>Edad:</b> {_e(age(p['birth_date'], issued.date()))}", ST["body"])],
                [Paragraph(f"<b>Expediente:</b> {_e(p['mrn'])}{doc_line}", ST["sub"]),
                 Paragraph(f"<b>Sexo:</b> {_e(label('sex', p['sex']))}", ST["sub"])]], colWidths=[width * 0.7, width * 0.3])
    pt.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#eef4f3")), ("LEFTPADDING", (0, 0), (-1, -1), 6),
                            ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
    story += [Spacer(1, 3 * mm), pt, Spacer(1, 5 * mm), Paragraph("Estudios solicitados", ST["title"])]
    if any(_g(it) for it in items):
        # Agrupado por sección, como la hoja de solicitud
        groups = {}
        for it in items:
            groups.setdefault(_g(it) or "Otras pruebas", []).append(it["description"])
        for gname, descs in groups.items():
            story.append(Paragraph(f"<b>{_e(gname)}</b>", ST["body"]))
            if gname == "Perfiles":
                for d_ in descs:
                    name, _, comps = d_.partition(": ")
                    story.append(Paragraph(f"• <b>{_e(name)}</b>" + (f" <font size=8>({_e(comps)})</font>" if comps else ""), ST["body"]))
            else:
                cells = [Paragraph("• " + _e(d_), ST["item9"]) for d_ in descs]
                rows = [cells[i:i + 2] + [""] * (2 - len(cells[i:i + 2])) for i in range(0, len(cells), 2)]
                t = Table(rows, colWidths=[width / 2] * 2)
                t.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 8), ("TOPPADDING", (0, 0), (-1, -1), 1),
                                       ("BOTTOMPADDING", (0, 0), (-1, -1), 1), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
                story.append(t)
            story.append(Spacer(1, 2 * mm))
    else:
        for i, it in enumerate(items, 1):
            story.append(Paragraph(f"{i}. {_e(it['description'])}", ST["body"]))
    if o["indication"]:
        story += [Spacer(1, 4 * mm), Paragraph("Indicación clínica / datos relevantes", ST["title"]),
                  Paragraph(_e(o["indication"]).replace("\n", "<br/>"), ST["body"])]
    sig = Table([[_sig_img(assets)], [Paragraph(f"<b>{_e(s['doctor_display_name'])}</b><br/>Firma y sello", ST["sub"])]],
                colWidths=[70 * mm], rowHeights=[18 * mm, None])
    sig.setStyle(TableStyle([("LINEBELOW", (0, 0), (0, 0), 0.8, INK), ("ALIGN", (0, 1), (0, 1), "CENTER"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    outer = Table([[sig]], colWidths=[width])
    outer.setStyle(TableStyle([("ALIGN", (0, 0), (0, 0), "RIGHT")]))
    story += [Spacer(1, 10 * mm), KeepTogether([outer])]
    voided = o["status"] == "anulada"

    def on_page(canvas, d):
        canvas.saveState()
        canvas.setFont("Helvetica", 8.5)
        canvas.setFillColor(MUTED)
        canvas.drawRightString(pagesize[0] - 18 * mm, 12 * mm, f"Página {d.page}")
        if voided:
            canvas.setFont("Helvetica-Bold", 64)
            canvas.setFillColor(colors.Color(0.75, 0.1, 0.1, alpha=0.25))
            canvas.translate(pagesize[0] / 2, pagesize[1] / 2)
            canvas.rotate(35)
            canvas.drawCentredString(0, 0, "ANULADA")
        canvas.restoreState()

    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    return buf.getvalue()


def _annotated_jpeg(raw: bytes, annotations: list, max_px=900) -> bytes:
    """Copia de la imagen con las anotaciones dibujadas (el original no se modifica)."""
    from PIL import Image as PILImage, ImageDraw
    im = PILImage.open(io.BytesIO(raw)).convert("RGB")
    im.thumbnail((max_px, max_px))
    if annotations:
        dr = ImageDraw.Draw(im)
        r = max(9, im.width // 45)
        for n, a in enumerate(annotations, 1):
            x, y = a["x"] * im.width, a["y"] * im.height
            dr.ellipse([x - r, y - r, x + r, y + r], fill=(255, 210, 0), outline=(0, 0, 0), width=2)
            dr.text((x - r / 3, y - r / 1.6), str(n), fill=(0, 0, 0))
    out = io.BytesIO()
    im.save(out, "JPEG", quality=85)
    return out.getvalue()


# ---- Estilos del informe de endoscopia (v0.22.0, a pedido del Dr. Lainez) ----------------------------------------------------
REPORT_STYLES = {"clasico": "Clásico (verde, con recuadro de color)", "formal": "Formal (blanco y negro, letra tipo libro)",
                 "moderno": "Moderno (franja de color arriba)"}
# v0.34 (pedido del Dr. Lainez, 16-dic-2026, con dos informes de ejemplo): formato del informe
REPORT_LAYOUTS = {"completo": "Completo (el de siempre, todas las secciones con título)",
                  "tabla": "Tabla (nombre de cada parte a la izquierda y el texto a la derecha; 2 fotos grandes por fila)",
                  "segmentos": "Por segmentos (franja de color con los datos del paciente; títulos de color; 4 fotos por fila)"}


# Paletas de color del informe (v0.31, pedido del Dr. Lainez 8-dic-2026). «accent»: líneas y franja; «title»: títulos de sección;
# «light»/«soft»: fondo del recuadro del paciente (clásico / moderno); «grid»: líneas de la tabla de hallazgos; «sub»: texto claro en la franja.
REPORT_PALETTES = {
    "verde": {"name": "Verde azulado (el de siempre)", "accent": "#0f6e66", "title": "#0f6e66", "light": "#eef4f3", "soft": "#f2f7f6",
              "grid": "#c9d4d3", "sub": "#d7ece9"},
    "verde_naranja": {"name": "Verde azulado con títulos naranja", "accent": "#0f6e66", "title": "#c0561a", "light": "#eef4f3",
                      "soft": "#f2f7f6", "grid": "#c9d4d3", "sub": "#d7ece9"},
    "azul": {"name": "Azul marino", "accent": "#1d4e89", "title": "#1d4e89", "light": "#edf2f9", "soft": "#f1f5fb",
             "grid": "#c7d3e3", "sub": "#d6e2f2"},
    "vino": {"name": "Vino", "accent": "#7a1f3d", "title": "#7a1f3d", "light": "#f8eff2", "soft": "#faf3f5",
             "grid": "#e3cbd3", "sub": "#f2dbe3"},
    "morado": {"name": "Morado", "accent": "#4b3b8f", "title": "#4b3b8f", "light": "#f1eff9", "soft": "#f5f3fb",
               "grid": "#d3cdea", "sub": "#e0dbf3"},
    "grafito": {"name": "Gris grafito", "accent": "#374151", "title": "#374151", "light": "#f1f2f4", "soft": "#f5f6f7",
                "grid": "#d1d5db", "sub": "#e5e7eb"},
}
# v0.32 (pedido 8-dic-2026: «unas 15 mínimo»): más combinaciones. Solo se indican el color principal y el de los títulos; los fondos
# claros se calculan mezclando el principal con blanco (_mix). Todos los títulos tienen contraste ≥ 4.5:1 sobre blanco (ver pruebas).
_MORE = [
    ("azul_naranja", "Azul marino con títulos naranja", "#1d4e89", "#b4501a"),
    ("azul_dorado", "Azul marino y dorado", "#1d4e89", "#8a6200"),
    ("azul_cielo", "Azul cielo", "#0b6a9c", "#0b6a9c"),
    ("turquesa", "Turquesa", "#00737d", "#00737d"),
    ("verde_bosque", "Verde bosque", "#2e6b30", "#2e6b30"),
    ("verde_oliva", "Verde oliva", "#4f5f1c", "#4f5f1c"),
    ("terracota", "Terracota", "#a0462b", "#a0462b"),
    ("rojo_coral", "Rojo coral", "#b23a3a", "#b23a3a"),
    ("cafe", "Café", "#6b4423", "#6b4423"),
    ("fucsia", "Fucsia", "#a3245c", "#a3245c"),
    ("negro_dorado", "Negro y dorado", "#1f2328", "#8a6200"),
    ("grafito_turquesa", "Gris grafito con títulos turquesa", "#374151", "#00737d"),
]


def _mix(hex_color, white_share):
    """Mezcla un color con blanco (0 = el color, 1 = blanco), para los fondos claros de cada paleta."""
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    return "#" + "".join(f"{round(c + (255 - c) * white_share):02x}" for c in (r, g, b))


for _k, _n, _a, _t in _MORE:
    REPORT_PALETTES[_k] = {"name": _n, "accent": _a, "title": _t, "light": _mix(_a, .93), "soft": _mix(_a, .95),
                           "grid": _mix(_a, .75), "sub": _mix(_a, .88)}
_BW = {"accent": "#000000", "title": "#000000", "light": "#ffffff", "soft": "#ffffff", "grid": "#8a8a8a", "sub": "#ffffff"}


def _palette(name):
    raw = REPORT_PALETTES.get(name) or REPORT_PALETTES["verde"]
    return {k: colors.HexColor(v) for k, v in raw.items() if k != "name"}


def _report_styles(style, palette="verde"):
    P = _palette(palette)
    if style == "formal":
        b = dict(fontName="Times-Roman", fontSize=12.5, leading=18.5, textColor=colors.black)
        return {"doctor": ParagraphStyle("f-doc", **{**b, "fontName": "Times-Bold", "fontSize": 18, "leading": 22, "alignment": 1}),
                "sub": ParagraphStyle("f-sub", **{**b, "fontSize": 11, "leading": 14, "alignment": 1}),
                "subr": ParagraphStyle("f-subr", **{**b, "fontSize": 11, "leading": 14, "alignment": 2}),
                "title": ParagraphStyle("f-title", **{**b, "fontName": "Times-Bold", "fontSize": 13, "leading": 16}),
                "body": ParagraphStyle("f-body", **b), "small": ParagraphStyle("f-small", **{**b, "fontSize": 10.5, "leading": 13}),
                "head": ParagraphStyle("f-head", **{**b, "fontName": "Times-Bold", "fontSize": 14, "leading": 18, "alignment": 1}),
                "_pal": {k: colors.HexColor(v) for k, v in _BW.items()}}     # el Formal sigue en blanco y negro
    if style == "moderno":
        white = colors.white
        return {**ST, "doctor": ParagraphStyle("m-doc", **{**_base, "fontName": "Helvetica-Bold", "fontSize": 18, "leading": 22, "textColor": white}),
                "sub": ParagraphStyle("m-sub", **{**_base, "fontSize": 10.5, "leading": 13.5, "textColor": P["sub"]}),
                "sigsub": ST["sub"],
                "title": ParagraphStyle("m-title", **{**_base, "fontName": "Helvetica-Bold", "fontSize": 13, "leading": 16, "textColor": P["title"]}),
                "head": ParagraphStyle("m-head", **{**_base, "fontName": "Helvetica-Bold", "fontSize": 15, "leading": 19, "textColor": P["accent"]}),
                "subr": ParagraphStyle("m-subr", **{**_base, "fontSize": 11, "leading": 14, "textColor": MUTED, "alignment": 2}), "_pal": P}
    return {**ST, "title": ParagraphStyle("c-title", parent=ST["title"], textColor=P["title"]), "_pal": P}


def _logos_only(assets, width):
    """v0.30 (pedido del Dr. Lainez, 7-nov-2026): con logos, el encabezado del informe lleva SOLO los logos (sin el nombre)."""
    logos = _logos(assets)
    if _layout(assets):
        return _letterhead([], assets, width, True)
    if len(logos) > 1:
        return [_logo_row(logos, width, 34 * mm)]
    logo = _img_flowable(logos[0], 70 * mm, 34 * mm)
    logo.hAlign = "CENTER"
    return [logo]


def _report_header(style, X, name, sub, title, date_txt, assets, width):
    """Encabezado del informe según el estilo elegido en Ajustes. Si hay logos, solo los logos (sin nombre ni datos)."""
    if _logos(assets):
        top = _logos_only(assets, width) + [Spacer(1, 4 * mm)]
        if style == "formal":
            t = Table([[Paragraph(_e(title), X["head"])]], colWidths=[width])
            t.setStyle(TableStyle([("LINEABOVE", (0, 0), (-1, 0), 1.5, colors.black), ("LINEBELOW", (0, 0), (-1, 0), 0.6, colors.black),
                                   ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
            return top + [t, Spacer(1, 1 * mm), Paragraph(date_txt, X["subr"])]
        if style == "moderno":
            band = Table([[Paragraph(_e(title), ParagraphStyle("m-doc14", parent=X["doctor"], fontSize=14, leading=17)),
                           Paragraph(date_txt.replace("<br/>", " · "), X["sub"])]],
                         colWidths=[width * 0.68, width * 0.32])
            band.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), X["_pal"]["accent"]), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                                      ("LEFTPADDING", (0, 0), (-1, -1), 10), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                                      ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 8)]))
            return top + [band]
        head = Table([[Paragraph(_e(title), X["title"]), Paragraph(date_txt, X["subr"])]], colWidths=[width * 0.6, width * 0.4])
        head.setStyle(TableStyle([("LINEABOVE", (0, 0), (-1, 0), 1.2, X["_pal"]["accent"]), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                                  ("TOPPADDING", (0, 0), (-1, -1), 6), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
        return top + [head]
    if style == "formal":
        out = []
        logos = _logos(assets)
        if logos and _layout(assets):
            text = [Paragraph(_e(name), X["doctor"])] + ([Paragraph(_e(" · ".join(sub)), X["sub"])] if sub else [])
            t = Table([[Paragraph(_e(title), X["head"])]], colWidths=[width])
            t.setStyle(TableStyle([("LINEABOVE", (0, 0), (-1, 0), 1.5, colors.black), ("LINEBELOW", (0, 0), (-1, 0), 0.6, colors.black),
                                   ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
            return _letterhead(text, assets, width, True) + [Spacer(1, 2 * mm), t, Spacer(1, 1 * mm), Paragraph(date_txt, X["subr"])]
        if len(logos) > 1:
            out += [_logo_row(logos, width, 30 * mm), Spacer(1, 2 * mm)]
        elif logos:
            logo = _img_flowable(logos[0], 55 * mm, 30 * mm)
            logo.hAlign = "CENTER"
            out.append(logo)
        out.append(Paragraph(_e(name), X["doctor"]))
        if sub:
            out.append(Paragraph(_e(" · ".join(sub)), X["sub"]))
        t = Table([[Paragraph(_e(title), X["head"])]], colWidths=[width])
        t.setStyle(TableStyle([("LINEABOVE", (0, 0), (-1, 0), 1.5, colors.black), ("LINEBELOW", (0, 0), (-1, 0), 0.6, colors.black),
                               ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
        return out + [Spacer(1, 2 * mm), t, Spacer(1, 1 * mm), Paragraph(date_txt, X["subr"])]
    if style == "moderno":
        txt = [Paragraph(_e(name), X["doctor"])] + ([Paragraph(_e(" · ".join(sub)), X["sub"])] if sub else [])
        logos = _logos(assets)
        if logos and _layout(assets):
            logos = logos * 2      # con posiciones elegidas: logos en su fila arriba de la franja (no dentro)
        if len(logos) == 1:
            logo = _img_flowable(logos[0], 40 * mm, 26 * mm)
            band = Table([[txt, logo]], colWidths=[width - 46 * mm, 46 * mm])
        else:
            band = Table([[txt]], colWidths=[width])
        band.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), X["_pal"]["accent"]), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                                  ("LEFTPADDING", (0, 0), (-1, -1), 10), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                                  ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
                                  ("ALIGN", (-1, 0), (-1, 0), "RIGHT")]))
        head = Table([[Paragraph(_e(title), X["head"]), Paragraph(date_txt, X["subr"])]], colWidths=[width * 0.65, width * 0.35])
        head.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "BOTTOM"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                                  ("TOPPADDING", (0, 0), (-1, -1), 6)]))
        if _layout(assets):
            top = _letterhead([], assets, width, True) + [Spacer(1, 2 * mm)] if _logos(assets) else []
        else:
            top = [_logo_row(logos, width, 30 * mm), Spacer(1, 2 * mm)] if len(logos) > 1 else []
        return top + [band, Spacer(1, 1 * mm), head]
    story = [Paragraph(_e(name), X["doctor"])]
    if sub:
        story.append(Paragraph(_e(" · ".join(sub)), X["sub"]))
    story = _with_logo(story, assets, width, big=True)
    head = Table([[Paragraph(_e(title), X["title"]), Paragraph(date_txt, X["subr"])]], colWidths=[width * 0.6, width * 0.4])
    head.setStyle(TableStyle([("LINEABOVE", (0, 0), (-1, 0), 1.2, X["_pal"]["accent"]), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                              ("TOPPADDING", (0, 0), (-1, -1), 6), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    return story + [Spacer(1, 2 * mm), head]


def _patient_box_style(style, P):
    pad = [("TOPPADDING", (0, 0), (-1, -1), 3.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5), ("LEFTPADDING", (0, 0), (-1, -1), 8),
           ("TOPPADDING", (0, 0), (-1, 0), 7), ("BOTTOMPADDING", (0, -1), (-1, -1), 7),
           ("VALIGN", (0, 0), (-1, -1), "TOP")]
    if style == "formal":
        return pad + [("BOX", (0, 0), (-1, -1), 0.8, colors.black), ("INNERGRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#8a8a8a")),
                      ("TOPPADDING", (0, 0), (-1, -1), 4.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5)]
    if style == "moderno":
        return pad + [("BACKGROUND", (0, 0), (-1, -1), P["soft"]), ("LINEBEFORE", (0, 0), (0, -1), 4, P["accent"]),
                      ("LEFTPADDING", (0, 0), (0, -1), 11), ("TOPPADDING", (0, 1), (-1, -1), 3.5), ("BOTTOMPADDING", (0, 0), (-1, -2), 3.5)]
    return pad + [("BACKGROUND", (0, 0), (-1, -1), P["light"])]


GAP_TITLE = 1.5 * mm      # v0.31: entre el título de una sección y su texto
GAP_SECTION = 5 * mm      # v0.31: entre secciones del informe (antes 2 mm; «todo sale muy pegado»)


def _report_heading(style, X, text, width):
    """Título de cada sección del informe según el estilo."""
    if style == "formal":
        t = Table([[Paragraph(_e(text.upper()), X["title"])]], colWidths=[width])
        t.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, 0), 0.5, colors.black), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                               ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
        return t
    if style == "moderno":
        t = Table([[Paragraph(_e(text), X["title"])]], colWidths=[width])
        t.setStyle(TableStyle([("LINEBEFORE", (0, 0), (0, 0), 3, X["_pal"]["accent"]), ("LEFTPADDING", (0, 0), (-1, -1), 6),
                               ("TOPPADDING", (0, 0), (-1, -1), 1.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5)]))
        return t
    return Paragraph(_e(text), X["title"])


def procedure_pdf(pr, d, p, s, size, images, scope, addenda, D, assets=None, endo=None, allergies=(), endo2=None, style="clasico",
                  palette="verde", layout="completo") -> bytes:
    if layout in ("tabla", "segmentos"):
        return _procedure_compact(layout, pr, d, p, s, size, images, scope, addenda, D, assets, endo, endo2, palette)
    from reportlab.platypus import Image as RLImage
    style = style if style in REPORT_STYLES else "clasico"
    X = _report_styles(style, palette)
    buf = io.BytesIO()
    pagesize = LETTER if size == "carta" else A4
    title = D.KINDS[pr["kind"]]
    doc = SimpleDocTemplate(buf, pagesize=pagesize, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=14 * mm, bottomMargin=20 * mm,
                            title=f"Informe de {title}", author=(endo or {}).get("name") or s["doctor_display_name"], creator="GastroMed Pro")
    width = pagesize[0] - 32 * mm
    # Encabezado y firma con el ENDOSCOPISTA elegido en el informe (v0.22.0); si es otro médico, sin la firma escaneada del dueño
    endo = endo or {"name": s["doctor_display_name"], "owner": True, "detail": None}
    signer = endo["name"] or s["doctor_display_name"]
    all_assets = assets or {}
    if not endo["owner"]:
        assets = {k: v for k, v in all_assets.items() if k != "firma"}
    sub = [x for x in ([s["specialty"], f"Colegiación: {s['license_number']}" if s["license_number"] else None] if endo["owner"] else [endo.get("detail")])
           + [s["address"], f"Tel.: {s['phones']}" if s["phones"] else None] if x]
    date_txt = f"Fecha: {fmt_birth(pr['performed_on'])}" + ("" if pr["status"] == "finalizado" else "<br/><b>BORRADOR</b>")   # sin folio
    story = _report_header(style, X, signer, sub, f"INFORME DE {title.upper()}", date_txt, assets, width)
    # Datos del paciente (v0.22.0, pedido del Dr. Lainez): DNI, fecha de nacimiento, edad el día del estudio y más
    from datetime import date as _date
    try:
        on = _date.fromisoformat(pr["performed_on"])
    except (TypeError, ValueError):
        on = None
    doc_cell = "<b>Identidad:</b> sin documento" if p["document_type"] in (None, "", "sin_documento") else \
        f"<b>{_e(label('document_type', p['document_type']))}:</b> {_e(p['document_number'] or '—')}"
    alg = ""      # v0.28: el informe de endoscopia ya no muestra alergias (pedido del Dr. Lainez); la receta sí
    cells = [(f"<b>Paciente:</b> {_e(p['first_names'])} {_e(p['last_names'])}", f"<b>Expediente:</b> {_e(p['mrn'])}"),
             (doc_cell, f"<b>Fecha de nacimiento:</b> {_e(fmt_birth(p['birth_date'])) if p['birth_date'] else 'no registrada'}"),
             (f"<b>Edad:</b> {_e(age(p['birth_date'], on))}", f"<b>Sexo:</b> {_e(label('sex', p['sex']))}")]
    care = D.care_text(d)
    extra = [x for x in [f"<b>Atención:</b> {_e(care)}" if care else None,
                         f"<b>Servicio:</b> {_e(d['ward'])}" if d.get("ward") else None,
                         f"<b>Lugar:</b> {_e(d['facility'])}" if d.get("facility") else None,
                         f"<b>Exp. del hospital:</b> {_e(d['facility_record'])}" if d.get("facility_record") else None,
                         f"<b>Teléfono:</b> {_e(p['phone'])}" if p["phone"] else None,
                         f"<b>Procedencia:</b> {_e(p['origin'])}" if p["origin"] else None,
                         f"<b>Médico que refiere:</b> {_e(p['referring_physician'])}" if p["referring_physician"] else None,
                         f"<b>Aseguradora:</b> {_e(p['payer'])}" if p["payer"] else None] if x]
    first_extra = len(cells)
    while extra:
        cells.append((extra.pop(0), extra.pop(0) if extra else ""))
    rows = [[Paragraph(a, X["body"]), Paragraph(b, X["body"])] for a, b in cells]
    # v0.30: debajo de «Atención», el endoscopista (solo el 1), en negrita (pedido del Dr. Lainez, 7-nov-2026)
    endo1 = d.get("endoscopist") or signer
    spans = []
    if endo1:
        at = first_extra + 1 if care else first_extra
        rows.insert(at, [Paragraph(f"<b>Endoscopista: {_e(endo1)}</b>", X["body"]), ""])
        spans.append(("SPAN", (0, at), (1, at)))
    if alg:
        rows.append([Paragraph(f"<b>Alergias:</b> {_e(alg)}", X["body"]), ""])
    pt = Table(rows, colWidths=[width * 0.55, width * 0.45])
    pt.setStyle(TableStyle(_patient_box_style(style, X["_pal"]) + spans + ([("SPAN", (0, len(rows) - 1), (1, len(rows) - 1))] if alg else [])))
    story += [Spacer(1, 5 * mm), pt, Spacer(1, 7 * mm)]

    def H(t):
        return _report_heading(style, X, t, width)

    def sec(t, body):
        if body:
            # el título nunca queda solo al final de una página
            story.append(KeepTogether([H(t), Spacer(1, GAP_TITLE), Paragraph(_e(body).replace("\n", "<br/>"), X["body"])]))
            story.append(Spacer(1, GAP_SECTION))

    sec("Indicación", (D.INDICATION_SHORT.get(pr["indication_category"] or "", "") + ". " if pr["indication_category"] else "") + (d.get("indication") or ""))
    pre = []
    pre.append("Consentimiento informado: " + ("obtenido" if d.get("consent_obtained") else "NO registrado") +
               (f" ({d['consent_version']})" if d.get("consent_version") else ""))
    if d.get("asa"):
        pre.append(f"Clasificación ASA: {d['asa']}")
    if d.get("comorbidities"):
        pre.append(f"Comorbilidades: {d['comorbidities']}")
    if d.get("anticoagulation"):
        pre.append(f"Anticoagulación/antiagregación: {d['anticoagulation']}")
    if d.get("prep_product"):
        pre.append(f"Preparación: {d['prep_product']}" + (f" ({d['prep_regimen']})" if d.get("prep_regimen") else ""))
    sed = D.SEDATION.get(d.get("sedation_type") or "", "No registrada")
    pre.append(f"Sedación: {sed}" + (f" · {d['sedation_agents']}" if d.get("sedation_agents") else "") +
               (f" · administrada por {d['sedation_by']}" if d.get("sedation_by") else ""))
    if d.get("monitoring"):
        pre.append(f"Monitorización: {d['monitoring']}")
    eq = [x for x in [f"Endoscopista{' 1' if d.get('endoscopist_2') else ''}: {d['endoscopist']}" if d.get("endoscopist") else None,
                      f"Endoscopista 2: {d['endoscopist_2']}" if d.get("endoscopist_2") else None,
                      f"Equipo: {scope['name']}" + (f" (serie {scope['serial']})" if scope and scope['serial'] else "") if scope else None,
                      f"Asistentes: {d['assistants']}" if d.get("assistants") else None,
                      f"Horario: {d.get('start_time') or '?'}–{d.get('end_time') or '?'}" if d.get("start_time") else None] if x]
    # Endoscopistas y asistentes en NEGRITA (pedido del Dr. Lainez, 3-nov-2026); el resto del bloque igual
    staff_prefixes = ("Endoscopista", "Asistentes:")
    lines = [f"<b>{_e(x)}</b>" if x.startswith(staff_prefixes) else _e(x) for x in pre + eq]
    story.append(H("Evaluación previa, preparación y sedación"))
    story.append(Spacer(1, GAP_TITLE))
    story.append(Paragraph("<br/>".join(l.replace("\n", "<br/>") for l in lines), X["body"]))
    story.append(Spacer(1, GAP_SECTION))
    ext = dict(D.EXTENT[pr["kind"]]).get(pr["extent"] or "", "")
    tech = [f"{D.EXTENT_LABEL}: {ext[0].lower() + ext[1:] if ext[:1].isupper() and not ext.startswith(('Íleon',)) else ext}" if ext else None,
            ("Estudio completo" if pr["complete"] == 1 else ("Estudio incompleto" + (f": {d['incomplete_reason']}" if d.get("incomplete_reason") else "")))
            if pr["complete"] is not None else None,
            f"Tiempo de retirada: {pr['withdrawal_minutes']:g} min" if pr["withdrawal_minutes"] is not None else None]
    if pr["bbps_right"] is not None:
        tot = (pr["bbps_right"] or 0) + (pr["bbps_transverse"] or 0) + (pr["bbps_left"] or 0)
        tech.append(f"Preparación (escala de Boston): derecho {pr['bbps_right']}, transverso {pr['bbps_transverse']}, izquierdo {pr['bbps_left']} · total {tot}/9")
    sec(D.EXPLORATION_TITLE, "\n".join(x for x in tech if x))
    nar = d.get("narrative") or {}
    if any(nar.values()) or d.get("zline"):
        story.append(H("Descripción de hallazgos"))
        story.append(Spacer(1, GAP_TITLE))
        for key, lab in D.NARRATIVE[pr["kind"]]:
            txt = nar.get(key) or ""
            if key == "ueg" and d.get("zline"):
                txt = (D.zline_text(d) + " " + txt).strip()
            if txt:
                story.append(Paragraph(f"<b>{_e(lab)}:</b> " + _e(txt).replace("\n", "<br/>"), X["body"]))
                story.append(Spacer(1, 2.5 * mm))
        story.append(Spacer(1, GAP_SECTION - 2.5 * mm))
    if d.get("findings"):
        story += [H("Hallazgos detallados" if any(nar.values()) else "Hallazgos"), Spacer(1, GAP_TITLE)]
        rows = [[Paragraph("<b>Segmento</b>", X["small"]), Paragraph("<b>Hallazgo</b>", X["small"]), Paragraph("<b>Clasificación / tamaño</b>", X["small"]),
                 Paragraph("<b>Frasco</b>", X["small"])]]
        for f in d["findings"]:
            cl = []
            if f.get("classification"):
                grp, short, desc = D.CLASS_LOOKUP[f["classification"]]
                cl.append(f"{D.CLASSIFICATIONS[grp][0]} {short}")
            if f.get("prague_c") is not None or f.get("prague_m") is not None:
                cl.append(f"Praga C{f.get('prague_c') or 0:g} M{f.get('prague_m') or 0:g}")
            if f.get("size_mm"):
                cl.append(f"{f['size_mm']:g} mm")
            if f.get("removed"):
                cl.append(f"Resección: {f['removed']}")
            rows.append([Paragraph(_e(f["segment"]), X["small"]),
                         Paragraph(_e(" · ".join(x for x in [f.get("type"), f.get("desc")] if x)), X["body"]),
                         Paragraph(_e(" · ".join(cl)), X["small"]), Paragraph(str(f.get("jar") or ""), X["small"])])
        t = Table(rows, colWidths=[width * 0.2, width * 0.45, width * 0.27, width * 0.08], repeatRows=1)
        t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, X["_pal"]["grid"]), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                               ("BACKGROUND", (0, 0), (-1, 0), X["_pal"]["light"]),
                               ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
        story += [t, Spacer(1, GAP_SECTION)]
    if d.get("marks"):
        from . import anatomy as A
        dr = A.drawing(pr["kind"], d["marks"], width * 0.5)
        if dr:
            legend = [Paragraph(f"<b>{i}.</b> <font color='{A.KINDS_OF_MARK[m['kind']][1]}'>●</font> <b>{_e(m['seg'])}</b> · "
                                f"{_e(A.KINDS_OF_MARK[m['kind']][0])}" + (f": {_e(m['label'])}" if m.get("label") else "")
                                + (f" · frasco {m['jar']}" if m.get("jar") else ""), X["small"]) for i, m in enumerate(d["marks"], 1)]
            t = Table([[dr, legend]], colWidths=[dr.width + 4 * mm, width - dr.width - 4 * mm])
            t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
            story += [KeepTogether([H("Esquema anatómico"), Spacer(1, GAP_TITLE), t]), Spacer(1, GAP_SECTION)]
    if d.get("jars"):
        sec("Muestras enviadas a patología", "\n".join(f"Frasco {j['jar']}: {j['site']}" + (f" — {j['desc']}" if j.get("desc") else "")
                                                      + (f" ({j['pieces']} fragmentos)" if j.get("pieces") else "") for j in d["jars"]))
    sec("Intervenciones", d.get("interventions"))
    sec("Material utilizado", d.get("materials"))
    comps = ", ".join(D.COMPLICATIONS[c] for c in d.get("complications", []))
    sec("Complicaciones", (comps + (f". {d['complication_detail']}" if d.get("complication_detail") else "")) if comps else "Ninguna registrada.")
    if d.get("stents"):
        sec("Prótesis colocadas", "\n".join(f"{x['kind']}" + (f" — {x['desc']}" if x.get("desc") else "") +
                                             (f" · revisión/retiro previsto: {fmt_birth(x['review_due'])}" if x.get("review_due") else "") for x in d["stents"]))
    sec("Conclusión", d.get("conclusion"))
    sec("Recomendaciones", d.get("recommendations"))
    sec("Seguimiento", "\n".join(x for x in [d.get("follow_up") or "", f"Control / vigilancia indicada para: {fmt_birth(pr['surveillance_due'])}"
                                              if pr["surveillance_due"] else ""] if x))
    if images:
        story += [H("Imágenes"), Spacer(1, GAP_TITLE)]
        cells, row = [], []
        cw = (width - 4 * mm) / 3
        for im, raw in images:
            ann = json.loads(im["annotations"] or "[]")
            jpg = _annotated_jpeg(raw, ann)
            from PIL import Image as PILImage
            w, h = PILImage.open(io.BytesIO(jpg)).size
            img = RLImage(io.BytesIO(jpg), width=cw - 2 * mm, height=(cw - 2 * mm) * h / w)
            cap = " · ".join(x for x in [im["location"], im["caption"]] if x)
            if ann:
                cap += (" · " if cap else "") + "; ".join(f"{i}: {a['text']}" for i, a in enumerate(ann, 1) if a.get("text"))
            row.append([img, Paragraph(_e(cap), X["small"])])
            if len(row) == 3:
                cells.append(row)
                row = []
        if row:
            cells.append(row + [""] * (3 - len(row)))
        t = Table(cells, colWidths=[cw] * 3)
        t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 1 * mm),
                               ("BOTTOMPADDING", (0, 0), (-1, -1), 3 * mm)]))
        story += [t, Spacer(1, GAP_SECTION)]
    for a in addenda:
        sec(f"Adenda · {a['full_name']} · {a['created_at'][:10]}", a["text"])
    signed = pr["status"] == "finalizado"
    def sig_block(name, role, own_assets):
        img = _sig_img(own_assets)
        t = Table([[img], [Paragraph(f"<b>{_e(name)}</b><br/><b>{role}</b> · Nombre, firma y sello", X.get("sigsub", X["sub"]))]],
                  colWidths=[78 * mm], rowHeights=[16 * mm if img else 13 * mm, None])
        t.setStyle(TableStyle([("LINEBELOW", (0, 0), (0, 0), 0.8, INK), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
        return t

    if endo2:
        # Dos endoscopistas: dos firmas lado a lado; la firma escaneada solo en la del médico de Ajustes
        a2 = all_assets if endo2["owner"] else {k: v for k, v in all_assets.items() if k != "firma"}
        outer = Table([[sig_block(signer, "Endoscopista 1", assets), sig_block(endo2["name"], "Endoscopista 2", a2)]],
                      colWidths=[width / 2, width / 2])
        outer.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "BOTTOM"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    else:
        outer = Table([[sig_block(signer, "Endoscopista", assets)]], colWidths=[width])
        outer.setStyle(TableStyle([("ALIGN", (0, 0), (0, 0), "RIGHT")]))
    # la firma nunca queda sola en una página: va junto con la última sección del informe
    tail = []
    if len(story) >= 2 and isinstance(story[-1], Spacer):
        tail = story[-2:-1]
        del story[-2:]
        if isinstance(tail[0], KeepTogether):     # sin bloques anidados: ReportLab los pasaba a otra página aunque cupieran
            tail = list(tail[0]._content)
    story.append(KeepTogether(tail + [Spacer(1, 10 * mm), outer]))

    def on_page(canvas, dd):
        canvas.saveState()
        canvas.setFont("Helvetica", 8.5)
        canvas.setFillColor(MUTED)
        canvas.drawRightString(pagesize[0] - 16 * mm, 11 * mm, f"Página {dd.page}")
        if not signed:
            canvas.setFont("Helvetica-Bold", 60)
            canvas.setFillColor(colors.Color(0.6, 0.6, 0.6, alpha=0.2))
            canvas.translate(pagesize[0] / 2, pagesize[1] / 2)
            canvas.rotate(35)
            canvas.drawCentredString(0, 0, "BORRADOR")
        canvas.restoreState()

    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    return buf.getvalue()


def document_pdf(d, p, s, size, assets=None) -> bytes:
    """Documento clínico (incapacidad, constancia, referencia, libre). Texto tal como lo emitió el médico."""
    buf = io.BytesIO()
    pagesize = LETTER if size == "carta" else A4
    doc = SimpleDocTemplate(buf, pagesize=pagesize, leftMargin=22 * mm, rightMargin=22 * mm, topMargin=16 * mm, bottomMargin=22 * mm,
                            title=d["title"], author=s["doctor_display_name"], creator="GastroMed Pro")
    width = pagesize[0] - 44 * mm
    story = [Paragraph(_e(s["doctor_display_name"]), ST["doctor"])]
    sub = [x for x in [s["specialty"], f"Colegiación: {s['license_number']}" if s["license_number"] else None] if x]
    if sub:
        story.append(Paragraph(_e(" · ".join(sub)), ST["sub"]))
    contact = [x for x in [s["address"], f"Tel.: {s['phones']}" if s["phones"] else None] if x]
    if contact:
        story.append(Paragraph(_e(" · ".join(contact)), ST["sub"]))
    story = _with_logo(story, assets, width)
    tz = ZoneInfo(s["timezone"])
    issued = parse_utc(d["issued_at"]).astimezone(tz)
    head = Table([[Paragraph(_e(d["title"]), ST["title"]), Paragraph(f"Fecha: {issued:%d/%m/%Y}", ST["subr"])]],
                 colWidths=[width * 0.65, width * 0.35])
    head.setStyle(TableStyle([("LINEABOVE", (0, 0), (-1, 0), 1.2, ACCENT), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                              ("TOPPADDING", (0, 0), (-1, -1), 6), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    body_style = ParagraphStyle("docbody", **{**_base, "fontSize": 12.5, "leading": 18.5, "alignment": 4})
    story += [Spacer(1, 6 * mm), head, Spacer(1, 10 * mm)]
    for para in d["body"].split("\n\n"):
        story.append(Paragraph(_e(para).replace("\n", "<br/>"), body_style))
        story.append(Spacer(1, 4 * mm))
    sig = Table([[_sig_img(assets)], [Paragraph(f"<b>{_e(s['doctor_display_name'])}</b>" +
                                                (f"<br/>Colegiación {_e(s['license_number'])}" if s["license_number"] else "") +
                                                "<br/>Firma y sello", ST["sub"])]],
                colWidths=[75 * mm], rowHeights=[20 * mm, None])
    sig.setStyle(TableStyle([("LINEBELOW", (0, 0), (0, 0), 0.8, INK), ("ALIGN", (0, 0), (-1, -1), "CENTER"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    outer = Table([[sig]], colWidths=[width])
    outer.setStyle(TableStyle([("ALIGN", (0, 0), (0, 0), "CENTER")]))
    story += [Spacer(1, 16 * mm), KeepTogether([outer])]
    voided = d["status"] == "anulado"

    def on_page(canvas, _d):
        canvas.saveState()
        canvas.setFont("Helvetica", 8.5)
        canvas.setFillColor(MUTED)
        if voided:
            canvas.setFont("Helvetica-Bold", 60)
            canvas.setFillColor(colors.Color(0.7, 0.1, 0.1, alpha=0.25))
            canvas.translate(pagesize[0] / 2, pagesize[1] / 2)
            canvas.rotate(35)
            canvas.drawCentredString(0, 0, "ANULADO")
        canvas.restoreState()

    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    return buf.getvalue()


def jar_labels_pdf(pr, d, p, s, size, kind_label) -> bytes:
    """Etiquetas para frascos de biopsia: una por frasco, en hoja carta/A4 para recortar (2 columnas × 6 filas)."""
    from reportlab.pdfgen import canvas as rl_canvas
    buf = io.BytesIO()
    pagesize = LETTER if size == "carta" else A4
    c = rl_canvas.Canvas(buf, pagesize=pagesize)
    c.setTitle("Etiquetas de frascos")
    c.setAuthor(s["doctor_display_name"])
    margin, cols, rows = 10 * mm, 2, 6
    w = (pagesize[0] - 2 * margin) / cols
    h = (pagesize[1] - 2 * margin) / rows
    jars = d.get("jars") or []
    for i, j in enumerate(jars):
        if i and i % (cols * rows) == 0:
            c.showPage()
        k = i % (cols * rows)
        x = margin + (k % cols) * w
        y = pagesize[1] - margin - (k // cols + 1) * h
        c.setDash(2, 2)
        c.setStrokeColor(MUTED)
        c.rect(x + 1.5 * mm, y + 1.5 * mm, w - 3 * mm, h - 3 * mm)
        c.setDash()
        tx, ty = x + 5 * mm, y + h - 9 * mm
        c.setFillColor(INK)
        c.setFont("Helvetica-Bold", 13)
        c.drawString(tx, ty, f"FRASCO {j['jar']}")
        c.setFont("Helvetica-Bold", 10.5)
        name = f"{p['last_names']}, {p['first_names']}"
        c.drawString(tx, ty - 5.5 * mm, name[:46])
        c.setFont("Helvetica", 9)
        c.drawString(tx, ty - 10 * mm, f"Exp. {p['mrn']}" + (f"   Nac. {fmt_birth(p['birth_date'])}" if p["birth_date"] else ""))
        c.drawString(tx, ty - 14.5 * mm, f"{kind_label} · {fmt_birth(pr['performed_on'])}"[:60])
        c.setFont("Helvetica-Bold", 9.5)
        from reportlab.lib.utils import simpleSplit
        for li, line in enumerate(simpleSplit(f"Sitio: {j['site']}", "Helvetica-Bold", 9.5, w - 10 * mm)[:2]):
            c.drawString(tx, ty - (19.5 + 4 * li) * mm, line)
        c.setFont("Helvetica", 8.5)
        extra = " · ".join(x for x in [f"{j['pieces']} fragmento(s)" if j.get("pieces") else None,
                                       (j.get("desc") or "")[:60] or None] if x)
        if extra:
            c.drawString(tx, y + 6 * mm, extra[:70])
        c.setFillColor(MUTED)
        c.setFont("Helvetica", 7)
        c.drawRightString(x + w - 5 * mm, y + 6 * mm, s["doctor_display_name"][:40])
    if not jars:
        c.setFont("Helvetica", 11)
        c.drawString(20 * mm, pagesize[1] - 30 * mm, "El informe no tiene frascos registrados.")
    c.save()
    return buf.getvalue()


def sheet_pdf(title, body, s, size, assets=None) -> bytes:
    """Hoja de preparación o consentimiento con el encabezado del consultorio."""
    buf = io.BytesIO()
    pagesize = LETTER if size == "carta" else A4
    doc = SimpleDocTemplate(buf, pagesize=pagesize, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=11 * mm, bottomMargin=11 * mm,
                            title=title, author=s["doctor_display_name"], creator="GastroMed Pro")
    width = pagesize[0] - 30 * mm
    story = [Paragraph(_e(s["doctor_display_name"]), ST["doctor"])]
    sub = [x for x in [s["specialty"], s["address"], f"Tel.: {s['phones']}" if s["phones"] else None] if x]
    if sub:
        story.append(Paragraph(_e(" · ".join(sub)), ST["sub"]))
    story = _with_logo(story, assets, width)
    story += [Spacer(1, 3 * mm), Paragraph(_e(title), ST["title"]), Spacer(1, 2 * mm)]
    style = ParagraphStyle("sheet", **{**_base, "fontSize": 12, "leading": 14.6})
    for block in body.split("\n\n"):
        lines = block.split("\n")
        first = lines[0].strip()
        if first and any(c.isalpha() for c in first) and first == first.upper() and len(first) <= 80:   # título de sección
            lines[0] = f"<b>{_e(first)}</b>"
            html = "<br/>".join([lines[0]] + [_e(x) for x in lines[1:]])
        else:
            html = _e(block).replace("\n", "<br/>")
        story.append(Paragraph(html, style))
        story.append(Spacer(1, 1.6 * mm))
    def on_page(canvas, _d):
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(MUTED)
        canvas.restoreState()

    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    return buf.getvalue()


# ---- Hoja de FibroScan (v0.33.0, pedido del Dr. Lainez) ---------------------------------------------------------------------
def _scale_bar(value, lo, hi, zones, ticks, unit, width, P):
    """Barra horizontal con zonas de color, marcas de los puntos de corte y un triángulo en el valor del paciente."""
    from reportlab.graphics.shapes import Drawing, Polygon, Rect, String
    dw = Drawing(width, 46)
    bar_y, bar_h, x0, w = 12, 9, 4, width - 8

    def X(v):
        return x0 + (max(lo, min(hi, v)) - lo) / (hi - lo) * w
    for a, b, col in zones:
        dw.add(Rect(X(a), bar_y, X(b) - X(a), bar_h, fillColor=colors.HexColor(col), strokeColor=None))
    dw.add(Rect(x0, bar_y, w, bar_h, fillColor=None, strokeColor=colors.HexColor("#9aa5ab"), strokeWidth=0.5))
    for t in ticks:
        dw.add(Rect(X(t) - 0.3, bar_y - 2, 0.6, bar_h + 4, fillColor=INK, strokeColor=None))
        dw.add(String(X(t), 2, (f"{t:g}".replace(".", ",")), fontName="Helvetica", fontSize=7.5, fillColor=MUTED, textAnchor="middle"))
    if value is not None:
        vx = X(value)
        dw.add(Polygon([vx - 5, bar_y + bar_h + 10, vx + 5, bar_y + bar_h + 10, vx, bar_y + bar_h + 1], fillColor=P["accent"], strokeColor=None))
        dw.add(String(vx, bar_y + bar_h + 12, f"{value:g}".replace(".", ",") + f" {unit}", fontName="Helvetica-Bold", fontSize=8.5,
                      fillColor=P["accent"], textAnchor="middle"))
    return dw


def fibroscan_pdf(e, d, res, p, s, size, assets=None, previous=()) -> bytes:
    from . import fibroscan as FS
    style = s["report_style"] if s["report_style"] in REPORT_STYLES else "clasico"
    X = _report_styles(style, s["report_palette"])
    P = X["_pal"]
    buf = io.BytesIO()
    pagesize = LETTER if size == "carta" else A4
    doc = SimpleDocTemplate(buf, pagesize=pagesize, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=14 * mm, bottomMargin=20 * mm,
                            title="Elastografía hepática (FibroScan)", author=s["doctor_display_name"], creator="GastroMed Pro")
    width = pagesize[0] - 32 * mm
    sub = [x for x in [s["specialty"], f"Colegiación: {s['license_number']}" if s["license_number"] else None, s["address"],
                       f"Tel.: {s['phones']}" if s["phones"] else None] if x]
    voided = e["status"] == "anulado"
    story = _report_header(style, X, s["doctor_display_name"], sub, "ELASTOGRAFÍA HEPÁTICA DE TRANSICIÓN (FIBROSCAN)",
                           f"Fecha: {fmt_birth(d['performed_on'])}", assets, width)
    from datetime import date as _date
    on = _date.fromisoformat(d["performed_on"])
    doc_cell = "<b>Identidad:</b> sin documento" if p["document_type"] in (None, "", "sin_documento") else \
        f"<b>{_e(label('document_type', p['document_type']))}:</b> {_e(p['document_number'] or '—')}"
    cells = [(f"<b>Paciente:</b> {_e(p['first_names'])} {_e(p['last_names'])}", f"<b>Expediente:</b> {_e(p['mrn'])}"),
             (doc_cell, f"<b>Edad:</b> {_e(age(p['birth_date'], on))} · <b>Sexo:</b> {_e(label('sex', p['sex']))}"),
             (f"<b>Etiología:</b> {_e(FS.ETIOLOGIES.get(d['etiology'], '—'))}", f"<b>Sonda:</b> {_e(d['probe'])} · <b>Ayuno ≥2 h:</b> "
              + {True: "sí", False: "no", None: "—"}[d.get("fasting")])]
    if d.get("indication") or d.get("operator"):
        cells.append((f"<b>Indicación:</b> {_e(d['indication'])}" if d.get("indication") else "",
                      f"<b>Realizó:</b> {_e(d['operator'])}" if d.get("operator") else ""))
    pt = Table([[Paragraph(a, X["body"]), Paragraph(b, X["body"])] for a, b in cells], colWidths=[width * 0.55, width * 0.45])
    pt.setStyle(TableStyle(_patient_box_style(style, P)))
    story += [Spacer(1, 5 * mm), pt, Spacer(1, 6 * mm)]

    def H(t):
        return _report_heading(style, X, t, width)

    def n(x, dec=1):
        return "—" if x is None else (f"{x:.{dec}f}".replace(".", ",") if dec else str(int(round(x))))
    # ---- resultados -------------------------------------------------------------------------------------------------------------
    rows = [["Parámetro", "Resultado", "Referencia"],
            ["Rigidez hepática (mediana)", f"{n(d['lsm'])} kPa", "MASLD: <8 bajo · 8–12 intermedio · ≥12 alto. Baveno VII: <10 · 10–15 · ≥15"],
            ["IQR", f"{n(d.get('iqr'))} kPa" if d.get("iqr") is not None else "—", ""],
            ["IQR / mediana", f"{res['iqr_ratio']} %" if res.get("iqr_ratio") is not None else "—", "≤30 % confiable"],
            ["Mediciones válidas", n(d.get("valid"), 0), "10"],
            ["Tasa de éxito", f"{n(d.get('success'), 0)} %" if d.get("success") else "—", ""],
            ["CAP (mediana)", f"{n(d.get('cap'), 0)} dB/m" if d.get("cap") is not None else "—", "S1 ≥248 · S2 ≥268 · S3 ≥280"],
            ["IQR del CAP", f"{n(d.get('cap_iqr'), 0)} dB/m" if d.get("cap_iqr") is not None else "—", ""],
            ["Plaquetas", (f"{int(round(d['plt'] * 1000)):,}".replace(",", " ") + " /mm3") if d.get("plt") is not None else "—",
             "Baveno VII: 150 000 / 110 000"],
            ["IMC", f"{n(d.get('bmi'))} kg/m²" if d.get("bmi") is not None else "—", ""],
            ["FIB-4", n(d.get("fib4"), 2).replace(".", ",") if d.get("fib4") is not None else "—", "<1,3 bajo (<2,0 si ≥65 años) · >2,67 alto"]]
    rows = [rows[0]] + [r for r in rows[1:] if r[1] != "—"]
    t = Table([[Paragraph(f"<b>{c}</b>" if i == 0 else _e(c), X["body"] if j < 2 else X["small"]) for j, c in enumerate(r)]
               for i, r in enumerate(rows)], colWidths=[width * 0.3, width * 0.2, width * 0.5])
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, P["grid"]), ("BACKGROUND", (0, 0), (-1, 0), P["light"]),
                           ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
    story += [KeepTogether([H("Resultados del equipo"), Spacer(1, GAP_TITLE), t]), Spacer(1, GAP_SECTION)]
    concl = Table([[Paragraph(_e(e["conclusion"]).replace("\n", "<br/>"), X["body"])]], colWidths=[width])
    concl.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 1, P["accent"]), ("BACKGROUND", (0, 0), (-1, -1), P["soft"]),
                               ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                               ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 7)]))
    story += [KeepTogether([H("Conclusión"), Spacer(1, GAP_TITLE), concl]), Spacer(1, GAP_SECTION)]
    # ---- barras --------------------------------------------------------------------------------------------------------------------
    verde, amarillo, naranja, rojo = "#cfe9d4", "#fbeab0", "#f6c995", "#efa7a0"
    lsm_zones = [(2.5, 8, verde), (8, 12, amarillo), (12, 15, naranja), (15, 25, "#f2b38f"), (25, 40, rojo)]
    bars = [Paragraph("<b>Rigidez hepática (kPa)</b>", X["small"]),
            _scale_bar(min(d["lsm"], 40), 2.5, 40, lsm_zones, (8, 10, 12, 15, 20, 25), "kPa", width, P)]
    if d["lsm"] > 40:
        bars.append(Paragraph(f"Valor real {n(d['lsm'])} kPa (la escala se muestra hasta 40).", X["small"]))
    if d.get("cap") is not None:
        bars += [Spacer(1, 2 * mm), Paragraph("<b>CAP – esteatosis (dB/m)</b>", X["small"]),
                 _scale_bar(d["cap"], 150, 400, [(150, 248, verde), (248, 268, amarillo), (268, 280, naranja), (280, 400, rojo)],
                            (248, 268, 280), "dB/m", width, P)]
    story += [KeepTogether([H("Escalas"), Spacer(1, GAP_TITLE)] + bars), Spacer(1, GAP_SECTION)]
    # ---- interpretación ------------------------------------------------------------------------------------------------------------
    used = []

    def ref(src):
        if src not in used:
            used.append(src)
        return used.index(src) + 1
    for title, key in (("Calidad del estudio", "quality"), ("Precauciones", "cautions"), ("Fibrosis (rigidez hepática)", "fibrosis"),
                       ("Hipertensión portal (Baveno VII)", "portal"), ("Esteatosis (CAP)", "steatosis")):
        items = res.get(key) or []
        if items:
            paras = [Paragraph(f"• {_e(txt)} <font size='9' color='#5b6b77'>[{ref(src)}]</font>", X["body"]) for txt, src in items]
            story += [KeepTogether([H(title), Spacer(1, GAP_TITLE)] + paras[:2]), *paras[2:], Spacer(1, GAP_SECTION)]
    # ---- evolución -----------------------------------------------------------------------------------------------------------------
    if previous:
        ev = [["Fecha", "Rigidez", "CAP"]] + [[fmt_birth(dt), f"{n(pd.get('lsm'))} kPa", f"{n(pd.get('cap'), 0)} dB/m" if pd.get("cap") else "—"]
                                              for dt, pd in previous] + [[fmt_birth(d["performed_on"]) + " (este estudio)", f"{n(d['lsm'])} kPa",
                                                                         f"{n(d.get('cap'), 0)} dB/m" if d.get("cap") else "—"]]
        te = Table([[Paragraph(f"<b>{c}</b>" if i == 0 else _e(c), X["body"]) for c in r] for i, r in enumerate(ev)],
                   colWidths=[width * 0.4, width * 0.3, width * 0.3])
        te.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, P["grid"]), ("BACKGROUND", (0, 0), (-1, 0), P["light"])]))
        story += [KeepTogether([H("Estudios anteriores"), Spacer(1, GAP_TITLE), te]), Spacer(1, GAP_SECTION)]
    # ---- firma (junto con la última sección; sin bloques anidados) ------------------------------------------------------------------
    img = _sig_img(assets)
    sig = Table([[img], [Paragraph(f"<b>{_e(s['doctor_display_name'])}</b>" + (f"<br/>Colegiación {_e(s['license_number'])}" if s["license_number"]
                                                                                 else "") + "<br/>Nombre, firma y sello", X.get("sigsub", X["sub"]))]],
                colWidths=[78 * mm], rowHeights=[16 * mm if img else 13 * mm, None])
    sig.setStyle(TableStyle([("LINEBELOW", (0, 0), (0, 0), 0.8, INK), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    outer = Table([[sig]], colWidths=[width])
    outer.setStyle(TableStyle([("ALIGN", (0, 0), (0, 0), "RIGHT")]))
    tail = []
    while story and isinstance(story[-1], Spacer):
        story.pop()
    last = []
    while story and not isinstance(story[-1], KeepTogether):
        last.insert(0, story.pop())
    if story:
        last = list(story.pop()._content) + last
    story += [KeepTogether(last + [Spacer(1, 10 * mm), outer]), Spacer(1, GAP_SECTION)]
    refs = [Paragraph(f"[{i}] {_e(FS.SOURCES[src])}", X["small"]) for i, src in enumerate(used, 1)]
    note = Paragraph("La interpretación aplica los puntos de corte de las guías citadas; no reemplaza el juicio clínico ni la biopsia cuando "
                     "está indicada. Conclusión revisada y emitida por el médico.", X["small"])
    story += [KeepTogether([Paragraph("<b>Referencias</b>", X["small"])] + refs + [Spacer(1, 2 * mm), note])]

    def on_page(canvas, dd):
        canvas.saveState()
        canvas.setFont("Helvetica", 8.5)
        canvas.setFillColor(MUTED)
        canvas.drawRightString(pagesize[0] - 16 * mm, 11 * mm, f"Página {dd.page}")
        if voided:
            canvas.setFont("Helvetica-Bold", 60)
            canvas.setFillColor(colors.Color(0.75, 0.1, 0.1, alpha=0.2))
            canvas.translate(pagesize[0] / 2, pagesize[1] / 2)
            canvas.rotate(35)
            canvas.drawCentredString(0, 0, "ANULADO")
        canvas.restoreState()

    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    return buf.getvalue()



# ---- Formatos «Tabla» y «Por segmentos» del informe de endoscopia (v0.34.0) ----------------------------------------------------
def _numbered(text):
    """Conclusión en lista numerada: una línea por diagnóstico (quita números o viñetas que ya traiga)."""
    lines = [re.sub(r"^\s*(?:\d+\s*[.)-]|[-•*·])\s*", "", x).strip() for x in (text or "").splitlines()]
    return [x for x in lines if x]


def _image_grid(images, width, cols, cap_style, upper=False):
    from reportlab.platypus import Image as RLImage
    from PIL import Image as PILImage
    cw = width / cols
    cells, row = [], []
    for im, raw in images:
        ann = json.loads(im["annotations"] or "[]")
        jpg = _annotated_jpeg(raw, ann)
        w, h = PILImage.open(io.BytesIO(jpg)).size
        box_w = min(cw - 4 * mm, 62 * mm if cols <= 2 else cw - 4 * mm)        # como en los informes de ejemplo: fotos de ~6 cm
        box_h = 52 * mm if cols == 2 else (44 * mm if cols == 1 else 40 * mm)
        sc = min(box_w / w, box_h / h)
        img = RLImage(io.BytesIO(jpg), width=w * sc, height=h * sc)
        cap = " · ".join(x for x in [im["location"], im["caption"]] if x)
        if ann:
            cap += (" · " if cap else "") + "; ".join(f"{i}: {a['text']}" for i, a in enumerate(ann, 1) if a.get("text"))
        row.append([img, Paragraph(_e(cap.upper() if upper else cap), cap_style)])
        if len(row) == cols:
            cells.append(row)
            row = []
    if row:
        cells.append(row + [""] * (cols - len(row)))
    t = Table(cells, colWidths=[cw] * cols)
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                           ("LEFTPADDING", (0, 0), (-1, -1), 2 * mm), ("RIGHTPADDING", (0, 0), (-1, -1), 2 * mm),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 3 * mm)]))
    return t


class _SideBox(Flowable):
    """Envuelve una tabla para usarla como «imagen» en ImageAndFlowables (texto a la izquierda, columna a la derecha)."""

    def __init__(self, inner):
        super().__init__()
        self.inner = inner

    def wrap(self, aW, aH):
        self.width, self.height = self.inner.wrap(aW, aH)
        return self.width, self.height

    def _restrictSize(self, aW, aH):
        return self.wrap(aW, aH)

    def _unRestrictSize(self):
        pass

    def draw(self):
        self.inner.drawOn(self.canv, 0, 0)


def _procedure_compact(layout, pr, d, p, s, size, images, scope, addenda, D, assets, endo, endo2, palette):
    from datetime import date as _date
    X = _report_styles("clasico", palette)
    P = X["_pal"]
    buf = io.BytesIO()
    pagesize = LETTER if size == "carta" else A4
    title = D.KINDS[pr["kind"]]
    doc = SimpleDocTemplate(buf, pagesize=pagesize, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=12 * mm, bottomMargin=18 * mm,
                            title=f"Informe de {title}", author=(endo or {}).get("name") or s["doctor_display_name"], creator="GastroMed Pro")
    width = pagesize[0] - 32 * mm
    endo = endo or {"name": s["doctor_display_name"], "owner": True, "detail": None}
    signer = endo["name"] or s["doctor_display_name"]
    all_assets = assets or {}
    if not endo["owner"]:
        assets = {k: v for k, v in all_assets.items() if k != "firma"}
    sub = [x for x in ([s["specialty"], f"Colegiación: {s['license_number']}" if s["license_number"] else None] if endo["owner"] else [endo.get("detail")])
           + [s["address"], f"Tel.: {s['phones']}" if s["phones"] else None] if x]
    draft = pr["status"] != "finalizado"
    try:
        on = _date.fromisoformat(pr["performed_on"])
    except (TypeError, ValueError):
        on = None
    body = ParagraphStyle("cp-body", parent=X["body"], fontSize=11.5, leading=16)
    lab = ParagraphStyle("cp-lab", parent=body, fontName="Helvetica-Bold", textColor=P["title"])
    small = X["small"]
    head_color = P["title"].hexval().replace("0x", "#")

    # ---- datos comunes ------------------------------------------------------------------------------------------------------------
    doc_txt = "sin documento" if p["document_type"] in (None, "", "sin_documento") else \
        f"{label('document_type', p['document_type'])} {p['document_number'] or '—'}"
    care = D.care_text(d)
    ind_short = D.INDICATION_SHORT.get(pr["indication_category"] or "", "")
    sed = D.SEDATION.get(d.get("sedation_type") or "", "")
    sed_txt = "; ".join(x for x in [
        ("Sedación: " + sed + (f" ({d['sedation_agents']})" if d.get("sedation_agents") else "")) if sed else
        (f"Sedación: {d['sedation_agents']}" if d.get("sedation_agents") else None),
        f"ASA {d['asa']}" if d.get("asa") else None,
        ("Consentimiento informado obtenido" if d.get("consent_obtained") else "Consentimiento NO registrado"),
        (f"Preparación: {d['prep_product']}" + (f" ({d['prep_regimen']})" if d.get("prep_regimen") else "")) if d.get("prep_product") else None,
        f"Anticoagulación: {d['anticoagulation']}" if d.get("anticoagulation") else None] if x)
    endo1 = d.get("endoscopist") or signer
    staff = [f"<b>Endoscopista{' 1' if d.get('endoscopist_2') else ''}: {_e(endo1)}</b>",
             f"<b>Endoscopista 2: {_e(d['endoscopist_2'])}</b>" if d.get("endoscopist_2") else None,
             f"<b>Asistentes: {_e(d['assistants'])}</b>" if d.get("assistants") else None,
             f"Equipo: {_e(scope['name'])}" + (f" (serie {_e(scope['serial'])})" if scope and scope["serial"] else "") if scope else None]
    staff = [x for x in staff if x]
    ext = dict(D.EXTENT[pr["kind"]]).get(pr["extent"] or "", "")
    alcance = "; ".join(x for x in [
        f"{D.EXTENT_LABEL}: {ext[0].lower() + ext[1:] if ext[:1].isupper() and not ext.startswith(('Íleon',)) else ext}" if ext else None,
        ("estudio completo" if pr["complete"] == 1 else ("estudio incompleto" + (f": {d['incomplete_reason']}" if d.get("incomplete_reason") else "")))
        if pr["complete"] is not None else None,
        f"tiempo de retirada {pr['withdrawal_minutes']:g} min" if pr["withdrawal_minutes"] is not None else None,
        (f"Boston {(pr['bbps_right'] or 0) + (pr['bbps_transverse'] or 0) + (pr['bbps_left'] or 0)}/9 "
         f"(D {pr['bbps_right']}, T {pr['bbps_transverse']}, I {pr['bbps_left']})") if pr["bbps_right"] is not None else None] if x)
    nar = d.get("narrative") or {}
    segs = []
    for key, name in D.NARRATIVE[pr["kind"]]:
        txt = nar.get(key) or ""
        if key == "ueg" and d.get("zline"):
            txt = (D.zline_text(d) + " " + txt).strip()
        if txt:
            segs.append((name, txt))
    dx = _numbered(d.get("conclusion"))
    jars = d.get("jars") or []
    comps = ", ".join(D.COMPLICATIONS[c] for c in d.get("complications", []))
    comp_txt = (comps + (f". {d['complication_detail']}" if d.get("complication_detail") else "")) if comps else ""
    follow = "\n".join(x for x in [d.get("follow_up") or "", f"Control / vigilancia: {fmt_birth(pr['surveillance_due'])}"
                                    if pr["surveillance_due"] else ""] if x)

    def para(txt, st=body):
        return Paragraph(_e(txt).replace("\n", "<br/>"), st)

    story = _report_header("clasico", X, signer, sub, f"INFORME DE {title.upper()}",
                           f"Fecha: {fmt_birth(pr['performed_on'])}" + ("<br/><b>BORRADOR</b>" if draft else ""), assets, width)
    if layout == "tabla":
        # ---- DATOS DEL PACIENTE (etiqueta: valor, dos columnas) -------------------------------------------------------------------
        pdata = [("Nombre y apellido", f"{p['first_names']} {p['last_names']}", "Edad", age(p["birth_date"], on)),
                 ("Documento", doc_txt, "Sexo", label("sex", p["sex"])),
                 ("Expediente", p["mrn"], "Nacimiento", fmt_birth(p["birth_date"]) if p["birth_date"] else "—")]
        extra = [(k, v) for k, v in [("Atención", care), ("Servicio", d.get("ward")), ("Lugar", d.get("facility")),
                                      ("Exp. del hospital", d.get("facility_record")), ("Médico que refiere", p["referring_physician"]),
                                      ("Aseguradora", p["payer"])] if v]
        while extra:
            a = extra.pop(0)
            b = extra.pop(0) if extra else ("", "")
            pdata.append((a[0], a[1], b[0], b[1]))
        rows = [[Paragraph(f"<b>{_e(a)}</b>", body) if a else "", para(b or ""), Paragraph(f"<b>{_e(c)}</b>", body) if c else "", para(dd or "")]
                for a, b, c, dd in pdata]
        pt = Table(rows, colWidths=[width * 0.22, width * 0.4, width * 0.16, width * 0.22])
        pt.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                                ("TOPPADDING", (0, 0), (-1, -1), 1.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5)]))
        story += [Spacer(1, 4 * mm), Paragraph(f"<u><b>DATOS DEL PACIENTE</b></u>", lab), Spacer(1, 1.5 * mm), pt, Spacer(1, 2 * mm),
                  Paragraph(f"<b>Endoscopista: {_e(endo1)}</b>", body), Spacer(1, 3 * mm)]
        line = Table([[""]], colWidths=[width], rowHeights=[1])
        line.setStyle(TableStyle([("LINEABOVE", (0, 0), (-1, 0), 0.8, P["accent"])]))
        story.append(line)
        # ---- etiqueta a la izquierda, texto a la derecha -------------------------------------------------------------------------
        items = [("Motivo de consulta", d.get("indication")), ("Tipo de estudio", ind_short), ("Sedación y preparación", sed_txt),
                 ("Personal y equipo", "\x00" + "<br/>".join(staff) if staff else ""), ("Alcance de la exploración", alcance)]
        items += [(name, txt) for name, txt in segs]
        if jars:
            items.append(("Biopsias", "\n".join(f"Frasco {j['jar']}: {j['site']}" + (f" — {j['desc']}" if j.get("desc") else "")
                                                + (f" ({j['pieces']} fragmentos)" if j.get("pieces") else "") for j in jars)))
        items += [("Intervenciones", d.get("interventions")), ("Material", d.get("materials")), ("Complicaciones", comp_txt)]
        if dx:
            items.append(("Conclusión", "\x00" + "<br/>".join(f"<b>{i}. {_e(x.upper())}</b>" for i, x in enumerate(dx, 1))))
        items += [("Recomendaciones", d.get("recommendations")), ("Seguimiento", follow)]
        rows = []
        for name, txt in items:
            if not txt:
                continue
            val = Paragraph(txt[1:], body) if txt.startswith("\x00") else para(txt)
            rows.append([Paragraph(f"<u>{_e(name)}</u>:", lab), val])
        t = Table(rows, colWidths=[width * 0.3, width * 0.7])
        t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                               ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
        story += [Spacer(1, 3 * mm), t, Spacer(1, 4 * mm)]
        cols, cap_st, upper = 2, ParagraphStyle("cp-cap", parent=small, alignment=1), False
    else:
        # ---- franja de color con los datos del paciente ------------------------------------------------------------------------------
        def kv(k, v):
            return f"<b>{_e(k)}:</b> {_e(v)}" if v else ""
        band = [[Paragraph(f"<b>Paciente:</b> <b>{_e(p['last_names'].upper())}, {_e(p['first_names'].upper())}</b>", body),
                 Paragraph(kv("Edad", age(p["birth_date"], on)), body), Paragraph(kv("Sexo", label("sex", p["sex"])), body)],
                [Paragraph(kv("Documento", doc_txt), body), Paragraph(kv("Expediente", p["mrn"]), body), ""],
                [Paragraph(kv("Premedicación / sedación", sed_txt), body), "", ""],
                [Paragraph(kv("Motivo", (d.get("indication") or "").upper()) or kv("Tipo de estudio", ind_short), body), "", ""],
                [Paragraph(kv("Equipo", scope["name"] if scope else ""), body), Paragraph(
                    f"<b>Asistente{'s' if ',' in (d.get('assistants') or '') else ''}: {_e(d['assistants'])}</b>" if d.get("assistants") else "",
                    body), ""],
                [Paragraph(kv("Fecha", fmt_birth(pr["performed_on"])), body), Paragraph(kv("Atención", care), body), ""],
                [Paragraph(f"<b>Endoscopista{' 1' if d.get('endoscopist_2') else ''}: {_e(endo1)}</b>"
                           + (f" · <b>Endoscopista 2: {_e(d['endoscopist_2'])}</b>" if d.get("endoscopist_2") else ""), body), "", ""]]
        band = [r for r in band if any(getattr(c, "text", c) for c in r)]
        spans = []
        for i, r in enumerate(band):
            if r[1] == "" and r[2] == "":
                spans.append(("SPAN", (0, i), (2, i)))
            elif r[2] == "":
                spans.append(("SPAN", (1, i), (2, i)))
        bt = Table(band, colWidths=[width * 0.52, width * 0.26, width * 0.22])
        bt.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), P["light"]), ("LINEABOVE", (0, 0), (-1, 0), 1.2, P["accent"]),
                                ("LINEBELOW", (0, -1), (-1, -1), 1.2, P["accent"]), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                                ("TOPPADDING", (0, 0), (-1, -1), 2.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
                                ("LEFTPADDING", (0, 0), (-1, -1), 6)] + spans))
        story += [Spacer(1, 4 * mm), bt, Spacer(1, 5 * mm)]
        segh = ParagraphStyle("cp-seg", parent=body, fontName="Helvetica-Bold", fontSize=12.5, textColor=P["title"])
        bullet = ParagraphStyle("cp-bul", parent=body, leftIndent=14, bulletIndent=4)
        if alcance:
            story += [Paragraph(f"<font color='{head_color}'><b>ALCANCE:</b></font> " + _e(alcance), body), Spacer(1, 2.5 * mm)]
        left = []
        for name, txt in segs:
            lines = [x.strip() for x in txt.splitlines() if x.strip()]
            left.append(Paragraph(f"<font color='{head_color}'><b>{_e(name.upper())}:</b></font> " + _e(lines[0]), body))
            left += [Paragraph(_e(x.lstrip("•-* ")), bullet, bulletText="•") for x in lines[1:]]
            left.append(Spacer(1, 2.5 * mm))
        if dx:
            left += [Spacer(1, 2 * mm), Paragraph("IMPRESIÓN DIAGNÓSTICA:", segh), Spacer(1, 1.5 * mm)]
            left += [Paragraph(f"<b>{_e(x.upper())}</b>", bullet, bulletText=f"{i}.") for i, x in enumerate(dx, 1)]
            left.append(Spacer(1, 4 * mm))
        # v0.34: a la derecha, el dibujo del órgano (estómago / colon / vía biliar) y debajo la primera foto, como en su ejemplo
        from . import organ_art
        from reportlab.platypus.flowables import ImageAndFlowables
        col_w = 50 * mm
        art = organ_art.drawing(pr["kind"], col_w - 6 * mm, P)
        side = [[art]] if art else []
        if images:
            first, images = images[0], images[1:]
            side += [[_image_grid([first], col_w, 1, ParagraphStyle("cp-cap1", parent=small, alignment=1, fontName="Helvetica-Oblique"),
                                  True)]]
        if side and left:
            st = Table(side, colWidths=[col_w])
            st.setStyle(TableStyle([("ALIGN", (0, 0), (-1, -1), "CENTER"), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                                    ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3 * mm)]))
            story.append(ImageAndFlowables(_SideBox(st), left, imageSide="right", imageLeftPadding=4 * mm))
            story.append(Spacer(1, 3 * mm))
        else:
            story += left
        if jars:
            sites = ", ".join(dict.fromkeys(j["site"] for j in jars if j.get("site")))
            story += [Paragraph(f"<b>BIOPSIA:</b> SÍ &nbsp;&nbsp;&nbsp; <b>LUGAR:</b> {_e(sites.upper())} &nbsp;&nbsp;&nbsp; "
                                f"<b>FRASCOS:</b> {len(jars)}", body), Spacer(1, 3 * mm)]
        else:
            story += [Paragraph("<b>BIOPSIA:</b> NO", body), Spacer(1, 3 * mm)]
        for name, txt in (("Intervenciones", d.get("interventions")), ("Material", d.get("materials")), ("Complicaciones", comp_txt),
                          ("Recomendaciones", d.get("recommendations")), ("Seguimiento", follow)):
            if txt:
                story += [KeepTogether([Paragraph(f"<font color='{head_color}'><b>{name.upper()}:</b></font> " + _e(txt).replace("\n", "<br/>"), body)]),
                          Spacer(1, 2.5 * mm)]
        cols, cap_st, upper = 4, ParagraphStyle("cp-cap4", parent=small, alignment=1, fontName="Helvetica-Oblique"), True

    # ---- hallazgos detallados, esquema, fotos ---------------------------------------------------------------------------------------
    if d.get("findings"):
        frows = [[Paragraph(f"<b>{h}</b>", small) for h in ("Segmento", "Hallazgo", "Clasificación / tamaño", "Frasco")]]
        for f in d["findings"]:
            cl = []
            if f.get("classification"):
                grp, short, _desc = D.CLASS_LOOKUP[f["classification"]]
                cl.append(f"{D.CLASSIFICATIONS[grp][0]} {short}")
            if f.get("prague_c") is not None or f.get("prague_m") is not None:
                cl.append(f"Praga C{f.get('prague_c') or 0:g} M{f.get('prague_m') or 0:g}")
            if f.get("size_mm"):
                cl.append(f"{f['size_mm']:g} mm")
            if f.get("removed"):
                cl.append(f"Resección: {f['removed']}")
            frows.append([Paragraph(_e(f["segment"]), small), Paragraph(_e(" · ".join(x for x in [f.get("type"), f.get("desc")] if x)), small),
                          Paragraph(_e(" · ".join(cl)), small), Paragraph(str(f.get("jar") or ""), small)])
        ft = Table(frows, colWidths=[width * 0.2, width * 0.45, width * 0.27, width * 0.08], repeatRows=1)
        ft.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, P["grid"]), ("BACKGROUND", (0, 0), (-1, 0), P["light"]),
                                ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        story += [Paragraph("<b>Hallazgos detallados</b>", lab), Spacer(1, 1.5 * mm), ft, Spacer(1, 4 * mm)]
    if d.get("marks"):
        from . import anatomy as A
        dr = A.drawing(pr["kind"], d["marks"], width * 0.45)
        if dr:
            legend = [Paragraph(f"<b>{i}.</b> <font color='{A.KINDS_OF_MARK[m['kind']][1]}'>●</font> <b>{_e(m['seg'])}</b> · "
                                f"{_e(A.KINDS_OF_MARK[m['kind']][0])}" + (f": {_e(m['label'])}" if m.get("label") else "")
                                + (f" · frasco {m['jar']}" if m.get("jar") else ""), small) for i, m in enumerate(d["marks"], 1)]
            at = Table([[dr, legend]], colWidths=[dr.width + 4 * mm, width - dr.width - 4 * mm])
            at.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
            story += [KeepTogether([Paragraph("<b>Esquema anatómico</b>", lab), Spacer(1, 1.5 * mm), at]), Spacer(1, 4 * mm)]
    if images:
        story += [_image_grid(images, width, cols, cap_st, upper), Spacer(1, 2 * mm)]
    for a in addenda:
        story += [KeepTogether([Paragraph(f"<b>Adenda · {_e(a['full_name'])} · {_e(a['created_at'][:10])}</b>", lab),
                                para(a["text"])]), Spacer(1, 3 * mm)]

    # ---- firma(s) al final ---------------------------------------------------------------------------------------------------------
    def sig_block(name, role, own_assets):
        img = _sig_img(own_assets)
        sb = Table([[img], [Paragraph(f"<b>{_e(name)}</b><br/><b>{role}</b> · Nombre, firma y sello", X.get("sigsub", X["sub"]))]],
                   colWidths=[78 * mm], rowHeights=[16 * mm if img else 13 * mm, None])
        sb.setStyle(TableStyle([("LINEBELOW", (0, 0), (0, 0), 0.8, INK), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
        return sb
    if endo2:
        a2 = all_assets if endo2["owner"] else {k: v for k, v in all_assets.items() if k != "firma"}
        outer = Table([[sig_block(signer, "Endoscopista 1", assets), sig_block(endo2["name"], "Endoscopista 2", a2)]], colWidths=[width / 2, width / 2])
        outer.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "BOTTOM"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    else:
        outer = Table([[sig_block(signer, "Endoscopista", assets)]], colWidths=[width])
        outer.setStyle(TableStyle([("ALIGN", (0, 0), (0, 0), "RIGHT")]))
    while story and isinstance(story[-1], Spacer):
        story.pop()
    last = story.pop()
    last = list(last._content) if isinstance(last, KeepTogether) else [last]
    story.append(KeepTogether(last + [Spacer(1, 10 * mm), outer]))

    def on_page(canvas, dd):
        canvas.saveState()
        canvas.setFont("Helvetica", 8.5)
        canvas.setFillColor(MUTED)
        canvas.drawRightString(pagesize[0] - 16 * mm, 10 * mm, f"Página {dd.page}")
        if draft:
            canvas.setFont("Helvetica-Bold", 60)
            canvas.setFillColor(colors.Color(0.6, 0.6, 0.6, alpha=0.2))
            canvas.translate(pagesize[0] / 2, pagesize[1] / 2)
            canvas.rotate(35)
            canvas.drawCentredString(0, 0, "BORRADOR")
        canvas.restoreState()

    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    return buf.getvalue()
