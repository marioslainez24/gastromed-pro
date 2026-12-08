"""v0.31.0: informes con más espacio («todo sale muy pegado») y la firma ya no salta sola a una página casi vacía."""
import io
import json

from pypdf import PdfReader

from conftest import create_patient, csrf, login
from tests.test_fase3 import full_form, new_proc, version


def test_firma_no_salta_a_otra_pagina_y_mas_espacio(env):
    from app import pdf
    assert pdf._base["leading"] >= 18 and pdf.GAP_SECTION >= 4 * 2.83
    med = login(env["app"], "propietario")
    tok = csrf(med)
    db = env["db"]
    proc = new_proc(med, create_patient(med), tok, "eda")
    med.post(f"/procedimientos/{proc}/guardar", data=full_form(tok, version(env, proc)))
    d = json.loads(db.execute("SELECT data FROM procedures WHERE id=?", (proc,)).fetchone()[0])
    d.update(endoscopist="Dr. Ficticio Uno", conclusion="Gastropatía eritematosa (ficticio).\nEsófago normal.",
             recommendations="Control en 1 año.\nDieta.", narrative={"esofago": "Normal.", "estomago": "Eritema en antro.", "duodeno": "Normal."})
    db.execute("UPDATE procedures SET data=? WHERE id=?", (json.dumps(d), proc))
    db.commit()
    for style in ("clasico", "formal", "moderno"):
        med.post("/ajustes/estilo-informe", data={"csrf_token": tok, "report_style": style})
        pages = PdfReader(io.BytesIO(med.get(f"/procedimientos/{proc}/pdf").data)).pages
        last = pages[-1].extract_text()
        # la última página trae contenido del informe además de la firma (antes la firma quedaba sola en una página aparte)
        assert "Nombre, firma y sello" in last and ("Seguimiento" in last or "SEGUIMIENTO" in last), (style, len(pages))
        assert len(pages) <= 2, (style, len(pages))
