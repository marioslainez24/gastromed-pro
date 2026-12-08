"""v0.33.0: clínica actual → recetas, órdenes y documentos con los logos de esa clínica; tipos de consulta; FibroScan."""
from conftest import create_patient, csrf, login
from tests.test_v027 import _png
from tests.test_v032 import _colors, _is, _upload

ROJO, AZUL = (200, 0, 0), (0, 0, 200)


def _setup_clinics(med, tok, db, org):
    _upload(med, tok, "logo", _png(ROJO))
    med.post("/ajustes/clinicas", data={"csrf_token": tok, "action": "crear", "name": "Clínica Ficticia Norte"})
    lh = db.execute("SELECT id FROM letterheads WHERE org_id = ?", (org,)).fetchone()[0]
    _upload(med, tok, "logo", _png(AZUL), lh)
    return lh


def _receta(c, tok, pid):
    r = c.post("/recetas/nueva", data={"csrf_token": tok, "patient_id": pid, "ack_allergies": "1", "item-0-active_ingredient": "Omeprazol",
                                      "item-0-dose": "20", "item-0-dose_unit": "mg", "item-0-route": "oral", "item-0-frequency": "cada 24 h",
                                      "item-0-duration": "30 días", "item-0-quantity": "30 cápsulas"})
    assert r.status_code == 302, r.get_data(as_text=True)[:400]
    return r.headers["Location"]


def test_recetas_y_documentos_con_logos_de_la_clinica_actual(env):
    med = login(env["app"], "propietario")
    tok = csrf(med)
    db, org = env["db"], env["org"]["org_id"]
    assert "clinic-switch" not in med.get("/agenda/").get_data(as_text=True)      # sin clínicas extra no aparece
    lh = _setup_clinics(med, tok, db, org)
    pid = create_patient(med, allergy_status="sin_alergias_conocidas")
    agenda = med.get("/agenda/").get_data(as_text=True)
    assert "clinic-switch" in agenda and "Clínica Ficticia Norte" in agenda and "📍" in agenda
    url1 = _receta(med, tok, pid)                                                  # principal
    r = med.post("/clinica-actual", data={"csrf_token": tok, "membrete": lh, "next": "/agenda/"})
    assert r.status_code == 302 and r.headers["Location"].endswith("/agenda/")
    assert med.post("/clinica-actual", data={"csrf_token": tok, "membrete": lh, "next": "https://otro.sitio/"}).headers["Location"] != "https://otro.sitio/"
    url2 = _receta(med, tok, pid)                                                  # clínica norte
    c1, c2 = _colors(med.get(url1 + "/pdf").data), _colors(med.get(url2 + "/pdf").data)
    assert any(_is(c, ROJO) for c in c1) and not any(_is(c, AZUL) for c in c1)
    assert any(_is(c, AZUL) for c in c2) and not any(_is(c, ROJO) for c in c2)
    # documento clínico
    r = med.post(f"/pacientes/{pid}/documentos/nuevo", data={"csrf_token": tok, "kind": "libre", "step": "emitir", "body": "Texto ficticio.",
                                                            "final_title": "CONSTANCIA"})
    assert r.status_code == 302, r.get_data(as_text=True)[:300]
    did = r.headers["Location"].rsplit("/", 1)[-1]
    assert db.execute("SELECT letterhead_id FROM clinical_documents WHERE id = ?", (did,)).fetchone()[0] == lh
    assert any(_is(c, AZUL) for c in _colors(med.get(f"/documentos/{did}/pdf").data))
    # la barra muestra la clínica actual; volver a la principal
    assert "Clínica Ficticia Norte" in med.get("/agenda/").get_data(as_text=True).split('class="cs-name">')[1][:60]
    assert med.post("/clinica-actual", data={"csrf_token": tok, "membrete": "nada"}).status_code == 400
    med.post("/clinica-actual", data={"csrf_token": tok, "membrete": ""})
    url3 = _receta(med, tok, pid)
    assert any(_is(c, ROJO) for c in _colors(med.get(url3 + "/pdf").data))
    # una clínica desactivada deja de ser la actual (vuelve a la principal) pero sus recetas conservan los logos
    med.post("/clinica-actual", data={"csrf_token": tok, "membrete": lh})
    med.post("/ajustes/clinicas", data={"csrf_token": tok, "action": "desactivar", "membrete": lh})
    assert 'class="cs-name">Mi clínica' in med.get("/agenda/").get_data(as_text=True) or \
        "clinic-switch" not in med.get("/agenda/").get_data(as_text=True)
    assert any(_is(c, AZUL) for c in _colors(med.get(url2 + "/pdf").data))


def test_tipos_de_consulta(env):
    import json
    med = login(env["app"], "propietario")
    tok = csrf(med)
    db, org = env["db"], env["org"]["org_id"]
    pid = create_patient(med)
    assert "Aún no tiene tipos" in med.get(f"/notas/nueva?patient_id={pid}").get_data(as_text=True)
    med.post("/ajustes/plantillas/ejemplos", data={"csrf_token": tok})
    med.post("/ajustes/plantillas/ejemplos", data={"csrf_token": tok})               # no duplica
    names = [r[0] for r in db.execute("SELECT name FROM note_templates WHERE org_id = ? ORDER BY name", (org,))]
    assert names == ["Control de cirrosis", "Control de reflujo (ERGE)", "Control postendoscopia"]
    r = med.post("/ajustes/plantillas/nueva", data={"csrf_token": tok, "name": "Control de EII (ficticio)", "f-motivo": "Control de EII.",
                                                  "f-plan": "Plan: ____"})
    assert r.status_code == 302
    page = med.get(f"/notas/nueva?patient_id={pid}").get_data(as_text=True)
    for n in names + ["Control de EII (ficticio)"]:
        assert n in page
    cirr = db.execute("SELECT id FROM note_templates WHERE name = 'Control de cirrosis'").fetchone()[0]
    r = med.post("/notas/nueva", data={"csrf_token": tok, "patient_id": pid, "kind": "primera", "template": "narrativa", "tipo": cirr})
    assert r.status_code == 302
    nid = r.headers["Location"].rsplit("/", 1)[-1]
    n = db.execute("SELECT template, fields FROM clinical_notes WHERE id = ?", (nid,)).fetchone()
    f = json.loads(n["fields"])
    assert n["template"] == "soap" and "Cirrosis de etiología ____" in f["hea"] and f["motivo"] == "Control de cirrosis hepática."
    assert "Vigilancia de hepatocarcinoma" in f["plan"]
    # sin tipo: nota en blanco
    r = med.post("/notas/nueva", data={"csrf_token": tok, "patient_id": pid, "kind": "primera", "template": "soap", "tipo": ""})
    f2 = json.loads(db.execute("SELECT fields FROM clinical_notes WHERE id = ?", (r.headers["Location"].rsplit("/", 1)[-1],)).fetchone()[0])
    assert not f2.get("hea") and not f2.get("plan")
    # tipo ajeno o desactivado: rechazado
    assert med.post("/notas/nueva", data={"csrf_token": tok, "patient_id": pid, "kind": "primera", "template": "soap",
                                          "tipo": "f" * 32}).status_code == 400


# ---- FibroScan: casos de referencia calculados a mano con los puntos de corte de las guías --------------------------------
def _fs(**k):
    from app.fibroscan import interpret
    base = {"lsm": None, "iqr": None, "cap": None, "plt": None, "bmi": None, "etiology": "masld", "probe": "M"}
    return interpret({**base, **k})


def test_fibroscan_casos_de_referencia():
    r = _fs(lsm=6.2, iqr=0.8, cap=300, plt=250)                       # MASLD bajo riesgo, esteatosis S3
    assert r.reliable == "confiable" and r.iqr_ratio == 13 and r.cacld == "descartada" and r.cap_grade == "S3" and not r.portal
    assert any("descarta fibrosis avanzada" in t for t, _ in r.fibrosis)
    assert _fs(lsm=6.0, iqr=0.5).reliable == "muy confiable"         # 8 % ≤10 %
    assert any("zona intermedia" in t for t, _ in _fs(lsm=9.5).fibrosis)
    assert any("(≥12)" in t for t, _ in _fs(lsm=12.0).fibrosis)
    assert any("(8 a <12)" in t for t, _ in _fs(lsm=8.0).fibrosis)
    # Baveno VII
    assert _fs(lsm=9.9).cacld == "descartada" and _fs(lsm=10).cacld == "zona gris" and _fs(lsm=15).cacld == "probable"
    r = _fs(lsm=26, plt=90, etiology="vhc")
    assert r.csph == "presente" and any("No cumple criterios para evitar" in t for t, _ in r.portal)
    assert _fs(lsm=27, plt=90, bmi=35).csph == "zona gris"             # obeso con MASLD: el ≥25 no aplica
    assert _fs(lsm=27, plt=90, bmi=35, etiology="vhb").csph == "presente"
    r = _fs(lsm=14, plt=180, etiology="vhb")
    assert r.csph == "descartada" and any("puede evitarse la endoscopia" in t for t, _ in r.portal)
    assert _fs(lsm=15, plt=150, etiology="vhb").csph == "descartada"   # ≤15 y ≥150
    assert _fs(lsm=17, plt=100, etiology="vhb").csph == "probable"     # 15–19,9 con <110
    assert _fs(lsm=17, plt=120, etiology="vhb").csph == "zona gris"
    assert _fs(lsm=22, plt=140, etiology="vhb").csph == "probable"     # 20–24,9 con <150
    assert _fs(lsm=22, plt=160, etiology="vhb").csph == "zona gris"
    assert any("No cumple" in t for t, _ in _fs(lsm=20, plt=160, etiology="vhb").portal)   # <20 estricto
    assert _fs(lsm=18, etiology="vhb").csph == "" and any("Sin recuento de plaquetas" in t for t, _ in _fs(lsm=18, etiology="vhb").portal)
    # confiabilidad de Boursier
    assert _fs(lsm=9, iqr=3.15).reliable == "poco confiable"           # 35 % con ≥7,1
    assert _fs(lsm=6, iqr=2.4).reliable == "confiable"                 # 40 % pero <7,1
    assert _fs(lsm=9, iqr=3.15).summary[0].startswith("Medición poco confiable")
    # CAP: límites exactos
    assert [_fs(lsm=5, cap=c).cap_grade for c in (247, 248, 267, 268, 279, 280)] == ["S0", "S1", "S1", "S2", "S2", "S3"]
    assert any("sonda XL" in t for t, _ in _fs(lsm=5, cap=300, probe="XL").steatosis)
    # etiologías con umbral propio
    assert any("diagnóstica de fibrosis avanzada" in t for t, _ in _fs(lsm=10, etiology="cbp").fibrosis)
    assert any("no alcanza" in t for t, _ in _fs(lsm=9.9, etiology="cbp").fibrosis)
    assert any("confirmar estos datos" in t for t, _ in _fs(lsm=9.6, etiology="cep").fibrosis)
    assert any("indica fibrosis avanzada" in t for t, _ in _fs(lsm=9.6, etiology="cep", bili_normal=True, no_stenosis=True).fibrosis)
    assert any("1 semana" in t for t, _ in _fs(lsm=13, etiology="ald", ast_ggt_2x=True).cautions)
    assert any("no aplica un umbral propio" in t for t, _ in _fs(lsm=7, etiology="vhb").fibrosis)
    # calidad y factores de confusión
    r = _fs(lsm=7, valid=6, fasting=False, confounders=["congestion"])
    assert any("Solo 6 mediciones" in t for t, _ in r.quality) and any("sin ayuno" in t for t, _ in r.quality) and r.cautions
    # todas las frases llevan una fuente conocida
    from app.fibroscan import SOURCES
    big = _fs(lsm=30, iqr=5, cap=290, plt=80, valid=8, fasting=False, confounders=["alcohol"], etiology="ald", ast_ggt_2x=True, probe="XL")
    for sect in (big.quality, big.cautions, big.fibrosis, big.portal, big.steatosis):
        assert all(src in SOURCES for _, src in sect)


def test_fibroscan_flujo_completo(env):
    import io
    import json
    from pypdf import PdfReader
    med = login(env["app"], "propietario")
    tok = csrf(med)
    db = env["db"]
    pid = create_patient(med)
    assert "FibroScan" in med.get(f"/pacientes/{pid}/fibroscan").get_data(as_text=True)
    form = {"csrf_token": tok, "performed_on": "2026-12-01", "probe": "M", "fasting": "1", "etiology": "masld", "lsm": "13,4", "iqr": "2.1",
            "valid": "10", "success": "90", "cap": "295", "plt": "142", "bmi": "29", "age": "55", "ast": "60", "alt": "70"}
    r = med.post(f"/pacientes/{pid}/fibroscan/nuevo", data={**form, "step": "revisar"})
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and "compatible con fibrosis avanzada" in html and "esteatosis severa (S3)" in html and "Baveno VII" in html
    assert "FIB-4 2.78" in html                                             # 55×60/(142×√70) = 2,78
    assert med.post(f"/pacientes/{pid}/fibroscan/nuevo", data={**form, "lsm": "", "step": "revisar"}).status_code == 422
    assert med.post(f"/pacientes/{pid}/fibroscan/nuevo", data={**form, "lsm": "90", "step": "revisar"}).status_code == 422
    r = med.post(f"/pacientes/{pid}/fibroscan/nuevo", data={**form, "step": "emitir", "conclusion": "Fibrosis avanzada probable (ficticio)."})
    assert r.status_code == 302
    sid = r.headers["Location"].rsplit("/", 1)[-1]
    row = db.execute("SELECT * FROM elastography_studies WHERE id = ?", (sid,)).fetchone()
    assert json.loads(row["data"])["lsm"] == 13.4 and json.loads(row["result"])["cap_grade"] == "S3" and len(row["content_sha256"]) == 64
    pdf = med.get(f"/fibroscan/{sid}/pdf")
    text = "".join(pg.extract_text() for pg in PdfReader(io.BytesIO(pdf.data)).pages)
    for s in ("ELASTOGRAFÍA HEPÁTICA", "13,4 kPa", "295 dB/m", "Fibrosis avanzada probable (ficticio).", "Baveno VII", "EASL", "Referencias"):
        assert s in text, s
    # inmutable: la base de datos no deja cambiarlo; se anula con motivo
    import sqlite3
    import pytest
    with pytest.raises(sqlite3.DatabaseError):
        db.execute("UPDATE elastography_studies SET conclusion = 'otra' WHERE id = ?", (sid,))
    db.rollback()
    assert med.post(f"/fibroscan/{sid}/anular", data={"csrf_token": tok, "reason": "Paciente equivocado (ficticio)"}).status_code == 302
    assert db.execute("SELECT status FROM elastography_studies WHERE id = ?", (sid,)).fetchone()[0] == "anulado"
    assert "ANULADO" in "".join(pg.extract_text() for pg in PdfReader(io.BytesIO(med.get(f"/fibroscan/{sid}/pdf").data)).pages)
    # recepción no puede verlo
    rec = login(env["app"], "recepcion")
    assert rec.get(f"/fibroscan/{sid}").status_code in (302, 403)


def test_acceso_desde_fuera(env, monkeypatch):
    from app import netinfo
    assert netinfo.is_remote_net("100.97.12.5") and netinfo.is_remote_net("100.64.0.1") and not netinfo.is_remote_net("100.128.0.1")
    assert not netinfo.is_remote_net("192.168.1.20") and not netinfo.is_remote_net("nada")
    assert netinfo.split(["192.168.1.20", "100.97.12.5"]) == (["192.168.1.20"], ["100.97.12.5"])
    med = login(env["app"], "propietario")
    monkeypatch.setattr(netinfo, "addresses", lambda: ["192.168.1.20"])
    html = med.get("/ajustes/acceso-remoto").get_data(as_text=True)
    assert "Todavía no se detecta" in html and "https://192.168.1.20:8443" in html and "NetBird" in html
    assert "Sin activar" in html                                            # usuarios sin verificación en dos pasos
    monkeypatch.setattr(netinfo, "addresses", lambda: ["192.168.1.20", "100.97.12.5"])
    html = med.get("/ajustes/acceso-remoto").get_data(as_text=True)
    assert "Red privada detectada" in html and "https://100.97.12.5:8443" in html
    assert login(env["app"], "recepcion").get("/ajustes/acceso-remoto").status_code in (302, 403)


def test_lanzador_incluye_red_privada_en_el_certificado(tmp_path):
    import importlib.util
    from cryptography import x509
    spec = importlib.util.spec_from_file_location("gexe", "gastromed_exe.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    crt, _ = m.ensure_certificate(tmp_path, ["192.168.1.20", "100.97.12.5"])
    san = x509.load_pem_x509_certificate(crt.read_bytes()).extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    assert {"192.168.1.20", "100.97.12.5", "127.0.0.1"} <= {str(i) for i in san.get_values_for_type(x509.IPAddress)}
    assert m.keep_awake() is False or m.keep_awake() is True          # en Linux no hace nada; en Windows evita la suspensión
