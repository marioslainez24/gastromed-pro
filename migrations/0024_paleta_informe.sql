-- GastroMed Pro · Migración 0024 · v0.31.0: paleta de colores del informe de endoscopia (pedido del Dr. Lainez, 8-dic-2026)
-- El programa valida el nombre (pdf.REPORT_PALETTES); un valor desconocido se imprime con la paleta verde de siempre.
ALTER TABLE clinic_settings ADD COLUMN report_palette TEXT NOT NULL DEFAULT 'verde' CHECK (length(report_palette) BETWEEN 1 AND 30);
