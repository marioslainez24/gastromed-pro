"""Interpretación de la elastografía de transición (FibroScan®) según las guías vigentes (v0.33.0, pedido del Dr. Lainez).

Solo aplica puntos de corte PUBLICADOS en las guías citadas abajo; cada frase de la interpretación lleva su fuente. No calcula fibrosis
«F0–F4» por etiología cuando la guía no da un umbral para esa etiología: en ese caso usa solo los criterios de Baveno VII (válidos
para todas las etiologías). El médico revisa y corrige la conclusión antes de emitir la hoja.

Fuentes (verificadas el 8-dic-2026):
- BAVENO: de Franchis R et al. Baveno VII – Renewing consensus in portal hypertension. J Hepatol 2022;76:959-974.
  «Regla de 5»: <10 kPa descarta EHCAc (sin otros signos); 10–15 sugiere; >15 altamente sugestivo. HTPCS: ≥25 kPa (no aplica en
  obesos IMC >30 con cirrosis por MASH); ≤15 kPa + plaquetas ≥150 000 la descarta. Evitar endoscopia de tamizaje: <20 kPa y
  plaquetas >150 000. Probable HTPCS: 20–24.9 kPa con plaquetas <150 000, o 15–19.9 kPa con plaquetas <110 000
  (cotejado con BSG 2026 «rule of five» y Wong et al. Clin Mol Hepatol 2023).
- MASLD: EASL–EASD–EASO Clinical Practice Guidelines on MASLD. J Hepatol 2024;81:492-542 (tabla de pruebas no invasivas):
  LSM <8 kPa descarta fibrosis avanzada (F3); ≥12 kPa la confirma; CAP S1 248, S2 268, S3 280 dB/m (Karlas 2017).
  Coincide con AASLD 2023 (Rinella et al. Hepatology 2023;77:1797): <8 bajo riesgo, 8–12 intermedio, >12 alto riesgo.
- EASL_NIT: EASL CPG on non-invasive tests – 2021 update. J Hepatol 2021;75:659-689: ALD <8 kPa descarta fibrosis avanzada y
  ≥12–15 kPa la sugiere (repetir 1 semana después de reducir el alcohol si AST o GGT >2× LSN); CBP ≥10 kPa = fibrosis avanzada;
  CEP ≥9.5 kPa (bilirrubina normal, sin estenosis dominante) = fibrosis avanzada; CAP >275 dB/m buena sensibilidad para esteatosis;
  la exactitud del CAP con la sonda XL está cuestionada.
- BOURSIER: Boursier J et al. J Hepatol 2013;58:1030 – confiabilidad: IQR/mediana ≤30 % (o >30 % con LSM <7.1 kPa) confiable;
  >30 % con LSM ≥7.1 kPa poco confiable. Citado en la revisión de Tsochatzis (NEJM 2025): «IQR/mediana no debe superar 30 %,
  salvo valores <7 kPa».
- EASL_ALEH: EASL–ALEH CPG on non-invasive tests. J Hepatol 2015;63:237-264: 10 mediciones válidas; ayuno ≥2 h; factores que
  elevan falsamente la rigidez (hepatitis aguda / transaminasas muy elevadas, colestasis extrahepática, congestión hepática,
  ingesta reciente, consumo de alcohol).
"""
from dataclasses import dataclass, field

SOURCES = {
    "BAVENO": "Baveno VII (de Franchis R et al. J Hepatol 2022;76:959-974)",
    "MASLD": "Guía EASL–EASD–EASO de MASLD 2024 (J Hepatol 2024;81:492-542) y guía AASLD 2023 (Hepatology 2023;77:1797)",
    "EASL_NIT": "Guía EASL de pruebas no invasivas, actualización 2021 (J Hepatol 2021;75:659-689)",
    "BOURSIER": "Boursier J et al. J Hepatol 2013;58:1030 (criterios de confiabilidad)",
    "EASL_ALEH": "Guía EASL–ALEH de pruebas no invasivas 2015 (J Hepatol 2015;63:237-264)",
}

ETIOLOGIES = {
    "masld": "MASLD (hígado graso asociado a disfunción metabólica)",
    "metald": "MetALD (MASLD con consumo moderado de alcohol)",
    "ald": "Enfermedad hepática por alcohol",
    "vhb": "Hepatitis B crónica",
    "vhc": "Hepatitis C crónica",
    "cbp": "Colangitis biliar primaria",
    "cep": "Colangitis esclerosante primaria",
    "hai": "Hepatitis autoinmune",
    "otra": "Otra / no definida",
}
PROBES = {"M": "M", "XL": "XL", "S": "S (pediátrica)"}
CONFOUNDERS = {
    "transaminasas": "Hepatitis aguda o transaminasas muy elevadas",
    "colestasis": "Colestasis extrahepática (obstrucción biliar)",
    "congestion": "Congestión hepática (insuficiencia cardiaca derecha)",
    "comida": "Ingesta de alimentos en las 2 horas previas",
    "alcohol": "Consumo activo de alcohol",
}
LSM_SCALE = (2.5, 75.0)          # límites del equipo
CAP_SCALE = (100, 400)


@dataclass
class Result:
    quality: list = field(default_factory=list)       # [(texto, fuente)]
    fibrosis: list = field(default_factory=list)
    portal: list = field(default_factory=list)
    steatosis: list = field(default_factory=list)
    cautions: list = field(default_factory=list)
    summary: list = field(default_factory=list)       # conclusión sugerida (líneas)
    reliable: str = ""                                 # "muy confiable" | "confiable" | "poco confiable" | ""
    cacld: str = ""                                    # "descartada" | "zona gris" | "probable" | ""
    csph: str = ""                                     # "descartada" | "probable" | "presente" | "zona gris" | ""
    cap_grade: str = ""                                # "S0".."S3"
    iqr_ratio: float | None = None

    def as_dict(self):
        return {k: getattr(self, k) for k in ("quality", "fibrosis", "portal", "steatosis", "cautions", "summary", "reliable",
                                               "cacld", "csph", "cap_grade", "iqr_ratio")}


def _f(x):
    return f"{x:.1f}".replace(".", ",") if x is not None else "—"


def _plt_txt(p):
    return f"{int(round(p * 1000)):,}".replace(",", " ") + "/µL"


def interpret(d: dict) -> Result:
    """d: lsm (kPa), iqr (kPa), valid (n), success (%), cap (dB/m), probe, etiology, plt (×10³/µL), bmi, fasting (bool),
    confounders (lista), ast_ggt_2x (bool, para alcohol), bili_normal (bool, CEP), no_stenosis (bool, CEP)."""
    r = Result()
    lsm, iqr, cap = d.get("lsm"), d.get("iqr"), d.get("cap")
    plt, bmi, et = d.get("plt"), d.get("bmi"), d.get("etiology") or "otra"

    # ---- calidad ------------------------------------------------------------------------------------------------------------
    if lsm is not None and iqr is not None and lsm > 0:
        ratio = iqr / lsm * 100
        r.iqr_ratio = round(ratio)
        if ratio <= 10:
            r.reliable = "muy confiable"
        elif ratio <= 30 or lsm < 7.1:
            r.reliable = "confiable"
        else:
            r.reliable = "poco confiable"
        r.quality.append((f"IQR/mediana {r.iqr_ratio} %: medición {r.reliable}"
                          + (" (IQR/mediana >30 % con rigidez ≥7,1 kPa; conviene repetir el estudio)." if r.reliable == "poco confiable" else "."),
                          "BOURSIER"))
    if d.get("valid") is not None and d["valid"] < 10:
        r.quality.append((f"Solo {d['valid']} mediciones válidas (se recomiendan 10).", "EASL_ALEH"))
    if d.get("fasting") is False:
        r.quality.append(("Estudio sin ayuno de al menos 2 horas: la comida puede elevar la rigidez.", "EASL_ALEH"))
    for c in d.get("confounders") or []:
        if c in CONFOUNDERS:
            r.cautions.append((f"{CONFOUNDERS[c]}: puede elevar falsamente la rigidez hepática; interpretar con cautela.", "EASL_ALEH"))

    # ---- fibrosis según la etiología ------------------------------------------------------------------------------------------
    if lsm is not None:
        if et in ("masld", "metald"):
            if lsm < 8:
                r.fibrosis.append((f"Rigidez {_f(lsm)} kPa (<8): descarta fibrosis avanzada; riesgo bajo de eventos hepáticos.", "MASLD"))
                r.summary.append("Riesgo bajo de fibrosis avanzada.")
            elif lsm < 12:
                r.fibrosis.append((f"Rigidez {_f(lsm)} kPa (8 a <12): zona intermedia; no confirma ni descarta fibrosis avanzada. "
                                   "Las guías sugieren completar la evaluación (otra prueba no invasiva o referencia a hepatología).", "MASLD"))
                r.summary.append("Riesgo intermedio de fibrosis avanzada (zona gris).")
            else:
                r.fibrosis.append((f"Rigidez {_f(lsm)} kPa (≥12): compatible con fibrosis avanzada (riesgo alto).", "MASLD"))
                r.summary.append("Hallazgo compatible con fibrosis avanzada (riesgo alto).")
        elif et == "ald":
            if lsm < 8:
                r.fibrosis.append((f"Rigidez {_f(lsm)} kPa (<8): descarta fibrosis avanzada.", "EASL_NIT"))
                r.summary.append("Sin fibrosis avanzada.")
            elif lsm < 12:
                r.fibrosis.append((f"Rigidez {_f(lsm)} kPa (8 a <12): zona intermedia para fibrosis avanzada.", "EASL_NIT"))
                r.summary.append("Rigidez en zona intermedia.")
            else:
                r.fibrosis.append((f"Rigidez {_f(lsm)} kPa (≥12): sugiere fibrosis avanzada (alta especificidad a partir de 12–15 kPa).",
                                   "EASL_NIT"))
                r.summary.append("Hallazgo sugestivo de fibrosis avanzada.")
            if d.get("ast_ggt_2x") and lsm >= 8:
                r.cautions.append(("AST o GGT mayores de 2 veces el límite superior: repetir la elastografía 1 semana después de reducir "
                                   "el consumo de alcohol.", "EASL_NIT"))
        elif et == "cbp":
            r.fibrosis.append(((f"Rigidez {_f(lsm)} kPa (≥10): diagnóstica de fibrosis avanzada en colangitis biliar primaria."
                                if lsm >= 10 else f"Rigidez {_f(lsm)} kPa (<10): no alcanza el umbral de fibrosis avanzada en CBP."),
                               "EASL_NIT"))
            r.summary.append("Fibrosis avanzada." if lsm >= 10 else "Sin criterio de fibrosis avanzada.")
        elif et == "cep":
            if lsm >= 9.5:
                ok = d.get("bili_normal") and d.get("no_stenosis")
                r.fibrosis.append((f"Rigidez {_f(lsm)} kPa (≥9,5): " + ("indica fibrosis avanzada (bilirrubina normal, sin estenosis dominante)."
                                   if ok else "sugiere fibrosis avanzada solo si la bilirrubina es normal y no hay estenosis dominante "
                                   "(confirmar estos datos)."), "EASL_NIT"))
                r.summary.append("Fibrosis avanzada probable." if ok else "Rigidez elevada en CEP (confirmar bilirrubina y estenosis).")
            else:
                r.fibrosis.append((f"Rigidez {_f(lsm)} kPa (<9,5): no alcanza el umbral de fibrosis avanzada en CEP.", "EASL_NIT"))
                r.summary.append("Sin criterio de fibrosis avanzada.")
        else:
            r.fibrosis.append(("Para esta etiología la hoja no aplica un umbral propio de fibrosis; se interpreta con los criterios de "
                               "enfermedad hepática crónica avanzada compensada (EHCAc) de Baveno VII, válidos para todas las etiologías.",
                               "BAVENO"))

        # ---- EHCAc (Baveno VII, todas las etiologías) --------------------------------------------------------------------------
        if lsm < 10:
            r.cacld = "descartada"
            r.fibrosis.append((f"Rigidez <10 kPa: descarta enfermedad hepática crónica avanzada compensada (EHCAc), si no hay otros "
                               "signos clínicos o de imagen.", "BAVENO"))
        elif lsm < 15:
            r.cacld = "zona gris"
            r.fibrosis.append(("Rigidez 10 a <15 kPa: sugestiva de EHCAc (zona gris); conviene confirmar con otras pruebas.", "BAVENO"))
        else:
            r.cacld = "probable"
            r.fibrosis.append(("Rigidez ≥15 kPa: altamente sugestiva de EHCAc.", "BAVENO"))
        if et not in ("masld", "metald", "ald", "cbp", "cep"):
            r.summary.append({"descartada": "Sin datos de enfermedad hepática crónica avanzada.",
                              "zona gris": "Rigidez en zona gris para enfermedad hepática crónica avanzada.",
                              "probable": "Enfermedad hepática crónica avanzada compensada probable."}[r.cacld])

        # ---- hipertensión portal clínicamente significativa (HTPCS) --------------------------------------------------------------
        obese_mash = et in ("masld", "metald") and bmi is not None and bmi > 30
        if lsm >= 10:
            if lsm >= 25:
                if obese_mash:
                    r.csph = "zona gris"
                    r.portal.append(("Rigidez ≥25 kPa, pero el criterio de Baveno VII para HTPCS no aplica en obesos (IMC >30) con "
                                     "MASLD: valorar con otras pruebas.", "BAVENO"))
                else:
                    r.csph = "presente"
                    r.portal.append(("Rigidez ≥25 kPa: hipertensión portal clínicamente significativa (HTPCS) muy probable. Baveno VII "
                                     "recomienda valorar betabloqueador no selectivo (carvedilol) para prevenir descompensación.", "BAVENO"))
            elif plt is not None and lsm <= 15 and plt >= 150:
                r.csph = "descartada"
                r.portal.append((f"Rigidez ≤15 kPa y plaquetas {_plt_txt(plt)} (≥150 000): descarta HTPCS.", "BAVENO"))
            elif plt is not None and ((20 <= lsm < 25 and plt < 150) or (15 <= lsm < 20 and plt < 110)):
                r.csph = "probable"
                r.portal.append((f"Rigidez {_f(lsm)} kPa con plaquetas {_plt_txt(plt)}: alta probabilidad de HTPCS (regla de 5).", "BAVENO"))
            elif plt is None:
                r.csph = ""
                r.portal.append(("Sin recuento de plaquetas no se puede aplicar la regla de 5 para hipertensión portal.", "BAVENO"))
            else:
                r.csph = "zona gris"
                r.portal.append(("Zona gris para HTPCS según Baveno VII (no se descarta ni se confirma).", "BAVENO"))
            if plt is not None:
                if lsm < 20 and plt > 150:
                    r.portal.append(("Rigidez <20 kPa y plaquetas >150 000: riesgo muy bajo de várices que requieran tratamiento; puede "
                                     "evitarse la endoscopia de tamizaje (repetir elastografía y plaquetas cada año).", "BAVENO"))
                else:
                    r.portal.append(("No cumple criterios para evitar la endoscopia de tamizaje de várices.", "BAVENO"))
            if r.csph in ("presente", "probable"):
                r.summary.append("Hipertensión portal clínicamente significativa " + ("probable." if r.csph == "probable" else "muy probable."))
            elif r.csph == "descartada":
                r.summary.append("Sin hipertensión portal clínicamente significativa.")

    # ---- esteatosis (CAP) ------------------------------------------------------------------------------------------------------
    if cap is not None:
        if cap < 248:
            r.cap_grade, txt = "S0", "sin esteatosis significativa (S0)"
        elif cap < 268:
            r.cap_grade, txt = "S1", "esteatosis leve (S1)"
        elif cap < 280:
            r.cap_grade, txt = "S2", "esteatosis moderada (S2)"
        else:
            r.cap_grade, txt = "S3", "esteatosis severa (S3)"
        r.steatosis.append((f"CAP {int(round(cap))} dB/m: {txt}. Puntos de corte S1 248, S2 268 y S3 280 dB/m.", "MASLD"))
        if d.get("probe") == "XL":
            r.steatosis.append(("Con la sonda XL la exactitud del CAP para graduar la esteatosis está cuestionada.", "EASL_NIT"))
        r.summary.append(txt[0].upper() + txt[1:] + " por CAP.")

    if r.reliable == "poco confiable":
        r.summary.insert(0, "Medición poco confiable (IQR/mediana >30 %): resultado a confirmar.")
    return r


def suggested_conclusion(r: Result) -> str:
    return "\n".join(r.summary)
