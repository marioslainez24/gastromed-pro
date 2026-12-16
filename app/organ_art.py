"""Dibujos de órganos para el informe «Por segmentos» (v0.34.0, pedido del Dr. Lainez, 16-dic-2026).

Ilustraciones ORIGINALES, hechas con trazos vectoriales (no son fotos ni imágenes de internet): estómago para la endoscopia alta,
colon para colonoscopia y rectosigmoidoscopia, vía biliar con páncreas y duodeno para CPRE y ultrasonido endoscópico. Se pintan con los
colores de la paleta elegida en Ajustes. Coordenadas en un lienzo de 120 × 130 con el eje Y hacia abajo (como en un dibujo).
"""
from reportlab.graphics.shapes import Circle, Drawing, Group, Path
from reportlab.lib import colors

ART_FOR_KIND = {"eda": "estomago", "colonoscopia": "colon", "rectosigmoidoscopia": "colon", "cpre": "biliar", "use": "biliar"}
W, H = 120.0, 130.0


def _path(cmds, fill=None, stroke=None, width=1.6):
    p = Path(fillColor=fill, strokeColor=stroke, strokeWidth=width, strokeLineJoin=1, strokeLineCap=1)
    for c in cmds:
        op, *pts = c
        getattr(p, {"M": "moveTo", "L": "lineTo", "C": "curveTo"}[op])(*pts) if op != "Z" else p.closePath()
    return p


def _tint(c, share):
    """Mezcla un color con blanco (0 = el color, 1 = blanco)."""
    return colors.Color(c.red + (1 - c.red) * share, c.green + (1 - c.green) * share, c.blue + (1 - c.blue) * share)


def _stomach(line, fill, deep):
    g = Group()
    # duodeno (bulbo y segunda porción), detrás del estómago
    g.add(_path([("M", 21, 73), ("C", 12, 67, 2, 72, 2, 86), ("C", 2, 99, 6, 110, 13, 118), ("L", 21, 113),
                 ("C", 15, 105, 12, 97, 13, 90), ("C", 13, 87, 15, 84, 17, 84), ("Z",)], fill, line))
    # esófago + estómago (curvatura menor por dentro, mayor por fuera)
    g.add(_path([("M", 46, 0), ("L", 46, 28), ("C", 48, 50, 66, 56, 66, 72), ("C", 66, 88, 40, 90, 23, 74), ("L", 17, 84),
                 ("C", 15, 98, 30, 123, 56, 121), ("C", 84, 119, 105, 92, 101, 54), ("C", 99, 28, 78, 8, 58, 26),
                 ("L", 58, 0), ("Z",)], fill, line, 2.2))
    # lago gástrico
    g.add(_path([("M", 27, 104), ("C", 40, 98, 53, 108, 66, 102), ("C", 77, 97, 88, 104, 95, 94),
                 ("C", 89, 110, 72, 119, 55, 119), ("C", 42, 119, 32, 113, 27, 104), ("Z",)], deep, None))
    # pliegues gástricos (líneas suaves) y píloro
    for pts in ([("M", 74, 40), ("C", 82, 52, 84, 66, 82, 80)], [("M", 84, 36), ("C", 92, 50, 93, 68, 90, 84)],
                [("M", 66, 30), ("C", 72, 36, 76, 44, 76, 50)]):
        g.add(_path(pts, None, _tint(line, .45), 1.1))
    g.add(_path([("M", 23, 74), ("L", 17, 84)], None, line, 3.2))
    return g


def _colon(line, fill, deep):
    g = Group()
    route = [("M", 26, 98), ("L", 24, 36), ("C", 24, 22, 32, 16, 44, 16), ("L", 78, 18), ("C", 92, 18, 98, 26, 98, 38),
             ("L", 98, 82), ("C", 98, 96, 88, 100, 78, 94), ("C", 68, 88, 58, 92, 60, 104), ("C", 62, 112, 60, 118, 60, 128)]
    g.add(_path(route, None, line, 15))            # contorno del tubo
    g.add(_path(route, None, fill, 11.4))          # luz del colon
    # haustras: pequeñas muescas a lo largo del marco
    for x, y, dx, dy in ((24, 50, 1, 0), (24, 66, 1, 0), (24, 82, 1, 0), (52, 16, 0, 1), (66, 17, 0, 1), (38, 16, 0, 1),
                         (98, 52, -1, 0), (98, 66, -1, 0), (98, 80, -1, 0)):
        g.add(_path([("M", x - 5.5 * dx - 3 * dy, y - 5.5 * dy - 3 * dx), ("C", x - 2 * dx, y - 2 * dy, x + 2 * dx, y + 2 * dy,
                                                                          x + 5.5 * dx - 3 * dy, y + 5.5 * dy - 3 * dx)],
                    None, line, 1.0))
    # ciego y apéndice
    g.add(Circle(25, 103, 9.5, fillColor=fill, strokeColor=line, strokeWidth=2.2))
    g.add(_path([("M", 20, 111), ("C", 15, 119, 9, 120, 7, 114)], None, line, 4.2))
    g.add(_path([("M", 20, 111), ("C", 15, 119, 9, 120, 7, 114)], None, fill, 1.8))
    # recto y ano
    g.add(_path([("M", 53, 124), ("L", 67, 124)], None, deep, 2.0))
    return g


def _biliary(line, fill, deep):
    g = Group()
    duct = _tint(line, .15)
    # árbol biliar intrahepático y hepáticos
    for pts in ([("M", 22, 8), ("C", 34, 18, 44, 28, 52, 40)], [("M", 86, 8), ("C", 74, 20, 62, 30, 56, 40)],
                [("M", 32, 22), ("L", 22, 26)], [("M", 72, 22), ("L", 82, 28)], [("M", 42, 30), ("L", 36, 38)]):
        g.add(_path(pts, None, duct, 2.6))
    # vesícula biliar y conducto cístico
    g.add(_path([("M", 38, 60), ("C", 30, 55, 14, 60, 12, 76), ("C", 10, 92, 24, 99, 32, 90), ("C", 39, 82, 42, 70, 38, 60), ("Z",)],
                fill, line, 2.0))
    g.add(_path([("M", 38, 60), ("C", 44, 58, 50, 58, 54, 56)], None, duct, 2.6))
    # duodeno en «C» (abierto a la derecha)
    loop = [("M", 72, 76), ("C", 44, 70, 34, 92, 38, 108), ("C", 42, 124, 66, 128, 86, 118)]
    g.add(_path(loop, None, line, 13))
    g.add(_path(loop, None, fill, 9.4))
    # páncreas (cabeza en el marco duodenal, cuerpo y cola hacia la derecha) y su conducto
    g.add(_path([("M", 50, 98), ("C", 52, 88, 70, 88, 84, 88), ("C", 100, 86, 112, 83, 115, 90), ("C", 117, 97, 100, 98, 86, 98),
                 ("C", 76, 100, 72, 113, 60, 115), ("C", 52, 116, 48, 108, 50, 98), ("Z",)], deep, line, 1.6))
    g.add(_path([("M", 110, 91), ("C", 92, 93, 76, 92, 66, 97), ("C", 58, 101, 52, 103, 47, 104)], None, line, 1.2))
    # colédoco hasta la papila
    g.add(_path([("M", 54, 40), ("L", 54, 62), ("C", 54, 80, 50, 94, 47, 104)], None, duct, 3.4))
    g.add(Circle(46.5, 104.5, 2.2, fillColor=line, strokeColor=None))
    return g


def drawing(kind, width_pt, P):
    """Dibujo del órgano del estudio, de ancho `width_pt`, con la paleta P (dict de colores) o None si no aplica."""
    art = ART_FOR_KIND.get(kind)
    if not art:
        return None
    line = P["accent"]
    fill, deep = _tint(line, .9), _tint(line, .55)
    body = {"estomago": _stomach, "colon": _colon, "biliar": _biliary}[art](line, fill, deep)
    s = width_pt / W
    body.transform = (s, 0, 0, -s, 0, H * s)
    d = Drawing(width_pt, H * s)
    d.add(body)
    return d
