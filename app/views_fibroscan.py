"""Elastografía de transición (FibroScan) con hoja interpretada según las guías (v0.33.0, pedido del Dr. Lainez).

Flujo: parámetros del equipo → «Interpretar» (vista previa con la interpretación de app/fibroscan.py y la conclusión sugerida, que el
médico corrige) → «Emitir» (inmutable, huella SHA-256) → PDF detallado. Se anula con motivo; no se borra.
"""
import hashlib
import json
from datetime import date

from flask import Blueprint, abort, flash, g, make_response, redirect, render_template, request, url_for

from . import fibroscan as FS
from .db import get_db, new_id, utcnow, write_tx
from .security import audit, require
from .util import clinic_settings, local_today
from .views_patients import get_patient_or_404

bp = Blueprint("fibro", __name__)

NUM_FIELDS = {   # campo: (mínimo, máximo, decimales permitidos)
    "lsm": (1.5, 75.0), "iqr": (0.0, 75.0), "valid": (1, 100), "success": (1, 100), "cap": (100, 400), "cap_iqr": (0, 300),
    "plt": (1, 2000), "bmi": (10, 80), "age": (1, 120), "ast": (1, 20000), "alt": (1, 20000),
}


def _num(form, k):
    v = (form.get(k) or "").strip().replace(",", ".")
    if not v:
        return None, None
    try:
        x = float(v)
    except ValueError:
        return None, f"Valor no válido en «{k}»."
    lo, hi = NUM_FIELDS[k]
    if not lo <= x <= hi:
        return None, f"«{k}» fuera de rango ({lo}–{hi})."
    return (int(x) if k in ("valid", "success") else x), None


def parse_form(form):
    d, errors = {}, []
    for k in NUM_FIELDS:
        d[k], err = _num(form, k)
        if err:
            errors.append(err)
    if d["lsm"] is None:
        errors.append("Escriba la rigidez hepática (mediana en kPa).")
    d["probe"] = form.get("probe") if form.get("probe") in FS.PROBES else "M"
    d["etiology"] = form.get("etiology") if form.get("etiology") in FS.ETIOLOGIES else "otra"
    d["fasting"] = {"1": True, "0": False}.get(form.get("fasting"))
    d["confounders"] = [c for c in form.getlist("confounders") if c in FS.CONFOUNDERS]
    d["ast_ggt_2x"] = form.get("ast_ggt_2x") == "1"
    d["bili_normal"] = form.get("bili_normal") == "1"
    d["no_stenosis"] = form.get("no_stenosis") == "1"
    d["operator"] = (form.get("operator") or "").strip()[:120] or None
    d["indication"] = (form.get("indication") or "").strip()[:500] or None
    try:
        d["performed_on"] = date.fromisoformat(form.get("performed_on") or "").isoformat()
    except ValueError:
        errors.append("Fecha del estudio no válida.")
        d["performed_on"] = local_today().isoformat()
    # FIB-4 si hay edad, AST, ALT y plaquetas (fórmula de Sterling 2006, la misma de Calculadoras)
    if all(d.get(k) for k in ("age", "ast", "alt", "plt")):
        from .calculators import _fib4
        d["fib4"] = _fib4({"edad": d["age"], "ast": d["ast"], "alt": d["alt"], "plt": d["plt"]})["valor"]
    else:
        d["fib4"] = None
    return d, errors


def _prefill(db, p):
    """Plaquetas, AST, ALT del expediente (último valor) e IMC de la última nota, para no volver a escribirlos."""
    from .views_labs import latest_values
    lv = latest_values(db, p["id"], ("plt", "ast", "alt"))
    out = {k: lv[k]["value_num"] for k in lv}
    out["lab_dates"] = {k: lv[k]["taken_on"] for k in lv}
    if p["birth_date"]:
        b, t = date.fromisoformat(p["birth_date"]), local_today()
        out["age"] = t.year - b.year - ((t.month, t.day) < (b.month, b.day))
    return out


def _get(study_id):
    r = get_db().execute("SELECT e.*, u.full_name AS author FROM elastography_studies e JOIN users u ON u.id = e.author_id"
                         " WHERE e.id = ? AND e.org_id = ?", (study_id, g.user["org_id"])).fetchone()
    return r or abort(404)


@bp.route("/pacientes/<patient_id>/fibroscan")
@require("clinico.ver")
def patient_list(patient_id):
    p = get_patient_or_404(patient_id)
    rows = get_db().execute("SELECT e.*, u.full_name AS author FROM elastography_studies e JOIN users u ON u.id = e.author_id"
                            " WHERE e.patient_id = ? ORDER BY e.performed_on DESC, e.issued_at DESC", (p["id"],)).fetchall()
    studies = [dict(r, d=json.loads(r["data"]), res=json.loads(r["result"])) for r in rows]
    return render_template("fibroscan/lista.html", p=p, studies=studies, FS=FS)


@bp.route("/pacientes/<patient_id>/fibroscan/nuevo", methods=["GET", "POST"])
@require("clinico.editar", "notas.finalizar")
def new(patient_id):
    p = get_patient_or_404(patient_id)
    db = get_db()
    if request.method == "GET":
        pre = _prefill(db, p)
        last = db.execute("SELECT data FROM elastography_studies WHERE patient_id = ? AND status = 'emitido' ORDER BY performed_on DESC LIMIT 1",
                          (p["id"],)).fetchone()
        prev = json.loads(last["data"]) if last else None
        d = {"performed_on": local_today().isoformat(), "probe": "M", "etiology": (prev or {}).get("etiology", "masld"), "fasting": True,
             **{k: pre.get(k) for k in ("plt", "ast", "alt", "age")}}
        return render_template("fibroscan/nuevo.html", p=p, d=d, FS=FS, pre=pre, prev=prev, step="datos", errors=[])
    d, errors = parse_form(request.form)
    step = request.form.get("step")
    if errors:
        return render_template("fibroscan/nuevo.html", p=p, d=d, FS=FS, pre={}, prev=None, step="datos", errors=errors), 422
    res = FS.interpret(d)
    if step != "emitir":
        return render_template("fibroscan/nuevo.html", p=p, d=d, FS=FS, pre={}, prev=None, step="revisar", errors=[], res=res,
                               conclusion=FS.suggested_conclusion(res))
    conclusion = (request.form.get("conclusion") or "").replace("\r\n", "\n").strip()[:4000]
    if not conclusion:
        return render_template("fibroscan/nuevo.html", p=p, d=d, FS=FS, pre={}, prev=None, step="revisar", res=res, conclusion="",
                               errors=["Escriba la conclusión (puede usar la sugerida)."]), 422
    from .views_extras import current_letterhead_id
    sid, issued = new_id(), utcnow()
    result = res.as_dict()
    digest = hashlib.sha256(json.dumps({"d": d, "r": result, "c": conclusion, "p": p["id"], "at": issued}, ensure_ascii=False,
                                       sort_keys=True).encode()).hexdigest()
    with write_tx(db):
        db.execute("INSERT INTO elastography_studies(id, org_id, patient_id, performed_on, data, result, conclusion, author_id, issued_at,"
                   " content_sha256, letterhead_id) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                   (sid, g.user["org_id"], p["id"], d["performed_on"], json.dumps(d, ensure_ascii=False), json.dumps(result, ensure_ascii=False),
                    conclusion, g.user["id"], issued, digest, current_letterhead_id()))
        audit("fibroscan_emitido", "elastografia", sid, {"paciente": p["id"], "lsm": d["lsm"], "cap": d["cap"]}, db=db)
    flash("Hoja de FibroScan emitida. Puede imprimirla o enviarla.", "ok")
    return redirect(url_for("fibro.view", study_id=sid))


@bp.route("/fibroscan/<study_id>")
@require("clinico.ver")
def view(study_id):
    e = _get(study_id)
    p = get_db().execute("SELECT * FROM patients WHERE id = ?", (e["patient_id"],)).fetchone()
    audit("fibroscan_consultado", "elastografia", e["id"])
    return render_template("fibroscan/ver.html", e=e, p=p, d=json.loads(e["data"]), res=json.loads(e["result"]), FS=FS)


@bp.route("/fibroscan/<study_id>/pdf")
@require("clinico.ver")
def pdf(study_id):
    from .pdf import fibroscan_pdf
    from .views_extras import load_assets
    e = _get(study_id)
    db = get_db()
    p = db.execute("SELECT * FROM patients WHERE id = ?", (e["patient_id"],)).fetchone()
    s = clinic_settings()
    size = request.args.get("papel") or s["paper_size"]
    if size not in ("carta", "a4"):
        abort(400)
    prev = db.execute("SELECT performed_on, data FROM elastography_studies WHERE patient_id = ? AND status = 'emitido' AND id <> ?"
                      " AND performed_on <= ? ORDER BY performed_on DESC LIMIT 3", (p["id"], e["id"], e["performed_on"])).fetchall()
    data = fibroscan_pdf(e, json.loads(e["data"]), json.loads(e["result"]), p, s, size, load_assets(g.user["org_id"], e["letterhead_id"]),
                         [(r["performed_on"], json.loads(r["data"])) for r in prev])
    audit("fibroscan_pdf", "elastografia", e["id"], {"papel": size})
    resp = make_response(data)
    resp.headers["Content-Type"] = "application/pdf"
    resp.headers["Content-Disposition"] = f'inline; filename="fibroscan-{e["id"][:8]}.pdf"'
    return resp


@bp.route("/fibroscan/<study_id>/anular", methods=["POST"])
@require("clinico.editar", "notas.finalizar")
def void(study_id):
    e = _get(study_id)
    reason = (request.form.get("reason") or "").strip()[:300]
    if e["status"] != "emitido":
        abort(409)
    if len(reason) < 3:
        flash("Indique el motivo de la anulación.", "error")
        return redirect(url_for("fibro.view", study_id=e["id"]))
    db = get_db()
    with write_tx(db):
        db.execute("UPDATE elastography_studies SET status = 'anulado', voided_at = ?, voided_by = ?, void_reason = ? WHERE id = ?",
                   (utcnow(), g.user["id"], reason, e["id"]))
        audit("fibroscan_anulado", "elastografia", e["id"], {"motivo": reason}, db=db)
    flash("Estudio anulado (queda en el expediente marcado como anulado).", "ok")
    return redirect(url_for("fibro.view", study_id=e["id"]))
