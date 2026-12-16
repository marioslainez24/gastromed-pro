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


def test_formatos_tabla_y_por_segmentos(env):
    import io as _io
    from PIL import Image
    med = login(env["app"], "propietario")
    tok = csrf(med)
    db, org = env["db"], env["org"]["org_id"]
    assert db.execute("SELECT report_layout FROM clinic_settings WHERE org_id = ?", (org,)).fetchone()[0] == "completo"
    page = med.get("/ajustes/estilo-informe").get_data(as_text=True)
    assert "Formato del informe" in page and "Por segmentos" in page and "Tabla" in page
    pid = create_patient(med)
    proc = new_proc(med, pid, tok, "eda")
    form = {**full_form(tok, version(env, proc)), "endoscopist": "Dr. Ficticio Uno", "assistant_1": "Lic. Ficticia",
            "nar-estomago": "Lago gástrico claro.\nAntro: mucosa eritematosa.", "conclusion": "1. Gastropatía eritematosa de antro\n2. Esófago normal"}
    med.post(f"/procedimientos/{proc}/guardar", data=form)
    # dos imágenes distintas con su localización
    for i, col in enumerate(((200, 60, 60), (60, 160, 60))):
        b = _io.BytesIO(); Image.new("RGB", (640, 480), col).save(b, "JPEG")
        med.post(f"/procedimientos/{proc}/imagenes", data={"csrf_token": tok, "imagen": (_io.BytesIO(b.getvalue()), f"f{i}.jpg"),
                                                          "confirm_patient": pid}, content_type="multipart/form-data")
    for i, (iid,) in enumerate(db.execute("SELECT id FROM procedure_images WHERE procedure_id = ? ORDER BY position", (proc,)).fetchall()):
        med.post(f"/procedimientos/{proc}/imagenes/{iid}", data={"csrf_token": tok, "location": ["Antro", "Duodeno"][i], "in_report": "1",
                                                               "annotations": "[]"})
    assert db.execute("SELECT COUNT(*) FROM procedure_images WHERE procedure_id = ? AND in_report = 1", (proc,)).fetchone()[0] == 2
    for lay, must in (("tabla", ["DATOS DEL PACIENTE", "Motivo de consulta", "Conclusión", "1. GASTROPATÍA ERITEMATOSA DE ANTRO",
                                 "2. ESÓFAGO NORMAL", "Endoscopista: Dr. Ficticio Uno"]),
                      ("segmentos", ["IMPRESIÓN DIAGNÓSTICA", "ESTÓMAGO:", "GASTROPATÍA ERITEMATOSA DE ANTRO", "BIOPSIA:",
                                     "Asistente: Lic. Ficticia", "Endoscopista: Dr. Ficticio Uno"])):
        assert med.post("/ajustes/estilo-informe", data={"csrf_token": tok, "report_style": "clasico", "report_palette": "azul",
                                                         "report_layout": lay}).status_code == 302
        pdf = med.get(f"/procedimientos/{proc}/pdf").data
        text = "".join(pg.extract_text() for pg in PdfReader(io.BytesIO(pdf)).pages)
        for m in must + ["ANTRO" if lay == "segmentos" else "Antro"]:
            assert m in text, (lay, m)
        assert "1. 1." not in text                                     # no repite el número que ya traía la conclusión
        r = med.get(f"/ajustes/estilo-informe/ejemplo?estilo=clasico&formato={lay}")
        assert r.status_code == 200 and r.data[:4] == b"%PDF"
    assert med.post("/ajustes/estilo-informe", data={"csrf_token": tok, "report_layout": "otro"}).status_code == 400


def test_elegir_todas_las_fotos_de_una_vez(env):
    import io as _io
    from PIL import Image
    med = login(env["app"], "propietario")
    tok = csrf(med)
    db = env["db"]
    pid = create_patient(med)
    proc = new_proc(med, pid, tok, "eda")
    for i in range(5):
        b = _io.BytesIO(); Image.new("RGB", (320, 240), (40 * i, 90, 120)).save(b, "JPEG")
        med.post(f"/procedimientos/{proc}/imagenes", data={"csrf_token": tok, "imagen": (_io.BytesIO(b.getvalue()), f"f{i}.jpg"),
                                                          "confirm_patient": pid}, content_type="multipart/form-data")
    ids = [r[0] for r in db.execute("SELECT id FROM procedure_images WHERE procedure_id = ? ORDER BY position", (proc,))]
    assert len(ids) == 5
    html = med.get(f"/procedimientos/{proc}").get_data(as_text=True)
    assert "Marcar todas para el informe" in html and "Guardar fotos" in html and html.count("data-img-pick") == 5
    form = {"csrf_token": tok}
    for i, iid in enumerate(ids):
        form[f"loc-{iid}"] = "Antro" if i % 2 else "Fondo gástrico"
        form[f"cap-{iid}"] = f"Leyenda {i}"
        form[f"ann-{iid}"] = "[]"
        if i != 2:
            form[f"rep-{iid}"] = "1"                                  # 4 de 5 al informe
    form[f"loc-{ids[0]}"] = "No es un sitio"                          # sitio no válido: se descarta
    r = med.post(f"/procedimientos/{proc}/imagenes/guardar-todas", data=form)
    assert r.status_code == 302
    rows = {r["id"]: r for r in db.execute("SELECT * FROM procedure_images WHERE procedure_id = ?", (proc,))}
    assert sum(r["in_report"] for r in rows.values()) == 4 and rows[ids[2]]["in_report"] == 0
    assert rows[ids[1]]["location"] == "Antro" and rows[ids[0]]["location"] is None and rows[ids[3]]["caption"] == "Leyenda 3"
    # quitar todas de un solo
    r = med.post(f"/procedimientos/{proc}/imagenes/guardar-todas", data={"csrf_token": tok, **{f"loc-{i}": "" for i in ids}})
    assert db.execute("SELECT SUM(in_report) FROM procedure_images WHERE procedure_id = ?", (proc,)).fetchone()[0] == 0
    assert med.post(f"/procedimientos/{proc}/imagenes/guardar-todas", data={"csrf_token": tok, f"loc-{ids[0]}": "", f"ann-{ids[0]}": "nada"}).status_code == 400


def test_dibujo_del_organo_segun_el_estudio(env):
    from app import organ_art
    from app.pdf import _palette
    P = _palette("verde")
    for kind in ("eda", "colonoscopia", "rectosigmoidoscopia", "cpre", "use"):
        d = organ_art.drawing(kind, 120, P)
        assert d is not None and d.width == 120 and d.height > 100
    assert organ_art.drawing("otro", 120, P) is None
    med = login(env["app"], "propietario")
    tok = csrf(med)
    med.post("/ajustes/estilo-informe", data={"csrf_token": tok, "report_style": "clasico", "report_palette": "vino", "report_layout": "segmentos"})
    pid = create_patient(med)
    for kind in ("colonoscopia", "cpre", "eda"):
        proc = new_proc(med, pid, tok, kind)
        r = med.get(f"/procedimientos/{proc}/pdf")
        assert r.status_code == 200 and r.data[:4] == b"%PDF", kind
