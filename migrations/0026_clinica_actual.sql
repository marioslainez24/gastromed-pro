-- GastroMed Pro · Migración 0026 · v0.33.0: «clínica actual» de cada usuario (pedido del Dr. Lainez, 8-dic-2026).
-- Las recetas, órdenes y documentos nuevos guardan la clínica con la que se hicieron, y su PDF sale con los logos de esa clínica
-- (vacío = «Mi clínica», la principal). Los registros ya emitidos quedan con la principal.
ALTER TABLE users ADD COLUMN current_letterhead TEXT REFERENCES letterheads(id);
ALTER TABLE prescriptions ADD COLUMN letterhead_id TEXT REFERENCES letterheads(id);
ALTER TABLE orders ADD COLUMN letterhead_id TEXT REFERENCES letterheads(id);
ALTER TABLE clinical_documents ADD COLUMN letterhead_id TEXT REFERENCES letterheads(id);
