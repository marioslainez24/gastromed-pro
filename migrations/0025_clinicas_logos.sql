-- GastroMed Pro · Migración 0025 · v0.32.0: varias clínicas, cada una con sus logos (pedido del Dr. Lainez, 8-dic-2026).
-- «Mi clínica (principal)» sigue usando clinic_assets / clinic_settings.logo_layout; cada clínica extra tiene aquí sus logos y su
-- colocación. En cada informe de endoscopia se elige la clínica (procedures.data.letterhead = id; vacío = principal).
-- Las clínicas no se borran (informes viejos las siguen usando): se desactivan.
CREATE TABLE letterheads (
  id           TEXT PRIMARY KEY,
  org_id       TEXT NOT NULL REFERENCES organizations(id),
  name         TEXT NOT NULL CHECK (length(name) BETWEEN 1 AND 120),
  logo_layout  TEXT,
  active       INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1)),
  created_at   TEXT NOT NULL,
  created_by   TEXT NOT NULL REFERENCES users(id),
  updated_at   TEXT NOT NULL
) STRICT;
CREATE INDEX letterheads_org ON letterheads(org_id, active, name);
CREATE TABLE letterhead_assets (
  letterhead_id TEXT NOT NULL REFERENCES letterheads(id),
  kind          TEXT NOT NULL CHECK (kind IN ('logo', 'logo2', 'logo3')),
  mime          TEXT NOT NULL,
  data_enc      BLOB NOT NULL,
  updated_at    TEXT NOT NULL,
  updated_by    TEXT NOT NULL REFERENCES users(id),
  PRIMARY KEY (letterhead_id, kind)
) STRICT;
