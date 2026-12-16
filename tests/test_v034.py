"""v0.34.0: endoscopistas y asistentes se escriben a mano (con sugerencias de Ajustes y de informes anteriores)."""
import io
import json

from pypdf import PdfReader

from conftest import create_patient, csrf, login
from tests.test_fase3 import full_form, new_proc, version


def test_endoscopistas_y_asistentes_a_mano(env):
    med = login(env["app"], "propietario")
    tok = csrf(med)
    db = env["db"]
    proc = new_proc(med, create_patient(med), tok, "eda")
    html = med.get(f"/procedimientos/{proc}").get_data(as_text=True)
    assert 'name="endoscopist" value=' in html and 'list="dl-endoscopistas"' in html and 'name="assistant_1" value=""' in html
    assert '<select name="endoscopist"' not in html
    form = {**full_form(tok, version(env, proc)), "endoscopist": "  Dra. Ficticia Invitada ", "endoscopist_2": "Dr. Ficticio Residente",
            "assistant_1": "Lic. Enfermera Ficticia", "assistant_2": "", "assistant_3": "Téc. Ficticio Tres"}
    assert med.post(f"/procedimientos/{proc}/guardar", data=form).status_code in (200, 302)
    d = json.loads(db.execute("SELECT data FROM procedures WHERE id = ?", (proc,)).fetchone()[0])
    assert d["endoscopist"] == "Dra. Ficticia Invitada" and d["endoscopist_2"] == "Dr. Ficticio Residente"
    assert d["assistants_list"] == ["Lic. Enfermera Ficticia", "Téc. Ficticio Tres"]
    text = "".join(pg.extract_text() for pg in PdfReader(io.BytesIO(med.get(f"/procedimientos/{proc}/pdf").data)).pages)
    for n in ("Dra. Ficticia Invitada", "Dr. Ficticio Residente", "Lic. Enfermera Ficticia", "Téc. Ficticio Tres"):
        assert n in text, n
    # el siguiente informe los sugiere (lista de sugerencias), sin elegirlos por usted
    proc2 = new_proc(med, create_patient(med, document_number="0801199011111", first_names="Otra"), tok, "colonoscopia")
    html2 = med.get(f"/procedimientos/{proc2}").get_data(as_text=True)
    dl = html2.split('id="dl-asistentes">')[1].split("</datalist>")[0]
    assert "Lic. Enfermera Ficticia" in dl and "Téc. Ficticio Tres" in dl
    assert "Dra. Ficticia Invitada" in html2.split('id="dl-endoscopistas">')[1].split("</datalist>")[0]
    assert 'name="assistant_1" value=""' in html2
