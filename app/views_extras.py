"""Recordatorios de citas, logo/firma, horarios de atención y bloqueos."""
import json
import re
from datetime import date, datetime, timedelta, timezone

from flask import Blueprint, abort, current_app, flash, g, make_response, redirect, render_template, request, url_for

from . import reminders as R
from .db import get_db, new_id, utcnow, write_tx
from .security import audit, can, require
from .util import clinic_settings, clinic_tz, local_today, parse_utc
from .views_files import validate as validate_file

bp = Blueprint("extras", __name__)
WEEKDAYS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]


def get_letterhead(org_id, lh_id):
    """Clínica extra (v0.32) de esta organización, o None (= «Mi clínica», la principal)."""
    if not lh_id:
        return None
    return get_db().execute("SELECT * FROM letterheads WHERE id = ? AND org_id = ?", (lh_id, org_id)).fetchone()


def letterheads(org_id, include_inactive=False):
    return get_db().execute("SELECT * FROM letterheads WHERE org_id = ?" + ("" if include_inactive else " AND active = 1") +
                            " ORDER BY active DESC, name COLLATE NOCASE", (org_id,)).fetchall()


def current_letterhead_id():
    """Clínica en la que trabaja ahora este usuario (v0.33); None = «Mi clínica» (principal). Solo clínicas activas."""
    if "_cur_lh" not in g:
        r = get_db().execute("SELECT l.id FROM users u JOIN letterheads l ON l.id = u.current_letterhead AND l.org_id = u.org_id"
                             " WHERE u.id = ? AND l.active = 1", (g.user["id"],)).fetchone()
        g._cur_lh = r["id"] if r else None
    return g._cur_lh


@bp.app_context_processor
def _clinic_switch():
    """Selector «Clínica actual» en la barra de arriba (solo si hay clínicas agregadas)."""
    if not getattr(g, "user", None):
        return {}
    try:
        opts = letterheads(g.user["org_id"])
    except Exception:  # noqa: BLE001  (p. ej. antes de migrar)
        return {}
    if not opts:
        return {"clinic_switch": None}
    cur = current_letterhead_id()
    name = next((o["name"] for o in opts if o["id"] == cur), "Mi clínica")
    return {"clinic_switch": {"current": cur, "name": name, "options": opts}}


@bp.route("/clinica-actual", methods=["POST"])
@require("clinico.ver")
def set_current_letterhead():
    db = get_db()
    lh_id = request.form.get("membrete") or None
    lh = get_letterhead(g.user["org_id"], lh_id) if lh_id else None
    if lh_id and (not lh or not lh["active"]):
        abort(400)
    with write_tx(db):
        db.execute("UPDATE users SET current_letterhead = ? WHERE id = ?", (lh["id"] if lh else None, g.user["id"]))
        audit("clinica_actual_cambiada", "usuario", g.user["id"], {"clinica": lh["name"] if lh else "principal"}, db=db)
    flash(f"Ahora trabaja en «{lh['name'] if lh else 'Mi clínica'}»: las recetas, órdenes, documentos e informes nuevos saldrán con "
          "sus logos.", "ok")
    nxt = request.form.get("next") or ""
    return redirect(nxt if nxt.startswith("/") and not nxt.startswith("//") else url_for("agenda.day"))


def load_assets(org_id, letterhead=None) -> dict:
    """Logos, firma y colocación para los PDF. Con `letterhead` (id de una clínica extra, v0.32): los logos y la colocación de esa
    clínica; la firma es siempre la del médico (principal)."""
    f = current_app.config["GM_FERNET"]
    out = {}
    lh = get_letterhead(org_id, letterhead)
    rows = get_db().execute("SELECT kind, data_enc FROM clinic_assets WHERE org_id = ?" + (" AND kind = 'firma'" if lh else ""), (org_id,)).fetchall()
    if lh:
        rows += get_db().execute("SELECT kind, data_enc FROM letterhead_assets WHERE letterhead_id = ?", (lh["id"],)).fetchall()
    for r in rows:
        try:
            out[r["kind"]] = f.decrypt(r["data_enc"])
        except Exception:  # noqa: BLE001
            pass
    # v0.28.0: dónde va cada logo y su tamaño (si el médico lo eligió)
    row = lh if lh else get_db().execute("SELECT logo_layout FROM clinic_settings WHERE org_id = ?", (org_id,)).fetchone()
    try:
        lay = json.loads(row["logo_layout"]) if row and row["logo_layout"] else None
    except ValueError:
        lay = None
    if isinstance(lay, dict):
        out["_layout"] = lay
    return out


# ------------------------------------------------------------------------------------------------ recordatorios
@bp.route("/ajustes/recordatorios", methods=["GET", "POST"])
@require("ajustes.editar")
def reminders_settings():
    db = get_db()
    s = clinic_settings()
    if request.method == "POST":
        action = request.form.get("action", "guardar")
        if action == "probar":
            to = (request.form.get("test_to") or "").strip()
            if "@" not in to:
                flash("Escriba un correo de destino para la prueba.", "error")
                return redirect(url_for("extras.reminders_settings"))
            try:
                pw = current_app.config["GM_FERNET"].decrypt(s["smtp_password_enc"].encode()).decode() if s["smtp_password_enc"] else ""
                R.send_email(s, pw, to, "Prueba de GastroMed Pro", "Este es un correo de prueba de los recordatorios de citas.")
                flash(f"Correo de prueba enviado a {to}. Revise la bandeja de entrada (y la carpeta de spam).", "ok")
                audit("recordatorio_prueba_ok", "ajustes", g.user["org_id"])
            except Exception as e:  # noqa: BLE001
                flash("No se pudo enviar: " + R.safe_error(e), "error")
                audit("recordatorio_prueba_fallida", "ajustes", g.user["org_id"])
            return redirect(url_for("extras.reminders_settings"))
        template = (request.form.get("reminder_template") or "").strip()[:600]
        try:
            hours = int(request.form.get("reminder_hours_before", "24"))
            port = int(request.form.get("smtp_port", "587"))
            if not 1 <= hours <= 168 or port not in (25, 465, 587, 2525):
                raise ValueError
        except ValueError:
            flash("Horas de anticipación (1–168) o puerto no válidos.", "error")
            return redirect(url_for("extras.reminders_settings"))
        if not template or "{fecha}" not in template or "{hora}" not in template:
            flash("El mensaje debe incluir al menos {fecha} y {hora}.", "error")
            return redirect(url_for("extras.reminders_settings"))
        host = (request.form.get("smtp_host") or "").strip()[:120] or "smtp.gmail.com"
        user = (request.form.get("smtp_user") or "").strip()[:200] or None
        new_pw = (request.form.get("smtp_password") or "").replace(" ", "")
        enc = current_app.config["GM_FERNET"].encrypt(new_pw.encode()).decode() if new_pw else s["smtp_password_enc"]
        enabled = int(request.form.get("reminders_enabled") == "1")
        if enabled and (not user or not enc):
            flash("Para activar los recordatorios por correo, configure la cuenta y la contraseña de aplicación.", "error")
            enabled = 0
        with write_tx(db):
            db.execute("UPDATE clinic_settings SET reminders_enabled = ?, reminder_hours_before = ?, smtp_host = ?, smtp_port = ?, smtp_user = ?,"
                       " smtp_password_enc = ?, reminder_template = ?, updated_at = ?, updated_by = ?, version = version + 1 WHERE org_id = ?",
                       (enabled, hours, host, port, user, enc, template, utcnow(), g.user["id"], g.user["org_id"]))
            audit("recordatorios_configurados", "ajustes", g.user["org_id"], {"activos": bool(enabled)}, db=db)
        flash("Configuración de recordatorios guardada.", "ok")
        return redirect(url_for("extras.reminders_settings"))
    log = db.execute("SELECT r.*, a.starts_at, p.first_names, p.last_names FROM appointment_reminders r JOIN appointments a ON a.id = r.appointment_id"
                     " JOIN patients p ON p.id = a.patient_id WHERE a.org_id = ? ORDER BY r.last_at DESC LIMIT 50", (g.user["org_id"],)).fetchall()
    sample = R.render(s["reminder_template"], s, "María", (datetime.now(timezone.utc) + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ"))
    return render_template("extras/recordatorios.html", s=s, log=log, sample=sample, has_pw=bool(s["smtp_password_enc"]))


@bp.route("/agenda/recordatorios")
@require("agenda.ver")
def reminders_today():
    """Citas próximas con su estado de recordatorio y botón de WhatsApp (envío manual, gratuito)."""
    db = get_db()
    s = clinic_settings()
    hours = int(request.args.get("horas") or 48)
    now = datetime.now(timezone.utc)
    rows = db.execute(
        "SELECT a.*, p.first_names, p.last_names, p.phone, p.email, p.reminder_channel, p.reminder_consent_at,"
        " (SELECT status FROM appointment_reminders r WHERE r.appointment_id = a.id AND r.channel = 'correo') AS mail_status,"
        " (SELECT detail FROM appointment_reminders r WHERE r.appointment_id = a.id AND r.channel = 'correo') AS mail_detail,"
        " (SELECT status FROM appointment_reminders r WHERE r.appointment_id = a.id AND r.channel = 'whatsapp') AS wa_status"
        " FROM appointments a JOIN patients p ON p.id = a.patient_id WHERE a.org_id = ? AND a.status IN ('solicitada','confirmada')"
        " AND a.starts_at > ? AND a.starts_at <= ? ORDER BY a.starts_at",
        (g.user["org_id"], now.strftime("%Y-%m-%dT%H:%M:%SZ"), (now + timedelta(hours=min(max(hours, 1), 336))).strftime("%Y-%m-%dT%H:%M:%SZ"))).fetchall()
    resp = make_response(render_template("extras/recordatorios_agenda.html", rows=rows, s=s, hours=hours))
    # El botón de WhatsApp envía un formulario que redirige a wa.me: se permite solo en esta pantalla.
    resp.headers["Content-Security-Policy"] = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
                                               "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; object-src 'none'; "
                                               "form-action 'self' https://wa.me https://api.whatsapp.com")
    return resp


@bp.route("/agenda/cita/<appt_id>/whatsapp", methods=["POST"])
@require("agenda.editar")
def whatsapp(appt_id):
    if not re.fullmatch(r"[0-9a-f]{32}", appt_id or ""):
        abort(404)
    db = get_db()
    a = db.execute("SELECT a.*, p.first_names, p.phone, p.reminder_channel, p.reminder_consent_at FROM appointments a JOIN patients p ON p.id = a.patient_id"
                   " WHERE a.id = ? AND a.org_id = ?", (appt_id, g.user["org_id"])).fetchone() or abort(404)
    if a["reminder_channel"] != "whatsapp" or not a["reminder_consent_at"]:
        abort(409, description="El paciente no autorizó recordatorios por WhatsApp. Regístrelo en su ficha.")
    s = clinic_settings()
    link = R.whatsapp_link(a["phone"], s["phone_prefix"], R.render(s["reminder_template"], s, a["first_names"], a["starts_at"]))
    if not link:
        abort(409, description="El paciente no tiene un teléfono válido.")
    R.record(db, a["id"], "whatsapp", "abierto_en_whatsapp", user_id=g.user["id"])
    audit("recordatorio_whatsapp_abierto", "cita", a["id"])
    return redirect(link)


# ------------------------------------------------------------------------------------------------ logos (hasta 3) y firma
ASSET_KINDS = ("logo", "logo2", "logo3", "firma")
@bp.route("/ajustes/imagenes", methods=["POST"])
@require("ajustes.editar")
def assets_upload():
    kind = request.form.get("kind")
    if kind not in ASSET_KINDS:
        abort(400)
    db = get_db()
    lh = _form_letterhead()
    if lh and kind == "firma":
        abort(400)                     # la firma es del médico, no de la clínica
    back = _back_to(lh)
    if request.form.get("remove") == "1":
        with write_tx(db):
            if lh:
                db.execute("DELETE FROM letterhead_assets WHERE letterhead_id = ? AND kind = ?", (lh["id"], kind))
            else:
                db.execute("DELETE FROM clinic_assets WHERE org_id = ? AND kind = ?", (g.user["org_id"], kind))
            audit(f"{kind}_eliminado", "ajustes", g.user["org_id"], {"clinica": lh["name"] if lh else "principal"}, db=db)
        flash("Imagen quitada.", "ok")
        return redirect(back)
    up = request.files.get("imagen")
    data = up.read(2 * 1024 * 1024 + 1) if up else b""
    mime, _ext, err = validate_file(data)
    if err or mime not in ("image/png", "image/jpeg") or len(data) > 2 * 1024 * 1024:
        flash(err or "Use una imagen PNG o JPG de máximo 2 MB.", "error")
        return redirect(back)
    enc = current_app.config["GM_FERNET"].encrypt(data)
    with write_tx(db):
        if lh:
            db.execute("INSERT INTO letterhead_assets(letterhead_id, kind, mime, data_enc, updated_at, updated_by) VALUES (?,?,?,?,?,?)"
                       " ON CONFLICT(letterhead_id, kind) DO UPDATE SET mime = excluded.mime, data_enc = excluded.data_enc,"
                       " updated_at = excluded.updated_at, updated_by = excluded.updated_by",
                       (lh["id"], kind, mime, enc, utcnow(), g.user["id"]))
        else:
            db.execute("INSERT INTO clinic_assets(org_id, kind, mime, data_enc, updated_at, updated_by) VALUES (?,?,?,?,?,?)"
                       " ON CONFLICT(org_id, kind) DO UPDATE SET mime = excluded.mime, data_enc = excluded.data_enc,"
                       " updated_at = excluded.updated_at, updated_by = excluded.updated_by",
                       (g.user["org_id"], kind, mime, enc, utcnow(), g.user["id"]))
        audit(f"{kind}_cargado", "ajustes", g.user["org_id"], {"clinica": lh["name"] if lh else "principal"}, db=db)
    flash(f"Imagen guardada para «{lh['name']}». Saldrá en los informes de endoscopia en los que elija esa clínica." if lh else
          "Imagen guardada. Aparecerá en el informe de endoscopia, recetas, órdenes y documentos.", "ok")
    return redirect(back)


def _form_letterhead():
    """Clínica extra indicada en el formulario o en la dirección (?membrete=…); 404 si no es de esta organización."""
    lh_id = request.values.get("membrete") or None
    if not lh_id:
        return None
    return get_letterhead(g.user["org_id"], lh_id) or abort(404)


def _back_to(lh):
    return (url_for("settings.clinic", membrete=lh["id"]) if lh else url_for("settings.clinic")) + "#imagenes"


@bp.route("/ajustes/clinicas", methods=["POST"])
@require("ajustes.editar")
def letterhead_save():
    """Agregar, renombrar, desactivar o reactivar una clínica con sus propios logos (v0.32)."""
    db = get_db()
    action = request.form.get("action")
    name = " ".join((request.form.get("name") or "").split())[:120]
    if action == "crear":
        if not name:
            flash("Escriba el nombre de la clínica u hospital.", "error")
            return redirect(url_for("settings.clinic") + "#imagenes")
        lid = new_id()
        with write_tx(db):
            db.execute("INSERT INTO letterheads(id, org_id, name, created_at, created_by, updated_at) VALUES (?,?,?,?,?,?)",
                       (lid, g.user["org_id"], name, utcnow(), g.user["id"], utcnow()))
            audit("clinica_logos_creada", "ajustes", g.user["org_id"], {"clinica": name}, db=db)
        flash(f"Clínica «{name}» agregada. Ahora cargue sus logos.", "ok")
        return redirect(url_for("settings.clinic", membrete=lid) + "#imagenes")
    lh = _form_letterhead() or abort(400)
    with write_tx(db):
        if action == "renombrar" and name:
            db.execute("UPDATE letterheads SET name = ?, updated_at = ? WHERE id = ?", (name, utcnow(), lh["id"]))
        elif action in ("desactivar", "activar"):
            db.execute("UPDATE letterheads SET active = ?, updated_at = ? WHERE id = ?", (1 if action == "activar" else 0, utcnow(), lh["id"]))
        else:
            abort(400)
        audit(f"clinica_logos_{action}", "ajustes", g.user["org_id"], {"clinica": lh["name"], "nombre_nuevo": name or None}, db=db)
    flash({"renombrar": "Nombre guardado.", "desactivar": f"«{lh['name']}» ya no aparece en el menú de los informes nuevos "
           "(los informes que ya la usan la conservan).", "activar": f"«{lh['name']}» vuelve a aparecer en el menú."}[action], "ok")
    return redirect(url_for("settings.clinic", membrete=lh["id"]) + "#imagenes")


@bp.route("/ajustes/logos-posicion", methods=["POST"])
@require("ajustes.editar")
def logos_layout():
    """Guarda dónde va cada logo (izquierda / centro / derecha) y el tamaño (v0.28.0)."""
    from .pdf import LOGO_OFFSET_MAX, LOGO_POSITIONS, LOGO_SIZES
    db = get_db()
    lh = _form_letterhead()
    if request.form.get("action") == "automatico":
        value = None
    else:
        lay = {}
        for k in ("logo", "logo2", "logo3"):
            pos, size = request.form.get(f"pos-{k}"), request.form.get(f"size-{k}") or request.form.get("size") or "grande"
            if pos not in LOGO_POSITIONS or size not in LOGO_SIZES:
                abort(400)
            lay[k], lay[f"{k}_size"] = pos, size
            for ax in ("dx", "dy"):
                try:
                    v = round(float((request.form.get(f"{ax}-{k}") or "0").replace(",", ".")), 1)
                except ValueError:
                    abort(400)
                lay[f"{k}_{ax}"] = max(-LOGO_OFFSET_MAX, min(LOGO_OFFSET_MAX, v))
        value = json.dumps(lay)
    with write_tx(db):
        if lh:
            db.execute("UPDATE letterheads SET logo_layout = ?, updated_at = ? WHERE id = ?", (value, utcnow(), lh["id"]))
        else:
            db.execute("UPDATE clinic_settings SET logo_layout = ?, updated_at = ?, updated_by = ?, version = version + 1 WHERE org_id = ?",
                       (value, utcnow(), g.user["id"], g.user["org_id"]))
        audit("logos_posicion", "ajustes", g.user["org_id"], {"posicion": value, "clinica": lh["name"] if lh else "principal"}, db=db)
    if request.form.get("action") == "ver":
        st = db.execute("SELECT report_style FROM clinic_settings WHERE org_id = ?", (g.user["org_id"],)).fetchone()[0]
        return redirect(url_for("settings.report_style_sample", estilo=st, membrete=lh["id"] if lh else None))
    flash("Colocación de los logos guardada." if value else "Logos en colocación automática.", "ok")
    return redirect(_back_to(lh))


@bp.route("/ajustes/imagenes/<kind>")
@require("ajustes.editar")
def assets_view(kind):
    if kind not in ASSET_KINDS:
        abort(404)
    lh = _form_letterhead()
    if lh:
        r = get_db().execute("SELECT mime FROM letterhead_assets WHERE letterhead_id = ? AND kind = ?", (lh["id"], kind)).fetchone() or abort(404)
    else:
        r = get_db().execute("SELECT mime FROM clinic_assets WHERE org_id = ? AND kind = ?", (g.user["org_id"], kind)).fetchone() or abort(404)
    resp = make_response(load_assets(g.user["org_id"], lh["id"] if lh else None)[kind])
    resp.headers["Content-Type"] = r["mime"]
    return resp


# ------------------------------------------------------------------------------------------------ horarios y bloqueos
@bp.route("/ajustes/horarios", methods=["GET", "POST"])
@require("ajustes.editar")
def schedules():
    db = get_db()
    org = g.user["org_id"]
    pracs = db.execute("SELECT id, full_name FROM users WHERE org_id = ? AND is_practitioner = 1 AND active = 1 ORDER BY full_name", (org,)).fetchall()
    pids = {p["id"] for p in pracs}
    if request.method == "POST":
        action = request.form.get("action")
        with write_tx(db):
            if action == "horario":
                uid = request.form.get("user_id")
                days = [int(d) for d in request.form.getlist("weekday") if d.isdigit() and 0 <= int(d) <= 6]
                st, en = request.form.get("start_time", ""), request.form.get("end_time", "")
                if uid not in pids or not days or not re.fullmatch(r"\d\d:\d\d", st) or not re.fullmatch(r"\d\d:\d\d", en) or en <= st:
                    abort(400, description="Elija profesional, días y un horario válido (fin posterior al inicio).")
                for d in days:
                    db.execute("INSERT INTO practitioner_schedules(id, org_id, user_id, weekday, start_time, end_time) VALUES (?,?,?,?,?,?)",
                               (new_id(), org, uid, d, st, en))
                audit("horario_agregado", "usuario", uid, {"dias": days, "de": st, "a": en}, db=db)
            elif action == "quitar_horario":
                db.execute("DELETE FROM practitioner_schedules WHERE id = ? AND org_id = ?", (request.form.get("id"), org))
                audit("horario_quitado", "ajustes", org, db=db)
            elif action == "bloqueo":
                uid = request.form.get("user_id") or None
                if uid and uid not in pids:
                    abort(400)
                try:
                    sd, ed = date.fromisoformat(request.form.get("start_date", "")), date.fromisoformat(request.form.get("end_date", ""))
                    if ed < sd:
                        raise ValueError
                except ValueError:
                    abort(400, description="Fechas de bloqueo no válidas.")
                bid = new_id()
                db.execute("INSERT INTO schedule_blocks(id, org_id, user_id, start_date, end_date, reason, created_by, created_at) VALUES (?,?,?,?,?,?,?,?)",
                           (bid, org, uid, sd.isoformat(), ed.isoformat(), (request.form.get("reason") or "").strip()[:200] or None, g.user["id"], utcnow()))
                audit("bloqueo_agregado", "ajustes", bid, db=db)
            elif action == "quitar_bloqueo":
                db.execute("DELETE FROM schedule_blocks WHERE id = ? AND org_id = ?", (request.form.get("id"), org))
                audit("bloqueo_quitado", "ajustes", org, db=db)
            else:
                abort(400)
        flash("Cambios guardados.", "ok")
        return redirect(url_for("extras.schedules"))
    sched = db.execute("SELECT s.*, u.full_name FROM practitioner_schedules s JOIN users u ON u.id = s.user_id WHERE s.org_id = ?"
                       " ORDER BY u.full_name, s.weekday, s.start_time", (org,)).fetchall()
    blocks = db.execute("SELECT b.*, u.full_name FROM schedule_blocks b LEFT JOIN users u ON u.id = b.user_id WHERE b.org_id = ? AND b.end_date >= ?"
                        " ORDER BY b.start_date", (org, local_today().isoformat())).fetchall()
    return render_template("extras/horarios.html", pracs=pracs, sched=sched, blocks=blocks, WEEKDAYS=WEEKDAYS)


def availability_problems(db, org_id, practitioner_id, start_utc: datetime, end_utc: datetime):
    """Devuelve (bloqueo, fuera_de_horario). El bloqueo impide agendar; fuera de horario solo pide confirmación."""
    tz = clinic_tz()
    ls, le = start_utc.astimezone(tz), end_utc.astimezone(tz)
    block = db.execute("SELECT * FROM schedule_blocks WHERE org_id = ? AND (user_id IS NULL OR user_id = ?) AND start_date <= ? AND end_date >= ?",
                       (org_id, practitioner_id, le.date().isoformat(), ls.date().isoformat())).fetchone()
    rows = db.execute("SELECT * FROM practitioner_schedules WHERE user_id = ? AND weekday = ?", (practitioner_id, ls.weekday())).fetchall()
    has_any = db.execute("SELECT 1 FROM practitioner_schedules WHERE user_id = ? LIMIT 1", (practitioner_id,)).fetchone()
    outside = False
    if has_any:
        st, en = ls.strftime("%H:%M"), le.strftime("%H:%M")
        outside = ls.date() != le.date() or not any(r["start_time"] <= st and en <= r["end_time"] for r in rows)
    return block, outside


def day_blocks(db, org_id, d: date, practitioner_id=None):
    sql = ("SELECT b.*, u.full_name FROM schedule_blocks b LEFT JOIN users u ON u.id = b.user_id WHERE b.org_id = ? AND b.start_date <= ?"
           " AND b.end_date >= ?")
    params = [org_id, d.isoformat(), d.isoformat()]
    if practitioner_id:
        sql += " AND (b.user_id IS NULL OR b.user_id = ?)"
        params.append(practitioner_id)
    return db.execute(sql, params).fetchall()
