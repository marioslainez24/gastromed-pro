"""v0.32.0: varias clínicas, cada una con sus logos; en cada informe de endoscopia se elige la clínica."""
import io
import json

from PIL import Image
from pypdf import PdfReader

from conftest import create_patient, csrf, login
from tests.test_fase3 import full_form, new_proc, version
from tests.test_v027 import _png


def _upload(c, tok, kind, data, membrete=None):
    d = {"csrf_token": tok, "kind": kind, "imagen": (io.BytesIO(data), f"{kind}.png")}
    if membrete:
        d["membrete"] = membrete
    return c.post("/ajustes/imagenes", data=d, content_type="multipart/form-data")


def _colors(pdf_bytes):
    """Color promedio de cada imagen del PDF (para saber qué logo salió)."""
    out = []
    for pg in PdfReader(io.BytesIO(pdf_bytes)).pages:
        for im in pg.images:
            px = Image.open(io.BytesIO(im.data)).convert("RGB").resize((1, 1)).getpixel((0, 0))
            out.append(px)
    return out


def _is(px, rgb):
    return all(abs(a - b) < 30 for a, b in zip(px, rgb))


def test_clinicas_con_sus_logos_y_menu_en_el_informe(env):
    med = login(env["app"], "propietario")
    tok = csrf(med)
    db, org = env["db"], env["org"]["org_id"]
    assert _upload(med, tok, "logo", _png((200, 0, 0))).status_code == 302           # Mi clínica: rojo
    r = med.post("/ajustes/clinicas", data={"csrf_token": tok, "action": "crear", "name": "Hospital Ficticio Uno"})
    assert r.status_code == 302
    lh = db.execute("SELECT id FROM letterheads WHERE org_id = ? AND name = 'Hospital Ficticio Uno'", (org,)).fetchone()[0]
    assert lh in r.headers["Location"]
    assert _upload(med, tok, "logo", _png((0, 0, 200)), lh).status_code == 302          # Hospital: azul
    assert _upload(med, tok, "firma", _png((0, 200, 0)), lh).status_code == 400         # la firma no es de la clínica
    page = med.get(f"/ajustes/?membrete={lh}").get_data(as_text=True)
    assert "Hospital Ficticio Uno" in page and "Imagen de su firma" not in page
    assert med.get(f"/ajustes/imagenes/logo?membrete={lh}").status_code == 200
    # colocación propia de la clínica
    r = med.post("/ajustes/logos-posicion", data={"csrf_token": tok, "membrete": lh, "pos-logo": "centro", "size-logo": "grande",
                                                   "pos-logo2": "derecha", "size-logo2": "grande", "pos-logo3": "centro", "size-logo3": "grande"})
    assert r.status_code == 302
    assert json.loads(db.execute("SELECT logo_layout FROM letterheads WHERE id = ?", (lh,)).fetchone()[0])["logo"] == "centro"
    assert db.execute("SELECT logo_layout FROM clinic_settings WHERE org_id = ?", (org,)).fetchone()[0] is None   # la principal no cambia

    proc = new_proc(med, create_patient(med), tok, "eda")
    form = full_form(tok, version(env, proc))
    view = med.get(f"/procedimientos/{proc}").get_data(as_text=True)
    assert "Clínica (logos del informe)" in view and "Hospital Ficticio Uno" in view
    med.post(f"/procedimientos/{proc}/guardar", data=form)
    cols = _colors(med.get(f"/procedimientos/{proc}/pdf").data)
    assert any(_is(c, (200, 0, 0)) for c in cols) and not any(_is(c, (0, 0, 200)) for c in cols)   # principal
    med.post(f"/procedimientos/{proc}/guardar", data={**full_form(tok, version(env, proc)), "letterhead": lh})
    assert json.loads(db.execute("SELECT data FROM procedures WHERE id = ?", (proc,)).fetchone()[0])["letterhead"] == lh
    cols = _colors(med.get(f"/procedimientos/{proc}/pdf").data)
    assert any(_is(c, (0, 0, 200)) for c in cols) and not any(_is(c, (200, 0, 0)) for c in cols)   # hospital
    # v0.33: un informe nuevo propone la «clínica actual» del usuario
    med.post("/clinica-actual", data={"csrf_token": tok, "membrete": lh})
    proc2 = new_proc(med, create_patient(med, document_number="0801199077777", first_names="Otro"), tok, "colonoscopia")
    assert json.loads(db.execute("SELECT data FROM procedures WHERE id = ?", (proc2,)).fetchone()[0])["letterhead"] == lh
    # un id ajeno o inventado no se guarda
    med.post(f"/procedimientos/{proc}/guardar", data={**full_form(tok, version(env, proc)), "letterhead": "no-existe"})
    assert json.loads(db.execute("SELECT data FROM procedures WHERE id = ?", (proc,)).fetchone()[0])["letterhead"] is None
    # desactivar: sale del menú de informes nuevos, el informe que la usa la conserva
    med.post(f"/procedimientos/{proc2}/guardar", data={**full_form(tok, version(env, proc2)), "letterhead": lh})
    med.post("/ajustes/clinicas", data={"csrf_token": tok, "action": "desactivar", "membrete": lh})
    assert "Hospital Ficticio Uno (desactivada)" in med.get(f"/procedimientos/{proc2}").get_data(as_text=True)
    assert any(_is(c, (0, 0, 200)) for c in _colors(med.get(f"/procedimientos/{proc2}/pdf").data))
    assert "Hospital Ficticio Uno" not in med.get(f"/procedimientos/{proc}").get_data(as_text=True)
    # ejemplo de estilo con los logos de la clínica
    r = med.get(f"/ajustes/estilo-informe/ejemplo?estilo=clasico&membrete={lh}")
    assert r.status_code == 200 and any(_is(c, (0, 0, 200)) for c in _colors(r.data))


def test_al_menos_15_paletas_legibles():
    from app.pdf import REPORT_PALETTES

    def lum(h):
        c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
        return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]

    assert len(REPORT_PALETTES) >= 15
    assert len({v["name"] for v in REPORT_PALETTES.values()}) == len(REPORT_PALETTES)
    for k, v in REPORT_PALETTES.items():
        assert 1.05 / (lum(v["title"]) + 0.05) >= 4.5, k        # títulos legibles sobre blanco
        assert 1.05 / (lum(v["accent"]) + 0.05) >= 4.5, k       # texto blanco legible sobre la franja
        assert (lum(v["sub"]) + 0.05) / (lum(v["accent"]) + 0.05) >= 4.5, k
