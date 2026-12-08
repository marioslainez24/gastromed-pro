-- GastroMed Pro · Migración 0027 · v0.33.0: estudios de elastografía de transición (FibroScan) con interpretación según guías.
-- Inmutables una vez emitidos: solo se pueden anular con motivo. `data` = parámetros del equipo (JSON); `result` = interpretación
-- calculada al emitir (JSON, con fuentes); `conclusion` = texto revisado por el médico.
CREATE TABLE elastography_studies (
  id             TEXT PRIMARY KEY,
  org_id         TEXT NOT NULL REFERENCES organizations(id),
  patient_id     TEXT NOT NULL REFERENCES patients(id),
  performed_on   TEXT NOT NULL,
  data           TEXT NOT NULL,
  result         TEXT NOT NULL,
  conclusion     TEXT NOT NULL,
  author_id      TEXT NOT NULL REFERENCES users(id),
  issued_at      TEXT NOT NULL,
  content_sha256 TEXT NOT NULL,
  letterhead_id  TEXT REFERENCES letterheads(id),
  status         TEXT NOT NULL DEFAULT 'emitido' CHECK (status IN ('emitido', 'anulado')),
  voided_at      TEXT,
  voided_by      TEXT REFERENCES users(id),
  void_reason    TEXT
) STRICT;
CREATE INDEX elastography_patient ON elastography_studies(patient_id, performed_on);
CREATE TRIGGER elastography_only_void BEFORE UPDATE ON elastography_studies
WHEN NOT (OLD.status = 'emitido' AND NEW.status = 'anulado' AND NEW.void_reason IS NOT NULL AND NEW.voided_by IS NOT NULL
          AND NEW.data = OLD.data AND NEW.result = OLD.result AND NEW.conclusion = OLD.conclusion
          AND NEW.patient_id = OLD.patient_id AND NEW.performed_on = OLD.performed_on AND NEW.issued_at = OLD.issued_at
          AND NEW.author_id = OLD.author_id AND NEW.content_sha256 = OLD.content_sha256
          AND COALESCE(NEW.letterhead_id, '') = COALESCE(OLD.letterhead_id, ''))
BEGIN SELECT RAISE(ABORT, 'elastografia_inmutable'); END;
CREATE TRIGGER elastography_no_delete BEFORE DELETE ON elastography_studies
BEGIN SELECT RAISE(ABORT, 'elastografias_no_se_eliminan'); END;
