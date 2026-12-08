"""Tipos de consulta de ejemplo (v0.33.0, pedido del Dr. Lainez: «control de reflujo», «control de cirrosis», «postendoscopia»).

Son GUÍAS de lo que se pregunta en cada control: espacios «____» para completar, sin hallazgos ni diagnósticos inventados. Se guardan
como plantillas de nota normales (tabla note_templates) para que el médico las corrija, renombre o desactive en Ajustes → Frases y
plantillas. Al crear una nota se elige el tipo y la nota sale con su texto (solo en los campos vacíos).
"""

EXAMPLES = [
    ("Control de reflujo (ERGE)", {
        "motivo": "Control de enfermedad por reflujo gastroesofágico.",
        "hea": ("Paciente en seguimiento por ERGE. Tratamiento actual: ____ desde ____. Adherencia: ____.\n"
                "Pirosis: ____ (veces por semana: ____). Regurgitación: ____. Síntomas nocturnos: ____.\n"
                "Disfagia / odinofagia: ____. Síntomas extraesofágicos (tos, disfonía, carraspeo): ____.\n"
                "Signos de alarma (pérdida de peso, sangrado, anemia, vómitos persistentes): ____.\n"
                "Medidas generales (peso, cenar temprano, elevar cabecera, alimentos desencadenantes): ____."),
        "plan": ("Tratamiento: ____.\nMedidas generales revisadas con el paciente: ____.\nEstudios: ____.\nPróximo control: ____."),
    }),
    ("Control de cirrosis", {
        "motivo": "Control de cirrosis hepática.",
        "hea": ("Cirrosis de etiología ____ en seguimiento. Child-Pugh: ____ · MELD: ____.\n"
                "Descompensaciones desde el último control (ascitis, encefalopatía, sangrado, infecciones): ____.\n"
                "Ascitis / edema y diuréticos: ____. Peso actual: ____ (anterior: ____).\n"
                "Encefalopatía (sueño, confusión, temblor) y hábito intestinal: ____.\n"
                "Sangrado digestivo / melena: ____. Prevención de sangrado por várices (betabloqueador / ligadura): ____.\n"
                "Alcohol: ____. Medicamentos nuevos (AINE, sedantes, otros): ____.\n"
                "Último ultrasonido y AFP (vigilancia de hepatocarcinoma): ____. Última endoscopia: ____.\n"
                "Vacunas (hepatitis A y B, neumococo, influenza): ____."),
        "plan": ("Laboratorios: ____.\nVigilancia de hepatocarcinoma: próximo ultrasonido ____.\nVárices: ____.\n"
                 "Nutrición y sal: ____.\nPróximo control: ____."),
    }),
    ("Control postendoscopia", {
        "motivo": "Control posterior a ____ (endoscopia / colonoscopia) del ____.",
        "hea": ("Estudio realizado el ____. Hallazgos principales: ____.\nResultado de biopsias / patología: ____.\n"
                "Síntomas desde el estudio: ____. Molestias tras el procedimiento (dolor, sangrado, fiebre): ____.\n"
                "Tratamiento indicado tras el estudio y respuesta: ____."),
        "plan": ("Resultado explicado al paciente: ____.\nTratamiento: ____.\nPróximo estudio de control o vigilancia: ____.\n"
                 "Próximo control: ____."),
    }),
]
