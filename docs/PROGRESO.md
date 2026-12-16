# Bitácora de progreso — GastroMed Pro

Este archivo permite continuar el trabajo en futuras conversaciones. Léalo primero.

## Decisión 30-oct-2026: Fase 4 descartada
El Dr. Lainez indicó que **no desea** las funciones administrativas y financieras (cobros, presupuestos, caja, convenios, comprobantes,
liquidaciones, inventario ni reportes financieros). No se desarrollarán salvo que él lo solicite de nuevo.
Siguiente fase disponible: Fase 5 (portal del paciente, recordatorios, teleconsulta, IA opcional) o mejoras de las fases 1–3.

## Decisión 30-oct-2026: de la Fase 5 solo recordatorios y dictado, sin servicios de pago (el dictado se quitó el 1-nov-2026)
El Dr. Lainez pidió solo recordatorios de citas (correo o WhatsApp) y dictado de notas, **sin ningún servicio de pago**: si algo cuesta,
se sustituye por una opción gratuita. Portal del paciente, reserva en línea, teleconsulta y campañas: no solicitados.

## Ideas conversadas y dejadas para más adelante (2-nov-2026, a pedido del Dr. Lainez)
- **Acceso desde fuera del consultorio:** recomendado Tailscale (red privada, sin publicar el servidor; confirmar condiciones del plan
  gratuito) + PC siempre encendida (sin suspensión, arranque automático, encendido al volver la luz, UPS). Opcional: que el programa
  impida la suspensión mientras está abierto y se agregue al inicio de Windows; mostrar la dirección de Tailscale en la ventana negra; MFA.
- **App Android:** opción A (app liviana que encuentra la PC, confía en su certificado y abre GastroMed; .apk armado en la CI) aceptable;
  opción B (programa completo sin PC) desaconsejada (dos copias, riesgo de pérdida, requiere nube).
- De la comparativa con 11 programas quedan: intervalo de vigilancia sugerido, aviso/visto bueno de patología, hoja de alta para el
  paciente con fotos, registro de enfermería, tiempos del flujo, consentimiento firmado en pantalla, cuestionario en tableta, tipos de consulta.

## Etapa 34 · 16-dic-2026 · Endoscopistas y asistentes a mano; formatos «Tabla» y «Por segmentos» (v0.34.0 · PUBLICADA 16-dic-2026 como v0.34.0-39)

- Pedido del Dr. Lainez (con captura de «Equipo, personal y técnica»): poder escribir a mano los endoscopistas y los ayudantes.
- Endoscopista 1 y 2 y Asistente 1 a 3 ya no son menús: son casillas de texto (máx. 120 letras) con **sugerencias** (`<datalist>`) de
  Ajustes → Personal de endoscopia y de los nombres usados en los últimos 300 informes (`_names_used_before`). El Endoscopista 1 sigue
  propuesto (el primero de la lista de Ajustes). Lo escrito sale tal cual en el informe y en las firmas (sin firma escaneada si no es el
  médico de Ajustes). Sin migración: se guarda igual que antes (`endoscopist`, `endoscopist_2`, `assistants_list`).
- Nota de diseño: el `<datalist>` va DESPUÉS de las filas, porque `fieldset.card > legend + *` limpia el flotado del título.
- **Formatos del informe** (pedido el mismo día, con dos informes de ejemplo: «quiero que los informes sean así»): Ajustes → Estilo del
  informe → «Formato del informe» (migración 0028 `clinic_settings.report_layout`, `pdf.REPORT_LAYOUTS`):
  - **Completo**: el de siempre (con estilo Clásico / Formal / Moderno).
  - **Tabla** (como su ejemplo 1): «DATOS DEL PACIENTE» en etiqueta/valor a dos columnas, «Endoscopista» en negrita, línea; luego cada
    parte con la etiqueta subrayada de color a la izquierda y el texto a la derecha (motivo, tipo de estudio, sedación y preparación,
    personal y equipo en negrita, alcance, cada segmento, biopsias, intervenciones, complicaciones, conclusión NUMERADA en mayúsculas,
    recomendaciones, seguimiento); fotos 2 por fila (~6 cm) con el sitio debajo; firma(s) al final.
  - **Por segmentos** (como su ejemplo 2): franja de color con paciente (APELLIDOS, Nombre en mayúsculas), edad, sexo, documento,
    expediente, premedicación/sedación, motivo, equipo, asistente(s) en negrita, fecha, atención y endoscopista(s) en negrita; títulos de
    segmento en color y mayúsculas con el texto al lado y las demás líneas como viñetas; «IMPRESIÓN DIAGNÓSTICA» numerada en negrita y
    mayúsculas; «BIOPSIA: SÍ/NO · LUGAR · FRASCOS»; fotos 4 por fila con el sitio en cursiva debajo.
  - Ambos usan los logos (de la clínica elegida), la paleta de colores, el esquema anatómico y la tabla de hallazgos si existen, adendas,
    BORRADOR y dos firmas si hay Endoscopista 2. Sin folio ni alergias. La conclusión se numera sola (quita números o viñetas que ya traiga).
- **Elegir las fotos de una vez** (pedido el mismo día: «subir las fotos y luego seleccionar todas las que queremos en el informe, de un
  solo, no 1 por 1»): la sección Imágenes es ahora UN formulario (`endo.images_bulk`, POST `/procedimientos/<id>/imagenes/guardar-todas`)
  con barra fija «☑ Marcar todas para el informe» / «☐ Quitar todas» / contador «N de M en el informe» / «💾 Guardar fotos», y en cada
  foto la casilla grande «En el informe», el sitio (sale debajo de la foto) y la leyenda; las marcas numeradas siguen. Guarda todo en una
  transacción con una auditoría. La ruta antigua por foto sigue existiendo.
- **Dibujo del órgano en «Por segmentos»** (pedido el mismo día, con su ejemplo 2): a la derecha de los hallazgos un dibujo ORIGINAL
  vectorial (`app/organ_art.py`, sin imágenes de internet) con los colores de la paleta: estómago con esófago, duodeno y lago gástrico
  (EDA); colon con ciego, apéndice, haustras y recto (colonoscopia y rectosigmoidoscopia); árbol biliar, vesícula, colédoco, duodeno en
  «C» y páncreas con su conducto (CPRE y USE). Debajo del dibujo va la PRIMERA foto marcada para el informe; las demás, 4 por fila abajo.
  Se usa `ImageAndFlowables` con `_SideBox` (la columna derecha no admite una tabla directamente).
- Pruebas: 268 pasan (`tests/test_v034.py`; se adaptaron 3 pruebas de v0.20/v0.22 que buscaban los menús). Navegador: 6 fotos subidas,
  «Marcar todas» y guardar, sin errores.

## Etapa 33 · 8-dic-2026 · Logos por clínica en todo, acceso desde fuera, tipos de consulta y FibroScan (v0.33.0 · PUBLICADA 8-dic-2026 como v0.33.0-37)

- **Clínica actual (logos en recetas y documentos):** botón «📍 <clínica>» en la barra de arriba (solo si hay clínicas agregadas): «¿Dónde
  está trabajando ahora?». Se guarda por usuario (`users.current_letterhead`). Recetas, órdenes, documentos clínicos y hojas de FibroScan
  nuevos guardan la clínica (`letterhead_id`) y su PDF sale con sus logos; «Imprimir todo» respeta la de cada papel; hojas educativas y de
  preparación usan la actual. Un informe de endoscopia nuevo propone la clínica actual. Migración 0026.
- **Acceso desde fuera del consultorio (gratis):** se verificó (8-dic-2026) que el plan gratis de Tailscale y el de ZeroTier son SOLO para
  uso no comercial; se eligió **NetBird** (plan gratis: 5 usuarios, 100 equipos; sus condiciones no lo limitan a uso personal). Ajustes →
  «Acceso desde fuera»: explicación, dirección detectada (rango 100.64.0.0/10, `app/netinfo.py`), pasos (cuenta con su Gmail, NetBird en la
  PC y en el celular), firewall y recomendaciones (usuarios sin verificación en dos pasos). El lanzador incluye la dirección privada en el
  certificado https, la muestra en la ventana negra («Desde fuera: https://100.…:8443») y en Windows evita que la PC se suspenda mientras
  el programa está abierto (`SetThreadExecutionState`). 🟡 Falta probar en su PC y celular reales.
- **Tipos de consulta:** al crear una nota, «¿Qué tipo de consulta es?» (sus plantillas). La nota sale con su texto (solo campos vacíos;
  antecedentes y motivo de preconsulta mandan) y su formato. Ajustes → Frases y plantillas: «Agregar ejemplos (reflujo, cirrosis,
  postendoscopia)» (`app/consult_types.py`, guías con «____», sin hallazgos inventados) y «＋ Nuevo tipo de consulta».
- **FibroScan** (pestaña nueva del paciente): parámetros del equipo (rigidez, IQR, mediciones válidas, éxito, CAP, IQR del CAP, sonda,
  ayuno), etiología, plaquetas/IMC/AST/ALT (tomados del expediente), factores de confusión. «Interpretar» aplica (`app/fibroscan.py`, cada
  frase con su fuente): confiabilidad de Boursier 2013 (IQR/mediana), 10 mediciones y ayuno (EASL–ALEH 2015); fibrosis en MASLD/MetALD
  (<8 / 8–12 / ≥12 kPa, EASL–EASD–EASO 2024 y AASLD 2023), alcohol (EASL 2021, repetir tras 1 semana si AST/GGT >2× LSN), CBP ≥10, CEP ≥9,5;
  Baveno VII para todas (EHCAc <10 / 10–15 / ≥15; HTPCS ≥25 —no en obesos con MASLD—, ≤15 + plaquetas ≥150 000 la descarta, regla de 5
  para probable; evitar endoscopia de tamizaje <20 y >150 000); CAP S1 248 / S2 268 / S3 280 (y aviso con sonda XL); FIB-4 si hay datos.
  El médico corrige la conclusión y emite (inmutable, huella, anular con motivo; migración 0027 `elastography_studies`). PDF: resultados
  con referencias, conclusión destacada, escalas de color de rigidez y CAP, interpretación con referencias numeradas, estudios anteriores,
  firma y bibliografía; usa el estilo y la paleta del informe y los logos de la clínica.
- Pruebas: 264 pasan (`tests/test_v033.py`: 30+ casos de referencia en cada punto de corte, flujo completo, inmutabilidad, logos por
  clínica, tipos de consulta, acceso desde fuera y certificado). Navegador sin errores. La prueba del ejecutable la corre GitHub al publicar.

## Etapa 32 · 8-dic-2026 · Varias clínicas, cada una con sus logos, y 18 paletas (v0.32.0 · PUBLICADA 8-dic-2026 dentro de v0.33.0-37)

- Pedido del Dr. Lainez: «si voy a clínicas diferentes tendré que cambiar el logo». Eligió un **menú en cada informe** (no un usuario
  por clínica).
- Ajustes → Clínica y documentos → Logos: barra «Logos de: Mi clínica (principal) · <clínicas> · ＋ Agregar clínica u hospital». Cada
  clínica tiene sus 3 logos y su propia colocación (lugar, tamaño, ▲▼◀▶) con «Guardar y ver el informe»; cambiar nombre, desactivar y
  volver a activar (no se borran: los informes que la usan la conservan). La firma es siempre la del médico (principal).
- Informe de endoscopia → «Tipo de atención y lugar» → **«Clínica (logos del informe)»** (solo aparece si hay clínicas agregadas).
  El PDF (y el envío por correo) usa los logos de la clínica elegida; un informe nuevo propone la clínica del último informe del médico.
  Recetas, órdenes y documentos siguen con los logos de «Mi clínica».
- Migración 0025: `letterheads` (nombre, colocación, activa) y `letterhead_assets` (logos cifrados). `procedures.data.letterhead`.
  `load_assets(org, letterhead)`.
- **18 paletas de colores** (pedido el mismo día: «unas 15 mínimo»): a las 6 de la v0.31 se suman Azul marino con títulos naranja, Azul
  marino y dorado, Azul cielo, Turquesa, Verde bosque, Verde oliva, Terracota, Rojo coral, Café, Fucsia, Negro y dorado, Gris grafito con
  títulos turquesa (`pdf._MORE`; fondos claros calculados con `_mix`). Prueba de contraste: títulos ≥ 4.5:1 sobre blanco y texto de la franja ≥ 4.5:1.
- Pruebas: 258 pasan (`tests/test_v032.py`: colores de los logos en el PDF según la clínica, id ajeno rechazado, desactivar, ejemplo, paletas);
  navegador sin errores (capturas en la conversación).

## Etapa 31 · 8-dic-2026 · Informes con más espacio y paletas de colores (v0.31.0 · PUBLICADA 8-dic-2026 como v0.31.0-36)

- Pedido del Dr. Lainez: «todo sale muy pegado». Más espacio entre líneas en todos los documentos (interlineado 16 → 18 pt con letra 12),
  más margen dentro del recuadro del paciente, 5 mm entre secciones del informe (antes 2 mm), espacio entre cada título y su texto,
  entre los segmentos de la descripción (esófago, estómago…), en la tabla de hallazgos y 10 mm antes de la firma (para firmar con comodidad).
- Corregido un error de saltos de página: la firma (con la última sección) se iba a una página aparte aunque cupiera, porque estaba
  dentro de un bloque «mantener junto» anidado. Ahora se desanida. El informe de muestra pasó de 3 a 2 páginas aun con más espacio.
- **Colores del informe** (pedido el mismo día: «puede ser otra paleta de colores»): Ajustes → Estilo del informe → «Colores del
  informe» con 6 paletas (`pdf.REPORT_PALETTES`): Verde azulado (el de siempre), Verde azulado con títulos naranja, Azul marino, Vino,
  Morado y Gris grafito; muestra de color (SVG) y «Ver ejemplo» por paleta. Se aplican al Clásico y al Moderno (el Formal sigue en blanco
  y negro): línea y título del encabezado, franja, títulos de sección, fondo del recuadro del paciente y tabla de hallazgos. Recetas y
  demás documentos siguen en verde. Migración 0024 (`clinic_settings.report_palette`, por defecto «verde»).
- Pruebas: 256 pasan (`tests/test_v031.py`); PDF revisado en los 3 estilos y las 6 paletas. La prueba del ejecutable local no se pudo correr (el
  contenedor se renovó y la llave de licencia ya no está en la sesión); la corre GitHub al publicar.

## Etapa 30 · 7-nov-2026 · Informe: solo logos arriba y endoscopista bajo «Atención» (v0.30.0 · PUBLICADA 7-nov-2026 como v0.30.0-35)

- Pedido del Dr. Lainez: el nombre del médico arriba «está de más». Si hay logos cargados, el encabezado del informe de endoscopia lleva
  SOLO los logos (en la posición elegida en Ajustes) y debajo el título y la fecha; sin nombre, especialidad, dirección ni teléfono.
  Sin logos se mantiene el nombre (para que el informe no quede sin identificar). Los 3 estilos.
- En el recuadro del paciente, debajo de «Atención», la línea **Endoscopista: …** en negrita, solo el endoscopista 1 (el 2 sigue en su
  sección y en las firmas).
- Pruebas: 254 pasan (`tests/test_v030.py`); prueba del ejecutable correcta; PDF revisado en los 3 estilos.

## Etapa 29 · 7-nov-2026 · Espacio en disco y copias de respaldo (v0.29.0 · PUBLICADA 7-nov-2026 dentro de v0.30.0-35)

- Nueva pestaña **Ajustes → Espacio en disco**: cuánto ocupan los datos de pacientes (texto), las fotos y estudios (cifrados), los
  respaldos y cuánto queda libre en el disco, con una barra de colores; número de pacientes y promedio por expediente.
- Tabla con los 30 expedientes que más ocupan (fotos/estudios y espacio).
- **Elegir cuántas copias de respaldo se guardan:** 7, 15, 30 (recomendado) o 60, con el espacio aproximado que ocuparían. Las más viejas
  se borran solas. Migración 0023 (`clinic_settings.backup_keep`); el respaldo automático la respeta. Se audita el cambio y la consulta.
- Pruebas: 253 pasan (2 nuevas en `tests/test_v029.py`); prueba del ejecutable correcta; captura en el navegador sin errores.

## Etapa 28 · 5-nov-2026 · Elegir dónde va cada logo y su tamaño (v0.28.0 · PUBLICADA 5-nov-2026 como v0.28.0-34)

**Pedido del Dr. Lainez:** «una opción para colocar los logos».
- Ajustes → Clínica y documentos → «¿Dónde va cada logo?»: cada logo cargado en Izquierda / Centro / Derecha y Tamaño (Pequeño 18 mm,
  Mediano 26 mm, Grande 34 mm de alto en el informe; 65 % en recetas y documentos). Botones «Ver cómo queda el informe» (ejemplo
  ficticio con su estilo) y «Volver a la colocación automática». Migración 0022 `clinic_settings.logo_layout` (JSON; NULL = automático
  como en v0.27). `load_assets` pasa la colocación como `_layout`.
- PDF `_letterhead`: sin logo al centro → [logos izq.] [nombre y datos] [logos der.] (nombre centrado si hay logos a ambos lados);
  con logo al centro → fila izq./centro/der. y el nombre debajo, centrado. Varios logos en el mismo lado se ponen uno al lado del otro.
  En los 3 estilos (en Moderno los logos van arriba de la franja) y en recetas, órdenes, documentos y hojas.
- **Ajuste fino** (pedido el mismo día: «moverlo para arriba o abajo, ajustarlos a mi preferencia»): por cada logo, tamaño propio
  (Pequeño, Mediano, Grande, Muy grande 44 mm) y botones ▲ ▼ ◀ ▶ que lo mueven de 2 en 2 mm (máximo 20 mm hacia cada lado), con
  texto «4 mm arriba · 2 mm a la derecha». El movimiento no cambia el espacio que ocupa (`_Shifted`): si se mueve mucho puede tapar
  texto, por eso el botón «Guardar y ver el informe» abre el ejemplo en otra pestaña. JSON: `logo`, `logo_size`, `logo_dx`, `logo_dy`…
- **Informe sin alergias y menú «Servicio»** (pedido el mismo día): el PDF del informe de endoscopia ya no muestra «Alergias» (la
  receta sí). En «Tipo de atención y lugar»: «Atención» (menú) + **«Servicio»** (menú `D.SERVICES`: Gastroenterología, Medicina interna,
  Cirugía general, Emergencia, UCI, Pediatría, Ginecología y obstetricia, Ortopedia, Neurología, Cardiología, Nefrología, Neumología,
  Oncología, Hematología, Infectología, Geriatría, Consulta externa; «Otro (escribir)…» abre un cuadro). El servicio se guarda en
  `ward` y vale para cualquier tipo de atención; la cama sigue solo para sala/emergencia. PDF: «Atención: Sala (hospitalizado) · cama 4»
  y aparte «Servicio: …».
- **Indicación sin explicación** (pedido): en el informe y en la vista sale solo «Diagnóstica. …» / «Tamizaje.» / «Vigilancia.» /
  «Terapéutica.» (`D.INDICATION_SHORT`); el menú del formulario conserva la explicación entre paréntesis para elegir.
- **«Técnica» → «Alcance de la exploración»** y «Extensión» → **«Se logró avanzar hasta: segunda porción del duodeno»** (pedido).
  Opciones de EDA con porciones: tercera porción del duodeno, segunda porción, bulbo, antro gástrico, estómago, tercio distal / medio /
  proximal del esófago (la clave antigua `esofago` = tercio proximal). `D.EXPLORATION_TITLE`, `D.EXTENT_LABEL`.
- Pruebas `tests/test_v028.py` (251).

## Etapa 27 · 5-nov-2026 · Hasta 3 logos, grandes en el informe (v0.27.0 · publicada el mismo día: «hazlo ya»)

**Pedido del Dr. Lainez:** «que se puedan poner 3 logos y que se vean grandes en el informe. Hazlo ya».
- Migración 0021: `clinic_assets` acepta `logo`, `logo2`, `logo3` y `firma` (tabla recreada; se copian las imágenes ya cargadas).
- Ajustes → Clínica y documentos: «Logo 1», «Logo 2», «Logo 3» y firma (cargar / quitar).
- PDF (`_logos`, `_logo_row`, `_with_logo(big=)`): con 1 logo, a la izquierda del nombre y más grande en el informe (hasta 48×32 mm;
  antes 30×22); con 2 o 3, una fila arriba con los logos grandes (hasta 30 mm de alto) repartidos a lo ancho. En los tres estilos del
  informe (Clásico, Formal y Moderno). Recetas, órdenes y documentos también muestran los 2–3 logos (fila de hasta 20 mm).
- Pruebas `tests/test_v027.py` (245).

## Etapa 26 · 4-nov-2026 · Plantillas de hallazgos por patología (v0.26.0 · PUBLICADA 4-nov-2026 como v0.26.0-32)

**Pedido del Dr. Lainez** (envió su Word «Endo NIC» con notas predeterminadas por diagnóstico): igual que el botón «Normal», un menú
desplegable por cada situación patológica.
- `app/endo_templates.py`: 56 plantillas transcritas del Word (EDA: 11 esófago, 1 UEG, 16 estómago, 5 duodeno, 2 recomendaciones —
  cuidados post ligadura y post PEG—; colonoscopia: 20; rectosigmoidoscopia: 1). Se corrigieron solo errores de tipeo evidentes
  (midazolan, Sifmoide, perístasis, explocación, trocart, gastrectomía→gastrostomía en PEG, «infiltra»→«infla» la sonda). Los «…» quedan
  para completar. Algunas traen conclusión sugerida (estenosis grado III, úlcera gigante + estenosis de bulbo, GIST de …, pangastritis).
  Omitidos por estar repetidos en el Word: segundas copias de divertículo de bulbo y de metaplasia esofágica, y los textos normales
  (ya existen en el botón Normal). «Metaplasia intestinal» estaba VACÍA en el Word; a pedido se agregó «Metaplasia intestinal gástrica»
  REDACTADA por Claude con el estilo de sus textos (áreas blanquecinas en parches, patrón afelpado, NBI con cresta azul clara, biopsias
  según Sídney) y conclusión «sugestivos de …, pendiente de histología»: el Dr. Lainez debe revisarla. Total 56.
  `seed_key` en la tabla: las plantillas nuevas del programa se agregan solas en actualizaciones sin duplicar ni tocar las editadas.
- Migración 0020 `endo_templates` (por clínica; se cargan solas la primera vez con `ensure_seed`).
- En el informe: menú «📋 Plantillas ▾» junto a «Normal» en cada segmento y en Recomendaciones. Al elegir: si el campo está vacío o con
  el texto normal, lo reemplaza; si ya tiene texto, lo agrega debajo; la conclusión sugerida se agrega a la Conclusión sin repetir.
- Página «Mis plantillas de hallazgos» (Endoscopia → Plantillas por patología; enlace también en el informe): editar título, sección,
  texto y conclusión, agregar nuevas, quitar del menú / volver a ponerlas. Auditoría de cada cambio.
- Pruebas `tests/test_v026.py` (243). Capturas `evidencia/capturas/v026-*.png`.

## Etapa 25 · 4-nov-2026 · Número de expediente = DNI (v0.25.0 · PUBLICADA 4-nov-2026 como v0.25.0-31; incluye v0.24.1)

**Pedido del Dr. Lainez:** «que el número de expediente sea el mismo que el DNI».
- Paciente nuevo con DNI → `mrn` = DNI tal como queda guardado (formato 0801-1980-12345). Sin DNI (pasaporte, otro, sin documento) →
  número automático GM-000001 como antes. Si otro paciente ya tiene ese número como expediente, se usa el automático.
- Al editar y agregar/corregir el DNI, el expediente pasa a ser el DNI (auditoría `paciente_editado` con campo «mrn»).
- Pacientes que ya existían con DNI: al abrir el programa, `sync_mrn_with_dni()` (en `create_app`) cambia su expediente al DNI una sola
  vez, con auditoría `expediente_numero_dni` (antes/ahora). El número viejo GM-… sigue sirviendo para BUSCAR al paciente (queda en
  `search_text`). Los documentos ya impresos con el número viejo no cambian.
- Exportación: carpeta de adjuntos con el expediente saneado. Texto de ayuda en el formulario. Pruebas `tests/test_v025.py` (238).

## Etapa 24.1 · 4-nov-2026 · Documentos sin pie de programa (v0.24.1 · publicada dentro de la v0.25.0)

**Pedido del Dr. Lainez** (con captura del pie del informe): que en el informe de endoscopia y en cualquier documento generado NO salgan
«Licencia de uso: …» ni «Generado con GastroMed Pro. Informe finalizado; requiere firma manuscrita.». Se quitaron de TODOS los PDF
(informe, receta, órdenes, documentos, hojas). Queda solo «Página N» y la marca de agua BORRADOR en los borradores. El titular de la
licencia sigue visible en el pie del PROGRAMA (pantalla), no en los documentos. 234 pruebas.

## Etapa 24 · 4-nov-2026 · Protección contra copia: licencia por computadora (v0.24.0 · PUBLICADA 4-nov-2026 como v0.24.0-30, solo Windows)

**Pedido del Dr. Lainez:** «que tenga más seguridad para que nadie me lo robe y pueda usarlo en su clínica». Eligió las tres medidas:
1. **Repositorio privado.** Hallazgo: el repositorio era PÚBLICO (cualquiera podía bajar el .exe y ver el código). Desde aquí no se puede
   cambiar (el proxy bloquea los ajustes del repositorio): lo hace él en GitHub → Settings → Danger Zone → Change visibility → Private.
   Con repositorio privado, Actions usa el crédito gratuito mensual (USD 12; Windows ≈ USD 0.010/min ⇒ ~1200 min/mes); sin tarjeta
   registrada, al agotarse se bloquea, no cobra. Para descargar el .exe tendrá que haber iniciado sesión en GitHub.
2. **Activación por computadora** (`app/license.py`, `app/views_license.py`, plantilla `licencia/activar.html`):
   - Código de equipo = SHA-256 del MachineGuid de Windows (IOPlatformUUID en Mac; machine-id en Linux), 16 hex en 4 grupos.
   - Clave = `GM1.<datos>.<firma>` firmada con Ed25519. El programa solo trae la llave PÚBLICA; la PRIVADA es el secreto de GitHub
     `GM_LICENCIA_CLAVE` (no está en el código). Generador: workflow «Activar una computadora» (`.github/workflows/activar-equipo.yml`,
     `build/firmar_licencia.py`): Actions → Run workflow → código → la clave sale en el resumen y como aviso (::notice).
   - El lanzador llama `license.configure(datos/licencia.txt)`: sin clave válida para ESA PC todo redirige a `/activar` (solo desde
     localhost); la ventana negra muestra el código. Sin licencia no se envían recordatorios. En pruebas/desarrollo no se exige.
   - `smoke_exe.py` activa con el secreto (prueba también que rechaza una clave falsa); la CI pasa `GM_LICENCIA_CLAVE` al paso.
     Si el secreto no existe, la prueba falla y NO se publica nada (no se puede publicar un .exe que nadie pueda activar).
   - Límite honesto: detiene la copia normal; un experto con mucho tiempo podría modificar el ejecutable.
3. **Titular visible:** «Licencia de uso: <titular>» (tomado de la clave firmada, no editable) en el pie del programa y en todos los PDF
   (receta, órdenes, informe, documentos, hojas).
- Pruebas: `tests/test_v024.py` (233 en total). Primera construcción falló a propósito sin el secreto; él lo creó y la
  repetición pasó (activación probada en Windows real). Repositorio todavía público al publicar: pendiente que lo haga privado.

## Etapa 23 · 3-nov-2026 · Descartar informes de endoscopia finalizados (v0.23.0 · PUBLICADA 3-nov-2026 como v0.23.0-29, solo Windows)

**Pedido del Dr. Lainez:** poder descartar un informe ya finalizado desde la lista de procedimientos del paciente.
- Botón «✕ Descartar» en cada informe FINALIZADO (lista del paciente y al final del informe). Pide el **motivo** (mínimo 3 letras) y
  confirmación. Lo puede hacer el autor del informe (con permiso de finalizar) o quien administra Ajustes (propietario).
- El informe **no se borra ni cambia**: migración 0019 crea `procedure_voids` (motivo, quién, cuándo; sin modificar ni borrar) y
  reemplaza los triggers para permitir SOLO marcar `discarded_at`/`discarded_by` de un finalizado que ya tiene su anulación registrada
  (cualquier otro cambio sigue bloqueado). Auditoría `procedimiento_finalizado_descartado` con motivo y huella (sha256).
- Desaparece de listas, resumen del paciente, búsquedas, controles pendientes, patología pendiente, calidad y estadísticas; su PDF y
  la vista dan 404; no se puede enviar por correo.
- Pruebas: `tests/test_v023.py` (227 en total).

## Etapa 22 · 2/3-nov-2026 · Mejoras tras usarlo con un paciente real + Mac preparada (v0.22.0 · PUBLICADA 3-nov-2026 como v0.22.0-28, solo Windows)

**Pedido del Dr. Lainez:** «hazme una versión para que se pueda ejecutar en Mac».
- Mismo programa, sin cambios en las pantallas. Dos paquetes: **GastroMedPro-Mac-chip-Apple.zip** (M1–M4) y **GastroMedPro-Mac-Intel.zip**,
  cada uno con el programa y `LEEME.txt` (`build/LEEME-mac.txt`).
- Lanzador (`gastromed_exe.py`): en Mac pone título a la ventana de la Terminal y ejecuta `caffeinate -i -w <pid>` para que la Mac no se
  duerma mientras el programa está abierto. Datos en `~/GastroMed/datos` y respaldos en `~/GastroMed/respaldos`; claves al Escritorio.
- Respaldos a Google Drive: `app/backup.drive_candidates()` reconoce `~/Library/CloudStorage/GoogleDrive-*/Mi unidad|My Drive`.
- Construcción: `build/GastroMedPro-mac.spec` (un archivo, consola). La CI (`construir-exe.yml`) ahora tiene tres trabajos —Windows,
  Mac chip Apple (`macos-14`; `macos-latest` se quedaba sin máquinas libres) y Mac Intel (`macos-15-intel`)—, cada uno corre las pruebas, construye y hace la prueba completa del
  programa; luego un trabajo «publicar» (solo en `main`) sube el .exe y los .zip de Mac que hayan salido bien. Desde `desarrollo` se puede
  lanzar a mano (workflow_dispatch) para probar sin publicar.
- Sin firma de Apple (cuesta 99 USD al año): la primera vez se abre con Ajustes del Sistema → Privacidad y seguridad → «Abrir igualmente».
- **Tras probarlo con un paciente real (3-nov-2026), a pedido del Dr. Lainez:**
  - Letra más grande en TODOS los PDF (`app/pdf.py`: texto 10→11.5, títulos 11→13, letra chica 8→9.5, pie 7.5→8.5; documentos 11→12.5;
    hojas 10→11.5 con márgenes menores para que la preparación siga cabiendo en una página). Las etiquetas de frascos no cambian.
  - Informe de endoscopia: el encabezado y «Nombre, firma y sello» llevan el **endoscopista elegido** en el informe, no el usuario
    (`endoscopist_info()` en `views_endoscopy.py`). Si es el médico de Ajustes, con su especialidad, colegiación y firma escaneada; si es
    otro médico de la lista, con su especialidad y la línea de firma en blanco (nunca la firma escaneada de otra persona). También en la
    pantalla del informe y en la lista de estudios del paciente.
  - **Estudios y archivos agrupados** (`group_files()` en `views_files.py`): las imágenes del mismo estudio (misma categoría, fecha y
    nombre sin «· imagen N») salen en UNA fila plegada: «Endoscopia digestiva alta · 03/11/2026 · 7 imágenes» con 3 miniaturas; al
    tocar «Ver estudio» se abre la cuadrícula. Visor en grande propio (`app.js`, sin librerías): pantalla completa, flechas, teclas ←/→,
    Esc, deslizar con el dedo en el celular, tira de miniaturas, «Descargar». Capturas `evidencia/capturas/v022-*.png`.
  - **Datos del paciente en el informe de endoscopia:** nombre, expediente, documento (DNI), fecha de nacimiento, edad el día del
    estudio, sexo, y si existen teléfono, procedencia, médico que refiere, aseguradora y alergias.
  - **Tipo de atención para usarlo también en hospitales** (3-nov-2026): en el informe de endoscopia, apartado «Tipo de atención y
    lugar»: Consulta externa (predeterminado) / Sala (hospitalizado) / Emergencia; si es sala o emergencia, sala o servicio y cama;
    hospital o lugar (vacío = su clínica; se autocompletan los usados antes) y n.º de expediente en ese hospital. Se guarda en
    `procedures.data` (care_setting, ward, bed, facility, facility_record; sin migración). Sale en el PDF (recuadro del paciente), en
    la vista, en las listas de estudios y en Estadísticas («Estudios por tipo de atención y lugar» + hoja de Excel «Atención y lugar»).
  - **Sin folio en ningún documento** (a pedido): informe de endoscopia, recetas, órdenes de laboratorio, constancias/documentos y
    etiquetas de frascos, tanto en el PDF como en pantalla. La identificación interna de cada registro no cambia.
  - **Endoscopista 1 y Endoscopista 2** (3-nov-2026, a pedido) en lugar de un solo endoscopista; se mantienen Asistente 1 a 3. Dato
    nuevo `endoscopist_2` en `procedures.data` (el 1 sigue en `endoscopist`; si se elige el mismo médico en ambos, el 2 se descarta).
    En el PDF: «Endoscopista 1/2» en la evaluación previa y DOS firmas lado a lado; la firma escaneada solo en la del médico de Ajustes.
    Endoscopistas y asistentes van en NEGRITA (en la evaluación previa y el rol bajo cada firma), a pedido.
  - **Estilos del informe** (3-nov-2026, a pedido): Ajustes → «Estilo del informe» con 3 estilos para el PDF de endoscopia: Clásico
    (el de siempre), Formal (blanco y negro, letra Times, recuadro del paciente con líneas, títulos en mayúsculas subrayados) y
    Moderno (franja de color con el nombre arriba, títulos con barra de color). «Ver ejemplo» abre un informe con datos ficticios.
    Migración 0018 (`clinic_settings.report_style`, CHECK). Mismo contenido en los tres. Además, en todos: el título de una sección
    no queda solo al final de la página y la firma va junto con la última sección (nunca sola en una página).
- **Mac en espera** (3-nov-2026): el Dr. Lainez dijo «no hagas para Mac en este momento, solo para Windows». La construcción para Mac
  queda preparada y probada, pero la CI solo la hace si el último commit trae «[mac]» (o a mano con mac=true). Por ahora, solo Windows.
- **Letra 12** (3-nov-2026, a pedido): texto de los PDF en 12 puntos (títulos 13.5, letra chica 10, documentos 12.5, hojas 12).
- Si se copia la carpeta `datos` de Windows a la Mac, `adapt_paths()` corrige las rutas guardadas sin tocar las claves.
- Pruebas: `tests/test_v022.py` (223 en total). Construcción de prueba desde `desarrollo` (ejecución 41525632786): Windows, Mac chip Apple
  y Mac Intel correctos (pruebas + prueba completa del programa). Falta probar en una Mac real.

## Etapa 21 · 2-nov-2026 · Hojas educativas y agenda en el calendario del celular (v0.21.0 · PUBLICADA 2-nov-2026)

**Pedido del Dr. Lainez** (tras la comparativa con 11 programas, ver COMPARATIVA.md): dos de las funciones que otros tienen.
- **Hojas educativas y dietas** (`app/views_handouts.py`, migración 0017): el médico las escribe en «Mis hojas educativas» (enlace en
  Ajustes → Frases y plantillas y en la pestaña Documentos). Botón «Agregar ejemplos para revisar» (medidas para el reflujo, dieta rica en
  fibra, dieta baja en grasa: medidas generales, sin medicamentos ni dosis) que NO se pueden entregar hasta que el médico los guarde.
  En Documentos del paciente: elegir hoja → «🖨 Imprimir» (PDF con encabezado, nombre del paciente y fecha) o «✉ Enviar al correo»
  (con autorización; el correo dice solo «hoja de indicaciones», sin el título). Cada entrega queda registrada con el texto entregado
  (tabla `patient_handouts`, inmutable; reimprimir el mismo día no duplica).
- **Agenda en el calendario del celular** (Agenda → «📅 Calendario del celular»): descarga un archivo .ics con las citas de 7, 30 o 90 días
  (sin canceladas ni «no asistió»), para importarlo en iPhone o Android. Sin nombres de pacientes por defecto (casilla opcional con aviso de
  que el calendario se copia a Google/Apple). Es una copia del momento: no se actualiza sola (una suscripción automática no funcionaría
  porque el servidor está solo en la red del consultorio y Google no puede alcanzarlo).
**Cómo se comprobó**: 206 pruebas (`test_v021.py`, correo con servidor SMTP falso); navegador PC y celular; prueba del ejecutable.

## Etapa 20 · 1-nov-2026 · Personal de endoscopia: endoscopista y asistentes con menús (v0.20.0 · PUBLICADA 1-nov-2026)

**Pedido del Dr. Lainez:** en «Equipo, personal y técnica», agregar desde Ajustes al médico (dueño de la cuenta = endoscopista) y a los
asistentes, y elegirlos con menús desplegables (Asistente 1, 2 y 3).
- **Ajustes → Personal de endoscopia** (migración 0016, tabla `endo_staff`): listas de médicos endoscopistas y de asistentes (nombre y
  cargo opcional), editar, desactivar y «↑ Primero» (el primero sale elegido por defecto). El dueño de la cuenta (nombre profesional) se
  agrega solo si la lista de médicos está vacía (migración para instalaciones existentes y `ensure_owner` para las nuevas).
- **Informe**: menús «Endoscopista» (por defecto el primero de la lista) y «Asistente 1/2/3»; el campo de texto «Asistentes» se reemplazó.
  Se guarda el NOMBRE (`endoscopist`, `assistants_list`, y `assistants` como texto para el PDF): desactivar o renombrar a alguien no
  cambia informes hechos; si el valor guardado ya no está en la lista, sigue apareciendo elegido. El «Endoscopio (equipo)» sigue igual.
- PDF y vista: «Endoscopista: …» y «Asistentes: …».
**Cómo se comprobó**: 204 pruebas (`test_v020.py`); navegador PC y celular actualizando desde v0.19.0; prueba del ejecutable.

## Etapa 19 · 1-nov-2026 · Clasificaciones del consenso, recetas frecuentes, partir del estudio anterior, estadísticas y búsqueda (v0.19.0 · PUBLICADA 1-nov-2026)

**Pedido del Dr. Lainez:** incorporar a los diagnósticos endoscópicos las clasificaciones de su presentación «Taller: Consenso de
Clasificaciones en Endoscopia Digestiva» (GASTRO 2019, Cuba). Se ofreció también un atlas con imágenes; **lo descartó** (no quiso fotos de
internet ni el atlas). Solo clasificaciones.
- **«Hallazgos con clics»** (`app/endo_findings.py`): cada grado muestra su descripción debajo de las opciones y la fuente al pie.
  - Esófago: cambios mínimos grado M (no erosiva), Kodsi (cándida), herpes por estadios, signos de EoE (+ papel crepé y estrechez), Bernal
    (estenosis), acalasia grados I–III, tipo macroscópico del cáncer avanzado, várices F1–F3 (además del tamaño de Baveno).
  - Unión esofagogástrica: Hill I–IV (III–IV sugieren diagnóstico), hernia tipo I por deslizamiento y tipos II–IV.
  - Estómago: Sistema Sídney (categoría, topografía, intensidad), Lanza, Paniagua, puntaje de Baveno de la gastropatía hipertensiva
    (≤3 leve, ≥4 severa), Borrmann, Goitein (estenosis posbypass).
  - Colon: DICA (puntos y DICA 1–3), Mayo endoscópico con extensión (código K51.x según extensión), Rutgeerts i0–i4 (i2a/i2b),
    colitis actínica (puntaje del consenso), París 0-Isp, 0-IIa+IIc, 0-IIc+IIa y tipos avanzados 1–5.
- **Conclusión** (`app/endo_diagnoses.py`): 60 diagnósticos nuevos con CIE-10. Códigos nuevos K21.9, K29.6, K50.8, K51.9 y K91.8,
  verificados en classbrowser.nhs.uk.
- **Verificación**: Kodsi, DICA, Goitein, Rutgeerts, Mayo, Hill, Sídney y Borrmann cotejados con la fuente original o una revisión que la
  reproduce. Herpes, Bernal, acalasia, cáncer avanzado de esófago, F1–F3, Lanza (0–4), Paniagua, puntaje de Baveno y colitis actínica
  se tomaron del consenso (se indica en la fuente de cada hallazgo).
- **No incluidas** (requieren magnificación/NBI o son de patología): Barrett de Endo y con NBI, Dinis-Ribeiro, Score Z, SANO, Viena.
  NICE y Kudo ya estaban.
- **Recetas frecuentes y «Repetir receta»** (migración 0015, `rx_templates`): el médico guarda sus esquemas (pantalla «Mis recetas
  frecuentes» o «☆ Guardar como receta frecuente» desde una receta emitida); en Nueva receta aparecen como botones y se cargan para revisar.
  «↻ Repetir la receta anterior» copia la última receta emitida (no anulada) del paciente. Se pueden editar y desactivar.
- **Partir del estudio anterior**: en un informe en borrador, si el paciente tiene un estudio FINALIZADO previo del mismo tipo, aparece su
  fecha y conclusión y el botón «↻ Partir del estudio anterior» (con confirmación): copia descripción por segmento, línea Z, hallazgos (sin
  frasco), conclusión, recomendaciones, comorbilidades y anticoagulación. No copia fecha, indicación, consentimiento, sedación, imágenes,
  frascos ni prótesis. Queda `copied_from` y auditoría.
- **Estadísticas** (menú «Estadísticas», `app/views_stats.py`): consultas y estudios finalizados por mes (gráfica de barras SVG propia y
  tabla), pacientes nuevos, diagnósticos más frecuentes de consulta y de endoscopia (texto agrupado sin mayúsculas ni viñetas), indicadores
  de calidad de colonoscopia (los mismos de Endoscopia → Calidad). Filtro por periodo y profesional. **Excel** con un escritor .xlsx
  propio (`app/xlsx.py`, sin dependencias): 5 hojas, solo números agregados, sin datos de pacientes.
- **Buscar en todos los expedientes** (`/buscar-expedientes`, enlace en Pacientes): busca en problemas activos, antecedentes, diagnósticos
  de consultas finalizadas y conclusiones de estudios finalizados; sin tildes ni mayúsculas; todas las palabras. Muestra último estudio y
  control (vencidos primero). Solo personal clínico; queda en la auditoría.
- **Esquema anatómico** (`app/anatomy.py`, dibujo propio y esquemático): en informes de EDA, colonoscopia y rectosigmoidoscopia, el médico
  elige el tipo (lesión, biopsia, resección/pólipo, otro) y hace clic en el dibujo; cada marca guarda segmento, tipo, nota y frasco
  (se valida contra la lista de frascos). Se ve en la vista del informe y sale en el PDF con su leyenda (misma geometría en SVG y ReportLab).
  «Partir del estudio anterior» también copia las marcas (sin frasco).
- **Enviar al correo del PACIENTE** (`app/views_mail.py`; pedido: al paciente, no al médico que refirió): botón «✉ Enviar al correo del
  paciente» en el informe FINALIZADO, la receta EMITIDA y el documento EMITIDO. Usa el Gmail del consultorio (Ajustes → Recordatorios).
  Exige correo registrado del paciente y confirmar que autorizó recibirlo; el cuerpo no lleva datos clínicos (todo en el PDF adjunto, cuyo
  nombre no identifica al paciente); si falla se muestra el motivo (nunca se simula); auditoría con el correo enmascarado y fecha del
  último envío visible.
**Cómo se comprobó**: 202 pruebas (servidor SMTP falso en localhost para el envío) (`test_v019.py`, `test_v019b.py`; la prueba combinatoria recorre todas las opciones de cada hallazgo); navegador
real PC y celular actualizando desde v0.18.0; prueba del ejecutable.

## Etapa 18 · 1-nov-2026 · Descartar borradores y hojas de preparación de colonoscopía y EDA (v0.18.0 · PUBLICADA 1-nov-2026)

**Pedido del Dr. Lainez:** una opción para quitar los informes que quedaron en «Borrador», y ponerla donde convenga en el programa.
- **Informes de endoscopia:** botón **«✕ Descartar»** en la pestaña Procedimientos del paciente y en la lista de Endoscopia, y
  **«✕ Descartar este borrador»** al pie del informe.
- **Notas de consulta:** **«✕ Descartar»** en la «Historia cronológica» del expediente y **«✕ Descartar esta nota»** al pie de la nota.
  Las recetas, órdenes y documentos ya emitidos desde esa nota NO se anulan (tienen su propio botón «Anular»).
- Recetas, órdenes, resultados, documentos, citas y tareas ya tenían «Anular»/«Cancelar»: no se tocaron.
- Reglas: pide confirmación; solo el autor y solo en borrador; un registro finalizado no se puede descartar (también lo impide la base).
  No se borra: migraciones 0013 (procedures) y 0014 (clinical_notes) agregan `discarded_at`/`discarded_by`; se oculta de listas, resumen,
  agenda («Atender» crea una nota nueva) y cartas; queda en la auditoría y ya no se puede modificar (triggers).
- El resumen del paciente separa «N nota(s) de consulta en borrador» e «N informe(s) de endoscopia en borrador», con enlace a cada lista.
- **Hojas de preparación** (Endoscopia → Hojas de preparación y consentimiento): la de **colonoscopía** viene ya escrita con el texto de la
  hoja de Word del Dr. Lainez (Fortrans, 4 sobres, dieta líquida, último litro a las 5 a. m.), y la de **endoscopía digestiva alta** con una
  propuesta en el mismo formato (ayuno de 8 horas, acompañante, diabéticos, anticoagulantes, prótesis dental; sin productos ni dosis).
  Siguen como «Borrador sin revisar» hasta que el médico pulse aprobar; ahora cada hoja tiene su propio botón «Guardar y aprobar solo…»
  para no aprobar el consentimiento sin querer. En el PDF los títulos en MAYÚSCULAS salen en negrita y la hoja cabe en una página.
**Cómo se comprobó**: 179 pruebas (`test_v018.py`); navegador real PC y celular actualizando desde v0.17.0 (incluye que al descartar una
nota con cambios no aparece el aviso de «cambios sin guardar»); prueba del ejecutable.

## Etapa 17 · 1-nov-2026 · Sin dictado ni diario; calculadoras de otras especialidades (v0.17.0 · PUBLICADA)

**Pedido del Dr. Lainez:** «quita la opción de dictar y lo de diario de síntomas, añade más cálculos aparte de los de gastroenterología y haz
el programa de un solo» (publicar sin esperar el «ya»).
- **Dictado quitado**: sin botón 🎤 en notas ni endoscopia, sin sección en Ajustes (pestaña ahora «Recordatorios»), sin `dictado.js`
  ni la ruta `/ajustes/dictado`; el micrófono queda bloqueado en todas las pantallas. Las columnas `dictation_*` de la base se dejan sin uso.
- **Diario de síntomas quitado**: sin pestaña ni pantalla (`/pacientes/<id>/diario` da 404). La tabla `symptom_diary` y sus datos se conservan.
- **11 calculadoras nuevas** (`app/calculators.py`), cada una con fuente, población, límites y casos de referencia:
  - Riñón y electrolitos: CKD-EPI 2021 (Inker NEJM 2021; caso externo MetricGate 53.5), Cockcroft-Gault, calcio corregido (Payne),
    brecha aniónica (Kraut y Madias).
  - Cardiología: CHA₂DS₂-VASc (Lip 2010), HAS-BLED (Pisters 2010), QTc de Bazett (umbrales AHA/ACCF/HRS 2009).
  - Infección y urgencias: CURB-65 (Lim 2003), qSOFA (Sepsis-3), escala de coma de Glasgow (Teasdale 1974).
  - General: superficie corporal de Mosteller.
  - Se rellenan solas con creatinina, BUN, sodio y albúmina del expediente, y con la edad y el sexo del paciente.
  - Como todas, deben aprobarse en «Calculadoras → Revisar» antes de poder guardar un resultado en el expediente.
**Cómo se comprobó**: 174 pruebas (`test_v017.py` y casos de referencia); navegador real PC y celular actualizando desde v0.16.0;
prueba del ejecutable.

## Etapa 16 · 31-oct-2026 · Antecedentes con clics que se arrastran y carta al médico que refirió (v0.16.0 · rama `desarrollo`, SIN publicar)

**Pedido del Dr. Lainez:** ideas 4 y 5.
- **Antecedentes con clics** (`app/antecedents.py`): panel «＋ Antecedentes con clics» en la nota (campo nuevo «Antecedentes») y en el expediente:
  patológicos, quirúrgicos, familiares (con parentesco), procedimientos previos, hábitos (tabaco, alcohol, drogas: la respuesta nueva deja como
  no vigente la anterior) y «Otro» con año. Se guardan en el expediente (`patient_history`, sin borrar nada; sin duplicados) y cada **nota nueva**
  trae el campo «Antecedentes» ya escrito con antecedentes, medicamentos actuales y alergias (copia del momento, editable). Si el médico no ha
  editado el campo, se actualiza al marcar; si lo editó, el botón «↻ Actualizar desde el expediente» lo reemplaza (con confirmación).
- **Carta al médico que refirió**: botón en la nota («✉ Preparar carta») y en el informe de endoscopia. Arma el texto con el médico remitente del
  expediente, motivo, impresión, diagnósticos y plan (nota) o hallazgos por segmento, línea Z, conclusión, frascos y recomendaciones (endoscopia).
  El médico revisa y emite como documento clínico (inmutable, PDF con encabezado y firma). Avisa si la nota/estudio sigue en borrador o si falta
  el nombre del remitente.
**Cómo se comprobó**: 149 pruebas (2 nuevas en `test_v016.py`); navegador real PC y celular actualizando desde v0.14.0; prueba del ejecutable.

## Etapa 15 · 31-oct-2026 · Nota anterior útil, plan único, otros resultados y solicitudes con estudios para marcar (v0.15.0 · rama `desarrollo`, SIN publicar)

**Pedido del Dr. Lainez** (tras probar la v0.14.0):
1. El panel «Información de la nota anterior» no hacía nada → **corregido**: solo mostraba diagnósticos/plan y, si la nota anterior no los tenía,
   quedaba vacío. Ahora muestra todo lo que tenía (historia, exploración, impresión, diagnósticos, plan), con «Copiar» por campo y
   «Copiar todo a esta nota»; cada texto lleva «[Tomado de la nota del … — revisar]». Los campos antiguos de plan se copian al «Plan» nuevo.
2. **Quitar «Diagnósticos diferenciales» y dejar un solo «Plan»**: la nota tiene ahora un único campo «Plan». Los campos anteriores
   (diferenciales, plan diagnóstico/terapéutico, educación, signos de alarma, seguimiento) solo aparecen en notas que ya tenían texto en ellos,
   para no perder información. Frases y plantillas antiguas se reasignan a «Plan»/«Diagnósticos» (migración 0012).
3. **Otros resultados de laboratorio**: cuadro en «Registrar resultados» para escribir pruebas que no están en la lista (nombre, resultado, unidad,
   rangos). Al guardar, la prueba queda en el catálogo («Otros (agregados por usted)») sin duplicarse; numérica o cualitativa según el valor.
4. **Solicitudes de imagen, endoscopia y la nueva de colonoscopia** con lista para marcar (`app/study_catalog.py`): ultrasonido (incl. Doppler del eje
   esplenoportal, elastografía), TAC (incl. trifásica de hígado, páncreas, entero-TAC), resonancia (CPRM…), radiología con contraste, medicina nuclear;
   endoscopia alta diagnóstica/terapéutica, CPRE, USE, cápsula, pH-metría, manometría; colonoscopia diagnóstica/tamizaje/vigilancia/polipectomía,
   rectosigmoidoscopia, anoscopia, ligadura de hemorroides, manometría anorrectal. Buscador, contador y «Otros». La colonoscopia se guarda como
   orden de endoscopia con título propio (`orders.study_label`); el PDF dice «SOLICITUD DE COLONOSCOPIA».
**Cómo se comprobó**: 147 pruebas (4 nuevas en `test_v015.py`); navegador real PC y celular actualizando desde v0.14.0 con perfil persistente;
prueba del ejecutable ampliada.

## Etapa 14.1 · 31-oct-2026 · Copia de los respaldos en Google Drive con botón en Ajustes (v0.14.0 · rama `desarrollo`, SIN publicar)

**Pedido del Dr. Lainez:** copia de respaldo cifrada en Google Drive, gratis, que él active con un botón en Ajustes.
**Qué quedó funcionando**
- Nueva pestaña **Ajustes → Respaldos** (solo propietario): estado del respaldo diario (último, tamaño, antigüedad, mensajes) y la sección
  «Copia fuera del consultorio (Google Drive, gratis)», **desactivada por defecto**.
- Usa **Google Drive para computadora** (gratis): el programa copia cada respaldo cifrado (.gmbak) a `<Mi unidad>\GastroMed-respaldos` y Drive lo sube.
  Sin API ni cuenta de Google en el programa. Detecta solo las carpetas «Mi unidad»/«My Drive» (y OneDrive); también se puede escribir la ruta.
- Botones: **Activar** (comprueba que se pueda escribir), **Copiar ahora**, **Desactivar** (no borra lo que ya está en Drive). Conserva las últimas
  3/7/14/30 copias en Drive. Copia atómica (archivo «.parcial» renombrado). Si Drive no está disponible, avisa sin afectar el respaldo local.
- Solo se configura desde la PC del consultorio (no desde el celular). La clave de respaldo NUNCA se sube; la pantalla lo advierte.
- Migración 0011 (`clinic_settings.offsite_*`).
**Cómo se comprobó**: 143 pruebas (2 nuevas en `test_copia_drive.py`: apagada por defecto, carpeta inválida, copiar, conservar últimas N, Drive
desconectado, desactivar, permisos y acceso remoto); navegador real; prueba del ejecutable activando y copiando.

## Etapa 14 · 31-oct-2026 · Diez mejoras para endoscopia y consulta (v0.14.0 · rama `desarrollo`, SIN publicar)

**Pedido del Dr. Lainez:** ideas 5 a 14 de la lista. Sigue vigente: no construir el .exe hasta que diga «ya».
**Qué quedó funcionando (probado, sin publicar)**
- **Hallazgos de endoscopia con clics** (`app/endo_findings.py`): «＋ Hallazgo con clics» en cada segmento (esófago, UEG, estómago, duodeno, colon y
  rectosigmoides): esofagitis LA, Barrett (Praga), várices, cándida, eosinofílica, úlcera, estenosis, cáusticos (Zargar), hernia hiatal, Mallory-Weiss,
  eritema/erosiones/atrofia por localización, gastropatía hipertensiva, várices gástricas (Sarin), GAVE, úlceras Forrest, pólipos, lesiones,
  pólipo de colon (tamaño, localización, París, NICE, resección), divertículos, hemorroides, inflamación (signos, distribución, extensión), etc.
  Redacta solo lo marcado y SUGIERE el diagnóstico con CIE-10 para la conclusión (el médico decide con un clic). Si el segmento tenía el texto
  normal, lo reemplaza y lo avisa.
- **Recomendaciones por diagnóstico** (Endoscopia → Recomendaciones): las escribe el médico; aparecen como sugerencia según la conclusión.
- **Hojas de preparación y consentimiento** por tipo de estudio (Endoscopia → Hojas): borrador sin productos, dosis ni riesgos; solo se imprimen
  después de que el médico las revisa y guarda. Se llenan con paciente, identidad, fecha y hora de la cita. Enlaces en la cita y en Procedimientos.
  Recepción puede imprimir la preparación, no el consentimiento.
- **Etiquetas de frascos** en PDF (2×6 por hoja): nombre, expediente, nacimiento, estudio, fecha, frasco, sitio, fragmentos.
- **Clasificaciones** Sarin, Zargar, NICE y Kudo, verificadas (fuentes en `endoscopy_defs.py`), en la tabla de hallazgos y en el catálogo.
- **Sala de espera**: espera en minutos, «✓ Preconsulta», botón «Atender →» que abre la nota directamente (sin elegir tipo; usa la última plantilla
  del médico); lista «En consulta»; al finalizar la nota la cita pasa sola a «atendida».
- **Preconsulta de enfermería** (permiso nuevo `preconsulta.registrar`, migración 0010): signos vitales y motivo que pasan a la nota.
- **Imprimir todo** en la nota: recetas, órdenes y documentos del día en un PDF (pypdf incluido en el .exe).
- **Resumen del paciente** arriba del expediente: problemas, medicamentos, última consulta, último estudio por tipo, patología pendiente, control,
  últimos laboratorios con tendencia, pendientes, próxima cita.
- **Cálculos rápidos** (`app/quick_calcs.py`) en el resumen: Child-Pugh, MELD-Na, MELD 3.0, FIB-4, APRI, Maddrey con los últimos laboratorios y su
  fecha; resultado PRELIMINAR solo si todo viene del expediente (nunca supone ascitis, encefalopatía ni diálisis); aviso si los datos tienen >3 meses.
**Cómo se comprobó**: 141 pruebas (10 nuevas en `test_lote_v013.py`); navegador real PC y celular actualizando desde v0.12.0 con perfil persistente;
prueba del ejecutable ampliada (imprimir todo, etiquetas, hojas, recomendaciones, resumen).

## Etapa 13 · 31-oct-2026 · Exploración física con clics y diagnósticos de consulta con CIE-10 (v0.13.0 · rama `desarrollo`, SIN publicar)

**Instrucción del Dr. Lainez:** hacer estas mejoras pero NO construir el .exe hasta que él diga «ya». Por eso el trabajo está en la rama
`desarrollo` (la construcción automática solo corre en `main`). Al recibir «ya»: fusionar `desarrollo` en `main` y empujar.
**Qué quedó funcionando (probado, sin publicar)**
- 🩺 «Exploración física con clics» encima de *Exploración física general* (SOAP) o en la nota narrativa: «Normal» por sistema (general,
  cardiopulmonar, abdomen, tacto rectal), «✓ Todo normal y escribir» (no incluye tacto rectal) y hallazgos por clic: palidez, ictericia, estigmas,
  edema, asterixis; corazón/pulmón; abdomen (inspección, dolor por cuadrante, Murphy, McBurney, rebote, defensa, Rovsing, hepato/esplenomegalia,
  borde hepático en cm, masa, ascitis, peristalsis); tacto rectal (hemorroides, fisura, tono, masa, guante con sangre/melena).
  Redacta SOLO lo marcado (`app/exam.py`); «Resto sin alteraciones» solo si se marca. General y cardiopulmonar → exploración general; abdomen y
  tacto rectal → exploración abdominal. Textos normales editables en Ajustes → Frases y plantillas (migración 0009).
- «＋ Diagnóstico ▾» en *Diagnósticos* de la nota: 96 diagnósticos de consulta (síntomas, esófago-estómago, intestino, ano-recto, sangrado, hígado,
  vía biliar-páncreas, oncología con histología, antecedentes). CIE-10 OMS 5.ª ed. verificado en classbrowser.nhs.uk (A00-A09, B15-B19, B95-B98,
  R10-R19, R70-R79, Z80-Z99 además de los bloques K y C). H. pylori = B98.0 (complementario). Sin código verificable (anemia ferropénica,
  intolerancia a la lactosa, pérdida de peso): se escribe sin código.
**Cómo se comprobó**: 131 pruebas (5 nuevas en `test_exploracion_diagnosticos.py`); navegador real PC y celular actualizando desde v0.12.0 con perfil
persistente; prueba del ejecutable en local.

## Etapa 12 · 31-oct-2026 · Asistente para redactar la historia de la enfermedad actual (v0.12.0)

**Pedido del Dr. Lainez:** lo que más tiempo le toma en la consulta es escribir la historia de la enfermedad actual.
**Qué quedó funcionando**
- «✍ Asistente de historia» encima del campo *Historia de la enfermedad actual* (SOAP) o de *Nota narrativa*: elige el motivo (los 13 formularios GI)
  y marca opciones con clics (tiempo de evolución exacto con unidad, evolución, localización, carácter, síntomas, factores, signos de alarma…).
  «Escribir en la historia» agrega un párrafo redactado (`app/hea.py`) al final del campo; el médico lo corrige o dicta lo que falte.
- Regla: el texto contiene SOLO lo marcado. Los negativos («Niega…») se escriben únicamente si el médico marca
  «Interrogué los signos de alarma…». Valores no válidos se descartan. Con nada marcado solo sale la frase inicial.
- Las opciones marcadas se guardan también como formulario de la nota (datos estructurados).
- Los campos del asistente pertenecen a un formulario aparte (`form="hea-form"`) para no mezclarse con los de la nota (p. ej. «signos_alarma»).
**Cómo se comprobó**: 126 pruebas (4 nuevas en `test_asistente_historia.py`); navegador real PC y celular actualizando desde la v0.11.0 con perfil
persistente (redacción, autoguardado y recarga); prueba del ejecutable con el asistente.

## Etapa 11 · 31-oct-2026 · Diagnósticos frecuentes con CIE-10 en la conclusión de endoscopia (v0.11.0)

**Pedido del Dr. Lainez:** un desplegable con los diagnósticos más usados (p. ej., esofagitis grado A de Los Ángeles, gastropatía hipertensiva) con CIE-10.
**Qué quedó funcionando**
- Botón «＋ Diagnóstico ▾» junto a la conclusión: buscador y lista por grupo según el estudio (EDA/CPRE/USE: esófago, estómago, duodeno, vía biliar y
  páncreas; colonoscopia: colon y recto). 93 diagnósticos: Los Ángeles A–D, Barrett (Praga), hernia hiatal, várices por tamaño/signos rojos, úlceras
  gástricas y duodenales Forrest Ia–III, gastropatía hipertensiva, GAVE, pólipos, divertículos, hemorroides I–IV, colitis ulcerosa por extensión,
  Crohn, coledocolitiasis, etc. Cada clic agrega una línea; varios a la vez; casilla para incluir o no el código.
- Códigos CIE-10 de la OMS (5.ª ed.) comprobados uno por uno en classbrowser.nhs.uk (bloques C15-C26, D10-D36, I80-I89, K20-K31, K40-K46, K50-K52,
  K55-K64, K70-K77, K80-K87, K90-K93). Sin código propio → categoría general marcada con * (p. ej., gastropatía hipertensiva K31.8*).
  Sospecha de neoplasia → sin código hasta la histología. Prueba `test_diagnosticos_endoscopia.py` exige que todo código esté en la lista verificada.
- Pendiente: no se verificó un código para H. pylori ni candidiasis específica (se usa K20 para esofagitis); se pueden agregar como frases.
**Cómo se comprobó**: 122 pruebas; navegador real PC y celular **actualizando desde la v0.10.2 con perfil persistente** (el código nuevo cargó al primer
intento); prueba del ejecutable.

## Etapa 10.2 · 31-oct-2026 · Corrección grave: el navegador usaba el código de la primera instalación (v0.10.2)

**Reporte del Dr. Lainez:** el dictado no funciona y los botones «Normal» de endoscopia (y otros) no hacen nada.
**Causa (reproducida en navegador real con perfil persistente):** el service worker guardaba `app.js` y `app.css` con un nombre de caché fijo
(`gm-static-v1`) e ignoraba el `?v=` de la dirección, y `sw.js` nunca cambiaba; por eso el navegador servía PARA SIEMPRE la copia de la primera
instalación. Todo lo hecho en JavaScript desde entonces (botones Normal, frases, plantillas, hoja de laboratorio, subida una por una) no existía en su
navegador. Las pruebas no lo detectaban porque usan un navegador limpio.
**Corrección**
- Archivos del programa servidos con la versión en la dirección (`/static/v0.10.2/js/app.js`): al actualizar, el navegador recibe el código nuevo en la
  primera carga aunque tenga la copia vieja (comprobado: versión vieja instalada → actualización → una recarga → código nuevo).
- `sw.js` lleva la versión (la caché se renueva en cada versión) y pide primero a la PC; la copia guardada solo se usa sin conexión.
- Dictado: mensajes claros para cada error (micrófono bloqueado, navegador sin soporte, sin internet, sin voz) y aviso «Escuchando…».
- Pruebas nuevas `test_cache_navegador.py`; la prueba del .exe verifica el archivo versionado.
**Lección:** las pruebas de navegador deben incluir una actualización con un perfil que ya tenía la versión anterior.

## Etapa 10.1 · 31-oct-2026 · Corrección: imágenes de endoscopia que no se subían (v0.10.1)

**Problema reportado por el Dr. Lainez:** las imágenes de endoscopia nunca se subían.
**Causas encontradas (reproducidas en navegador real):**
1. Varias fotos a la vez se enviaban en un solo envío; al pasar de 21 MB el servidor rechazaba todo («Contenido demasiado grande»). 8 fotos de 3 MB bastaban.
2. Los formatos BMP y TIFF (frecuentes en torres de endoscopia y capturadoras) se rechazaban.
3. La subida recargaba la página y se perdía lo escrito en el informe sin guardar.

**Corrección**
- Las imágenes se suben **una por una** con progreso («Subiendo imagen 3 de 8…») y resumen de las que fallen con su motivo.
- BMP, TIFF, WebP y GIF se **convierten a JPG** de alta calidad (Pillow; plugins añadidos al .exe). HEIC del iPhone: mensaje con la solución gratuita
  (Ajustes → Cámara → Formatos → «Más compatible»).
- Antes de subir, el informe **se guarda solo** si había cambios.

**Cómo se comprobó**: 118 pruebas automáticas (3 nuevas en `test_imagenes_formatos.py`); navegador real: 8 JPG de 3 MB + BMP + TIFF a la vez → 10 imágenes y el texto
del informe conservado; prueba del ejecutable con conversión de BMP dentro del .exe.

## Etapa 10 · 31-oct-2026 · Frases, plantillas de nota y documentos clínicos (v0.10.0)

**Qué quedó funcionando**
- **Frases predefinidas** (*Ajustes → Frases y plantillas*): el médico escribe una frase una vez (nombre, campo y texto) y la inserta con un clic
  desde el botón «Frases» que aparece bajo cada campo de las notas, de los informes de endoscopia (hallazgos por segmento, conclusión,
  recomendaciones) y de los documentos. Editar, desactivar, y botón opcional «Agregar frases de ejemplo» (7 frases genéricas que él revisa).
- **Plantillas de nota**: «Guardar esta nota como plantilla» (solo textos, sin signos vitales; para SOAP, narrativa o ambas). En una nota nueva,
  «Plantilla → Aplicar» llena solo los campos vacíos. Renombrar, corregir y desactivar en Ajustes.
- **Documentos clínicos** (pestaña «Documentos» del paciente): constancia de incapacidad (días en número y letras, desde/hasta automático),
  constancia de atención (horario), referencia/interconsulta y documento libre. El diagnóstico solo se escribe si el médico lo marca (privacidad).
  Flujo: datos → «Preparar el texto» → revisar/editar → «Emitir». Inmutable (triggers), huella SHA-256, anulación con motivo, PDF carta/A4
  con logo, firma y marca ANULADO. Migración 0008.

**Cómo se comprobó**: 115 pruebas automáticas (7 nuevas en `test_frases_documentos.py`); navegador real PC y celular sin errores de JavaScript;
prueba del ejecutable ampliada (frases de ejemplo + incapacidad + PDF), que detectó y corrigió un error cuando la fecha venía vacía.

**Siguiente (pedido):** búsqueda dentro del expediente, CIE-10, clasificaciones adicionales de endoscopia, módulos de hepatología/EII/H. pylori/páncreas.

## Etapa 9 · 31-oct-2026 · Solicitud de laboratorio como la hoja de papel (v0.9.0)

**Pedido del Dr. Lainez:** que el apartado de laboratorio sea como la hoja de solicitud de análisis clínicos que usa (fotos enviadas),
con todas sus pruebas, para ir marcando.

**Qué quedó funcionando**
- Catálogo `app/lab_order_catalog.py` transcrito de la hoja (versión abril 2024): 20 secciones y más de 300 pruebas (hematología, coagulación,
  química en sangre y orina, orina, heces, hormonas, drogas y fármacos, inmunología, autoinmunes, infecciosas, marcadores tumorales, COVID-19,
  microbiología, biología molecular) y 24 perfiles (pre-operatorio, hepático, anemias, bioquímico, lipídico, diabético, tiroideos, renales, etc.).
  Solo nombres de pruebas: sin precios ni datos del laboratorio.
- Pantalla en columnas con casillas como el papel; buscador; contador de seleccionadas. Al marcar un perfil se marcan sus pruebas («en perfil»)
  y no se duplican en la orden. Campo para pruebas que no estén en la lista.
- La orden y el PDF muestran las pruebas agrupadas por sección (perfiles con sus componentes). Migración 0007 (`order_items.grp`).
- Las pruebas de un solo valor (creatinina, TGO, ferritina, calprotectina, etc.) siguen enlazadas con el registro de resultados.

**Cómo se comprobó**: 108 pruebas automáticas (3 nuevas); navegador real PC y celular sin errores de JavaScript; prueba del ejecutable con orden + PDF.

## Etapa 8 · 30-oct-2026 · Hallazgos por segmento con texto libre y botón «Normal» (v0.8.0)

**Pedido del Dr. Lainez:** en el informe, describir con sus palabras cada segmento; en EDA: esófago, unión esofagogástrica
(si coincide o no con la línea Z), estómago y duodeno; en colonoscopia un solo apartado; y un botón que escriba el estudio normal para ahorrar tiempo.

**Qué quedó funcionando**
- Apartado «Hallazgos por segmento» con un cuadro de texto por segmento: EDA (Esófago, Unión esofagogástrica, Estómago, Duodeno);
  colonoscopia, rectosigmoidoscopia, CPRE y USE con un solo apartado. El dictado por voz funciona en todos.
- Unión esofagogástrica: «Coincide / No coincide con la línea Z»; si no coincide, campos opcionales de línea Z e impronta diafragmática (cm de la arcada).
- Botón **Normal** en cada segmento y en la conclusión (si el campo ya tiene texto, pregunta antes de reemplazar) y botón **Todo normal**
  (llena solo los campos vacíos y marca «coincide»). El médico revisa y edita.
- Textos normales editables en *Endoscopia → Textos de estudio normal* (con «Restaurar predeterminados»); los informes finalizados no cambian.
- La tabla estructurada (clasificaciones, pólipos, frascos) se conserva como «Hallazgos detallados (opcional)», plegada; sigue alimentando patología y calidad.
- Para finalizar se exige descripción de hallazgos (texto o tabla). Vista de lectura y PDF muestran «Descripción de hallazgos» por segmento.
- Migración 0006 (`clinic_settings.endo_normal_texts`).

**Cómo se comprobó**: 105 pruebas automáticas (5 nuevas en `test_hallazgos_texto.py`); navegador real PC y celular sin errores de JavaScript
(captura `evidencia/capturas/v080-hallazgos-eda-pc.png`); prueba de humo del ejecutable ampliada (finaliza EDA con texto por segmento).

**Siguiente (pedido):** frases y plantillas, documentos clínicos (incapacidad, constancia), búsqueda en el expediente, CIE-10, clasificaciones adicionales, módulos de hepatología/EII/H. pylori/páncreas.

## Etapa 7 · 30-oct-2026 · Recordatorios, dictado y mejoras (v0.7.0)

**Qué quedó funcionando (todo gratuito)**
- **Recordatorio por correo automático** desde la cuenta Gmail del consultorio (contraseña de aplicación, cifrada en la PC). Revisión cada 10 min;
  envía X horas antes (configurable). Solo a pacientes con canal «Correo» y autorización registrada (quién y cuándo). Sin datos clínicos en el mensaje.
  Errores se registran como «falló» con el motivo (nunca se simula un envío); máximo 3 intentos; sin duplicados; al reprogramar se reenvía.
  Correo de prueba desde Ajustes.
- **WhatsApp sin API de pago:** botón por cita que abre WhatsApp (wa.me) con el mensaje escrito; la persona pulsa «Enviar». Requiere autorización del paciente.
- **Dictado por voz** con el reconocimiento integrado de Chrome/Edge (gratis), en notas clínicas e informes de endoscopia; comandos «punto», «coma»,
  «punto y aparte», «nueva línea», «dos puntos». Desactivado por defecto; para activarlo hay que aceptar el aviso (el audio lo procesa Google/Microsoft).
  Micrófono permitido solo en pantallas editables con el dictado activo. No inventa contenido: transcribe lo que el médico dice y él lo revisa.
- **Logo e imagen de firma** (cifrados) en recetas, órdenes e informes de endoscopia. La imagen de firma no es firma electrónica.
- **Horario de atención** por profesional (fuera de horario pide confirmación) y **bloqueos/vacaciones** (impiden agendar y reprogramar). Colores por tipo de cita.
- **Conexión cifrada para el celular:** el programa crea su propio certificado y atiende en https://IP:8443; las conexiones http desde otros equipos se redirigen a https.

**Cómo se comprobó**: 100 pruebas automáticas (13 nuevas con servidor de correo de prueba local); navegador real; prueba de humo del ejecutable con https.

**Pendiente / límites**: el dictado necesita internet y Chrome/Edge; en el celular hay que aceptar una vez el aviso del certificado (no es de una
autoridad comercial, que sería de pago). WhatsApp no es automático (sería de pago). Dictado local sin internet (Whisper) no incluido por peso y velocidad en una PC sin GPU.
Probar en sitio: envío real con Gmail del consultorio y micrófono del celular por https.

## Etapa 6 · 30-oct-2026 · Fase 3 (v0.6.0)

**Qué quedó funcionando**
- Informes estructurados de EDA, colonoscopia, rectosigmoidoscopia, CPRE y USE: indicación (tipo), consentimiento, ASA, comorbilidades, anticoagulación, preparación, sedación y monitorización documentadas por el profesional, equipo y asistentes, extensión y completitud, tiempo de retirada, escala de Boston, hallazgos por segmento con clasificaciones (Los Ángeles, Forrest, París, Praga C/M, tamaño de várices), biopsias por frasco, intervenciones, material, complicaciones, prótesis, conclusión, recomendaciones y fecha de vigilancia.
- Finalización inmutable (base de datos) con huella SHA-256 y adendas; datos mínimos obligatorios para finalizar.
- Imágenes: importación JPG/PNG o captura desde capturadora UVC (o señal de prueba), confirmación explícita del paciente, marca de agua con el paciente en el video, la cámara se apaga al salir; localización anatómica, leyenda, selección para el informe y marcas numeradas que NO alteran el original. PDF del informe con fotografías anotadas.
- Patología: frascos creados al finalizar, envío, resultado (categoría y displasia; inmutable), comunicación y cierre; extravío; tarea automática de seguimiento.
- Tablero de endoscopia: patología pendiente, vigilancia próxima/vencida, prótesis con fecha de revisión, procedimientos recientes.
- Indicadores de calidad con numerador, denominador y exclusiones: intubación cecal, ADR (confirmado por patología, ≥45 años, tamizaje), preparación adecuada, retirada ≥6 min, complicaciones.
- Endoscopios y bitácora de reprocesamiento inmutable (fuga fallida no puede ser «apto»).

**Cómo se comprobó**: 87 pruebas automáticas; navegador real con capturadora simulada; prueba de humo del ejecutable ampliada a endoscopia con imagen en PDF.

**Pendiente / límites**: compatibilidad con la capturadora real del consultorio (probar en sitio); intervalos de vigilancia NO se calculan (los fija el médico); clasificaciones adicionales (Kudo, NICE, Zargar, Spigelman…) pendientes.

## Etapa 5 · 30-oct-2026 · Fase 2 (v0.5.0)

**Qué quedó funcionando**
- Órdenes de laboratorio, imagen y endoscopia con PDF (carta/A4), prioridad, responsable de revisión y fecha esperada; estados automáticos (solicitada → parcial → recibido), cierre y anulación con motivo.
- Resultados estructurados con unidad y **rangos del informe del laboratorio** (no se inventan rangos), marca alto/bajo, comparación de las últimas 8 tomas y gráfica de tendencia (SVG propio). Valores inmutables en la base de datos; corrección por anulación.
- Pendientes: resultados por revisar (con registro de comunicación al paciente), órdenes sin resultado/vencidas, tareas con responsable y vencimiento.
- 13 formularios de gastroenterología dentro de la nota (bloqueados al finalizarla), escala de Bristol con ilustraciones propias, diario de síntomas con gráficas.
- 11 calculadoras: Child-Pugh, MELD-Na (OPTN 2016), MELD 3.0 (2021), FIB-4, APRI, Maddrey, Lille, Glasgow-Blatchford, Rockall (clínico y completo), BISAP, IMC. Cada una con fuente, verificación, población, fórmula, redondeo, datos ausentes, límites y casos de referencia calculados a mano. Importan datos del expediente mostrando la fecha. **Requieren aprobación del médico propietario** antes de guardar resultados; resultado guardado con entradas, origen, versión y autor (inmutable).
- Cuestionarios con licencia (GerdQ, Roma IV, Mayo, Harvey-Bradshaw, etc.) NO incluidos: pendientes de licencia.

**Cómo se comprobó**: 79 pruebas automáticas; navegador real PC y celular sin errores de JavaScript.

**Pendiente de verificar contra fuente primaria**: Lille (término de diferencia de bilirrubina) y regla de diálisis de MELD 3.0 — señalado en la pantalla de revisión.

**Siguiente:** Fase 3 (informes de endoscopia, imágenes, patología, vigilancia).

## Etapa 4 · 30-oct-2026 · Ejecutable único para Windows (v0.4.0)

**Decisión del Dr. Lainez:** un solo `GastroMedPro.exe`, sin instalar otros programas, para usar en su clínica.

- `gastromed_exe.py`: primer arranque crea `C:\GastroMed` y las claves (copia en el escritorio), configuración inicial en el navegador (solo desde la misma PC), servidor waitress en el puerto 8000 (PC + Wi-Fi), respaldo automático cada 24 h en segundo plano, abre el navegador.
- Construcción en Windows real con GitHub Actions (repositorio privado `marioslainez24/gastromed-pro`, flujo `construir-exe.yml`): pruebas automáticas en Windows → PyInstaller → prueba de humo del .exe (configuración, ingreso, paciente, nota, receta PDF, respaldo) → artefacto descargable.
- 45 pruebas automáticas.

## Etapa 3 · 30-oct-2026 · Servidor privado en la PC del consultorio (v0.3.0)

**Decisión del Dr. Lainez:** todo se guarda en su PC con Windows 11, que será el servidor privado. Se descarta Vultr por ahora.

**Qué quedó funcionando**
- Modo `consultorio`: claves obligatorias (nunca se generan en silencio), configuración guardada junto a los datos en `C:\GastroMed\datos`.
- `INSTALAR.bat` + `windows/instalar.ps1`: Python 3.13 vía winget, componentes, claves, cuenta del propietario, permisos de carpeta, pruebas automáticas en la PC, accesos directos, inicio automático, respaldo diario 21:00 (se ejecuta al encender si estaba apagada), firewall solo red privada, respaldo previo en actualizaciones.
- `servidor.py` (waitress) en puerto 8000 para la PC y el celular en el mismo Wi-Fi; muestra la dirección para el celular.
- Modo DEMOSTRACIÓN separado (puerto 8001, solo esta PC, base aparte).
- Respaldo automático: crear → verificar restaurando → copiar a disco externo → conservar 30. Diagnóstico de estado.

**Cómo se comprobó**
- 42 pruebas automáticas pasan, incluida una instalación simulada de punta a punta (configuración, re-ejecución sin cambiar claves, 3 respaldos automáticos con copia externa, diagnóstico «TODO CORRECTO»).
- Simulación manual: servidor iniciado con la configuración del consultorio, inicio de sesión correcto, respaldo copiado a la carpeta «USB».
- **No probado en Windows real** (entorno Linux, sin acceso a PyPI): el instalador PowerShell, waitress y los accesos directos quedan *pendientes de validación* en la PC del doctor.

**Pendiente inmediato**
1. Validar la instalación en la PC del doctor y corregir lo que aparezca.
2. HTTPS en la red local (certificado propio) para cifrar el tráfico Wi-Fi y permitir instalar la PWA.
3. Logo y firma en la receta; código QR para dos pasos; horarios por profesional y colores por tipo de cita.
4. Fase 2: laboratorio estructurado con tendencias, formularios GI, calculadoras validadas (con revisión del doctor).

## Etapa 2 · 30-oct-2026 · Fase 1 casi completa (v0.2.0)

**Qué quedó funcionando**
- Comparativa con programas similares (`COMPARATIVA.md`) y 11 requisitos nuevos en la matriz.
- Antecedentes, medicamentos actuales con conciliación y lista de problemas (nada se borra).
- Archivos privados: subida desde PC o cámara del celular, validación por contenido, cifrado en disco, acceso solo clínico, retiro con motivo.
- Verificación en dos pasos (TOTP), política para exigirla, cambio obligatorio de contraseña temporal.
- Pantalla de usuarios: alta, rol, agenda propia, desactivar/reactivar, restablecer acceso.
- Respaldos cifrados con verificación completa, restauración en carpeta nueva y exportación completa.

**Cómo se comprobó**
- `python -m pytest -q` → **38 pruebas pasan** (30-oct-2026), incluida una restauración completa que vuelve a levantar la aplicación y abre el mismo PDF byte por byte.
- Scripts de respaldo ejecutados sobre la base de demostración: crear → verificar (CORRECTO) → exportar.
- Navegador real en PC (1366 px) y celular (390 px, modo oscuro): búsqueda, subida de estudio, expediente, dos pasos, usuarios. Sin errores de JavaScript.

**Pendiente inmediato**
1. Puesta en línea (Vultr Miami recomendado) con HTTPS, disco cifrado, respaldos diarios automáticos y copia externa. Requiere que el Dr. Lainez cree la cuenta.
2. Logo y firma en la receta; código QR para dos pasos.
3. Horarios por profesional, bloqueos/vacaciones, colores por tipo de cita.
4. Fase 2: órdenes y resultados de laboratorio con tendencias, formularios GI y primeras calculadoras validadas.

## Etapa 1 · 30-oct-2026 · Primer flujo funcional

**Qué quedó funcionando**
- Inicio/cierre de sesión con sesiones de servidor, bloqueo por intentos, CSRF y cabeceras de seguridad.
- Roles con permisos por acción (propietario, médico, enfermería, recepción, caja).
- Pacientes: registro, edición con control de versión, búsqueda global con autocompletado, detección de duplicados, alergias y alertas.
- Agenda: día/semana/mes, nueva cita, estados, llegada/sala de espera, reprogramación con historial, imposibilidad de cruces (garantizada por la base de datos).
- Notas: primera/subsecuente, SOAP/narrativa, signos vitales con IMC, autoguardado, finalización inmutable con huella SHA-256, adendas, información previa con fecha.
- Recetas: varios medicamentos, PDF carta/A4, advertencia de alergias no investigadas, anulación con motivo.
- Ajustes de clínica, matriz de permisos, bitácora de auditoría con verificación de integridad.
- PWA (manifiesto + service worker que no guarda datos clínicos), modo claro/oscuro, diseño para celular.

**Cómo se comprobó**
- `python -m pytest -q` → 20 pruebas pasan (ejecutadas el 30-oct-2026).
- Navegador Chromium real (Playwright) a 1366×860 y 390×844: inicio de sesión, agenda, búsqueda, expediente, nota con autoguardado. Sin errores de JavaScript. Capturas en `evidencia/capturas/`.
- PDF de ejemplo: `evidencia/receta-ejemplo-carta.pdf`.

**Decisiones**
- Python/Flask/SQLite (ver ARQUITECTURA.md §1). El entorno de desarrollo no tenía acceso a npm ni a PyPI.
- Sin almacenamiento de expedientes en el dispositivo.
- Notas, recetas, historial de citas y auditoría son inmutables a nivel de base de datos.

**Pendiente inmediato (resto de la Fase 1), en orden**
1. Archivos privados: carga desde PC/celular, validación de tipo por contenido, límite de tamaño, enlaces temporales firmados, logo y firma en recetas.
2. Respaldos: copia consistente (API de respaldo de SQLite) + archivos, cifrado, script de restauración y prueba automática de restauración.
3. MFA (TOTP) para todos los usuarios con permisos clínicos o administrativos.
4. Pantalla de usuarios (alta, rol, desactivar, restablecer contraseña) y cambio de contraseña propio.
5. Antecedentes, medicamentos actuales, lista de problemas.
6. Despliegue en servidor con HTTPS (requiere su aprobación para contratar servicios).
7. Prueba automática de expiración por inactividad y de anulación de recetas.

**Bloqueos que requieren al Dr. Lainez**
- Elegir y aprobar el proveedor de servidor (costo mensual) para poder usarlo desde su PC y celular.
- Número de colegiación y datos del encabezado (se editan en Ajustes).
- Opcional: enviar capturas o texto de las funciones de Medilink que más usa, ya que sus páginas no fueron accesibles.
