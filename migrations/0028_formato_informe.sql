-- GastroMed Pro · Migración 0028 · v0.34.0: formato del informe de endoscopia (pedido del Dr. Lainez, 16-dic-2026, con dos ejemplos).
-- completo = el de siempre (con el estilo Clásico/Formal/Moderno); tabla = etiquetas a la izquierda y texto a la derecha, 2 fotos grandes
-- por fila; segmentos = franja con los datos del paciente, segmentos con títulos de color, impresión diagnóstica numerada, 4 fotos por fila.
-- El programa valida el valor (pdf.REPORT_LAYOUTS); uno desconocido se imprime como «completo».
ALTER TABLE clinic_settings ADD COLUMN report_layout TEXT NOT NULL DEFAULT 'completo' CHECK (length(report_layout) BETWEEN 1 AND 20);
