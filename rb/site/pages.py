"""Reference pages: methodology, sources, about, disclaimer, corrections."""

PAGES = {
    "methodology": ("How the figures are produced", """
<h1>Methodology</h1>
<p>Every figure on this site comes from the Centers for Medicare &amp; Medicaid Services (CMS) Provider Data Catalog. Values are shown exactly as CMS published them. When CMS did not publish a value, the site shows "Not available" with CMS's footnote, and never estimates or back-calculates a figure.</p>
<h2>What the site adds</h2>
<h3 id="texas-median">{state_name} value</h3>
<p>Where CMS publishes a {state_name} figure for a measure, that figure is shown. Where it does not (for example most readmission and death rates, for which CMS publishes only counts of hospitals better or worse than the nation), the site shows the median of the published values of {state_name} hospitals, marked with a small <sup>m</sup>. Suppressed or missing values are left out of the median.</p>
<h3>Ordering on measure pages</h3>
<p>Measure pages list hospitals in order of their published value, most favourable first when CMS defines a direction. Only hospitals with a published numeric value are ordered. Small hospitals often have wide confidence intervals; the interval is shown beside each value where CMS publishes one.</p>
<h3>Comparison wording</h3>
<p>The "CMS comparison" column repeats CMS's own category, such as "No Different Than the National Rate". The site adds no judgements of its own.</p>
<h3>Charts</h3>
<p>On each bar, T marks the {state_name} value and N the national value.</p>
<h3>Plain-English names</h3>
<p>Measure names are rewritten in plain English; the official CMS name and identifier are on each measure page.</p>
<h2 id="finance">Finances</h2>
<p>Financial figures come from each hospital's most recent Medicare cost report in CMS's Hospital Provider Cost Report file. Cost reports are filed by hospitals, are not audited before publication, and cover each hospital's own fiscal year. Where a hospital filed more than one report, the one with the latest fiscal year end is used. The site calculates:</p>
<ul>
<li><strong>Operating margin</strong>: net income from service to patients divided by net patient revenue.</li>
<li><strong>Total margin</strong>: net income divided by net patient revenue plus other income.</li>
<li><strong>Uncompensated care share</strong>: cost of uncompensated care (charity care and bad debt at cost) divided by total costs.</li>
<li><strong>Current ratio</strong>: total current assets divided by total current liabilities.</li>
<li><strong>Bed occupancy</strong>: total inpatient days divided by bed days available.</li>
</ul>
<p>Margins beyond plus or minus 200% are treated as incomplete reports and not shown. Peer groups are based on the number of beds in the cost report: 1 to 25, 26 to 99, 100 to 299, and 300 or more.</p>
<h3 id="flags">Financial indicators</h3>
<p>Hospital pages list these factual indicators when they apply: negative operating margin, negative total margin, current liabilities greater than current assets, and bed occupancy under 20%. They describe a single cost report year and are not a prediction about any hospital.</p>
<p>Peer groups combine bed size with the rural or urban status recorded in the cost report; critical access and rural emergency hospitals without a cost report status are treated as rural.</p>
<h2>Map and distances</h2>
<p>Hospital positions on the map use the centre of the hospital's ZIP code (or county when the ZIP code is not found), so they are approximate. Distances are straight-line miles to the nearest hospital listed by CMS with emergency services; driving distances are longer and free-standing emergency centres are not included. County outlines: U.S. Census Bureau, via us-atlas.</p>
<h2>County context</h2>
<p>County figures come from CMS's Medicare Geographic Variation file and describe people in traditional (fee-for-service) Medicare, with Medicare Advantage participation shown separately.</p>
<h2>Medicare inpatient services</h2>
<p>Discharges and payments by diagnosis-related group come from CMS's Medicare Inpatient Hospitals by Provider and Service file (fee-for-service only). CMS suppresses any hospital and group with fewer than 11 discharges; the site never fills in those gaps.</p>
<h2 id="outpatient">Medicare outpatient services</h2>
<p>Outpatient services and payments by Ambulatory Payment Classification (APC) come from CMS's Medicare Outpatient Hospitals by Provider and Service file (fee-for-service only). CMS suppresses groups with fewer than 11 patients.</p>
<h2 id="penalties">Medicare payment programs</h2>
<p>Medicare reduces inpatient payments under the Hospital Readmissions Reduction Program (up to 3%), cuts them by 1% for the worst-performing quarter of hospitals in the Hospital-Acquired Condition Reduction Program, and withholds 2% under Hospital Value-Based Purchasing, which hospitals earn back by performance. The site estimates dollars by applying these percentages to the hospital's Medicare fee-for-service inpatient payments in the Medicare Inpatient Hospitals by Provider file. Actual adjustments apply to base operating DRG payments with Medicare's own adjustment factors, so the estimates are approximate and usually somewhat high. Critical access hospitals are paid differently and are not in these programs.</p>
<h2 id="market">Market share and service areas</h2>
<p>Patient origin comes from CMS's Hospital Service Area file: Medicare inpatient cases by hospital and the patient's home ZIP code. CMS hides any hospital and ZIP code pair with fewer than 11 cases, so totals are lower than all cases and small flows are missing. Each ZIP code is placed in the county that contains its centre. A county's share is the hospital's part of all reported cases from that county's residents.</p>
<h2 id="ownership">Ownership and health systems</h2>
<p>Owners come from Medicare's Hospital Enrollments and Hospital All Owners files. Only organizations are shown, with a 5% or greater direct or indirect ownership stake, a partnership interest, or operational or managerial control. Individual people are never shown. Organizations linked to two or more hospitals on this site form a system; holding companies whose hospitals mostly fall inside a larger group are grouped under one name. Sales and mergers come from the Hospital Change of Ownership file.</p>
<h2 id="capabilities">Services and staffing</h2>
<p>Services, operating rooms and staff counts come from Medicare's Provider of Services file, which reflects the hospital's last certification survey and may be out of date.</p>
<h2 id="executive">Executive analytics</h2>
<p><strong>Medicare price index</strong>: the hospital's Medicare payments for its inpatient stays (or outpatient services) divided by what the state's median hospital was paid for the same diagnosis or payment groups, weighted by the hospital's own volumes. It needs three or more groups. Above 1.00 means Medicare pays this hospital more than the median for the same mix, usually because of teaching, wage-index, outlier or disproportionate-share adjustments. <strong>Charge-to-payment ratio</strong>: list-price charges divided by Medicare payments for the same stays. <strong>Market concentration</strong>: the Herfindahl-Hirschman index of the shares of the hospitals treating a county's residents (sum of squared percentage shares; above 2,500 is highly concentrated), from the Hospital Service Area file, so it covers Medicare inpatient cases only.</p>
<h2 id="report">Benchmark reports</h2>
<p>Each hospital has a printable benchmark report that compares it with the median of its peer group (bed size and rural or urban status) and with the median of all hospitals in the state. "Better" or "Worse" is shown when the gap is more than 1 percentage point for percentages or 5% for other figures, in the direction that is better for patients or finances.</p>
<h2 id="peers">Peer hospitals</h2>
<p>Each hospital's 10 peers are the most similar hospitals of the same kind (acute care, critical access, children's or psychiatric). Similarity combines the number of beds (log scale, double weight), rural or urban location (1.5 weight), the average Medicare patient risk score, the Medicare and Medicaid shares of inpatient days, and Medicare discharge volume. Each feature is standardised across the state and the distance is a weighted Euclidean distance. "Best quarter" is the 75th percentile of peers where higher is better and the 25th where lower is better.</p>
<h2 id="opportunity">Financial opportunity</h2>
<p>Rough yearly estimates if the hospital matched its peers. <strong>Length of stay</strong>: (the hospital's all-payer average length of stay minus the peer target) times its total discharges times its cost per inpatient day (operating expense times the inpatient share of charges, divided by patient days), times the share of cost assumed to vary with days (30% by default). <strong>Readmissions penalty</strong>: the average excess readmission ratio above 1.00 across the conditions scored, times Medicare inpatient payments, capped at 3%. This is a simplification of CMS's formula. <strong>Hospital-acquired condition penalty</strong>: 1% of Medicare inpatient payments. <strong>Home-county share</strong>: the gap to the peer target times the county's reported Medicare cases times the hospital's Medicare payment per discharge, times the margin kept (25% by default). These are prompts for discussion, not forecasts.</p>
<h2 id="rural-access">Rural access and closure risk</h2>
<p>Warning signs come from the latest three cost reports: operating losses in two or more years, negative total margin, current ratio below 1.0, fewer than three inpatients a day, and occupancy under 20%. "Possible" Rural Emergency Hospital fit means 50 or fewer beds, fewer than three inpatients a day and an emergency department. Distances are straight lines from county centres.</p>
<h2 id="service-lines">Service lines and clinicians</h2>
<p>Service lines group Medicare DRGs by their major diagnostic category ranges. Clinician counts come from CMS's Doctors and Clinicians Facility Affiliation and National Downloadable files, matched by NPI to each clinician's primary specialty. Only counts are kept; no clinician is named.</p>
<h2 id="post-acute">Care after discharge</h2>
<p>Nursing homes (CMS Nursing Home Provider Information, with CMS star ratings) and home health agencies (CMS Home Health Care Agencies) within 25 straight-line miles. CMS does not publish which nursing homes or agencies each hospital's patients use.</p>
<h2 id="briefing">Board briefing</h2>
<p>Each hospital has a PowerPoint briefing with editable charts built from the same figures as its pages, and the benchmark report prints to PDF from the browser.</p>
<h2>Data age</h2>
<p>CMS refreshes hospital data about every quarter, and each measure covers a collection period that is often one to three years before the release. The collection period is shown beside every measure, and every page shows when the data was loaded and the CMS release date.</p>
"""),
    "sources": ("Sources", """
<h1>Sources</h1>
<p>All data comes from public-use files in the <a href="https://data.cms.gov/provider-data/topics/hospitals">CMS Provider Data Catalog</a>, hospital topic, filtered to {state_name} where files are published by hospital or by state:</p>
<ul>{source_list}</ul>
<p>No patient-level, research or limited data sets are used. No CPT or UB-04 codes are displayed.</p>
"""),
    "about": ("About", """
<h1>About {site_name}</h1>
<p>{site_name} turns Medicare's free public hospital data into one readable page per {state_name} hospital. It is an independent publication, not affiliated with or endorsed by CMS, Medicare, HHS or any hospital, and it uses no government logos.</p>
<p>The site sets no cookies, collects no personal data and loads no third-party trackers.</p>
"""),
    "disclaimer": ("Disclaimer", """
<h1>Disclaimer</h1>
<p>This site is information, not medical advice. Figures describe past performance during each measure's collection period and may not reflect current care. Talk to your doctor when choosing a hospital.</p>
<p>The site reproduces CMS public data as published and may contain errors introduced in processing. If you find one, please <a href="/corrections/">report it</a>.</p>
"""),
    "corrections": ("Report a correction", """
<h1>Report a correction</h1>
<p>If a figure on this site does not match CMS's published data, email <a href="mailto:{contact_email}">{contact_email}</a> with the page address and the figure in question. Reported errors are answered within 5 business days.</p>
<p>If you believe CMS's own data is wrong, hospitals can contact CMS through the Hospital Quality Reporting program.</p>
"""),
}

PAGES_ES = {
    "methodology": ("Cómo se calculan las cifras", """
<h1>Metodología</h1>
<p>Todas las cifras de este sitio provienen del Provider Data Catalog de los Centros de Servicios de Medicare y Medicaid (CMS). Los valores se muestran tal como CMS los publicó. Cuando CMS no publicó un valor, el sitio muestra "No disponible" con la nota de CMS y nunca estima ni recalcula una cifra.</p>
<h2>Lo que agrega el sitio</h2>
<h3 id="texas-median">Valor de {state_name}</h3>
<p>Cuando CMS publica una cifra de {state_name} para una medida, se muestra esa cifra. Cuando no la publica (por ejemplo, la mayoría de las tasas de readmisión y mortalidad, para las que CMS solo publica cuántos hospitales están mejor o peor que el país), el sitio muestra la mediana de los valores publicados de los hospitales de {state_name}, marcada con una pequeña <sup>m</sup>. Los valores suprimidos o faltantes no se incluyen en la mediana.</p>
<h3>Orden en las páginas de medidas</h3>
<p>Las páginas de medidas ordenan los hospitales según su valor publicado, primero el más favorable cuando CMS define una dirección. Solo se ordenan los hospitales con un valor numérico publicado. Los hospitales pequeños suelen tener intervalos de confianza amplios; el intervalo aparece junto a cada valor cuando CMS lo publica.</p>
<h3>Redacción de las comparaciones</h3>
<p>La columna "Comparación de CMS" repite la categoría de CMS, como "No diferente de la tasa nacional". El sitio no agrega juicios propios.</p>
<h3>Gráficos</h3>
<p>En cada barra, T marca el valor de {state_name} y N el valor nacional.</p>
<h3>Nombres en lenguaje sencillo</h3>
<p>Los nombres de las medidas están redactados en lenguaje sencillo; el nombre oficial de CMS y su identificador aparecen en cada página de medida.</p>
<h2 id="finance">Finanzas</h2>
<p>Las cifras financieras provienen del informe de costos de Medicare más reciente de cada hospital, en el archivo Hospital Provider Cost Report de CMS. Los hospitales presentan estos informes, no se auditan antes de publicarse y cubren el año fiscal de cada hospital. Si un hospital presentó más de un informe, se usa el de cierre fiscal más reciente. El sitio calcula:</p>
<ul>
<li><strong>Margen operativo</strong>: ingreso neto por servicios a pacientes dividido entre los ingresos netos por pacientes.</li>
<li><strong>Margen total</strong>: ingreso neto dividido entre los ingresos netos por pacientes más otros ingresos.</li>
<li><strong>Parte de atención no compensada</strong>: costo de la atención no compensada (atención caritativa y deudas incobrables, al costo) dividido entre los costos totales.</li>
<li><strong>Razón corriente</strong>: activos corrientes totales divididos entre pasivos corrientes totales.</li>
<li><strong>Ocupación de camas</strong>: días de hospitalización totales divididos entre los días-cama disponibles.</li>
</ul>
<p>Los márgenes mayores que más o menos 200% se tratan como informes incompletos y no se muestran. Los grupos de comparación se basan en el número de camas del informe: 1 a 25, 26 a 99, 100 a 299 y 300 o más.</p>
<h3 id="flags">Indicadores financieros</h3>
<p>Las páginas de hospitales muestran estos indicadores objetivos cuando aplican: margen operativo negativo, margen total negativo, pasivos corrientes mayores que los activos corrientes y ocupación de camas menor de 20%. Describen un solo año de informe de costos y no son una predicción sobre ningún hospital.</p>
<p>Los grupos de comparación combinan el número de camas con la condición rural o urbana registrada en el informe de costos; los hospitales de acceso crítico y los hospitales rurales de emergencias sin esa condición se consideran rurales.</p>
<h2>Mapa y distancias</h2>
<p>La posición de cada hospital en el mapa usa el centro de su código postal (o del condado si no se encuentra el código postal), así que es aproximada. Las distancias son millas en línea recta hasta el hospital más cercano que CMS registra con servicios de emergencia; las distancias por carretera son mayores y no se incluyen los centros de emergencia independientes. Contornos de condados: Oficina del Censo de EE. UU., mediante us-atlas.</p>
<h2>Contexto del condado</h2>
<p>Las cifras de los condados provienen del archivo Medicare Geographic Variation de CMS y describen a las personas en Medicare tradicional (pago por servicio); la participación en Medicare Advantage se muestra por separado.</p>
<h2>Servicios de hospitalización de Medicare</h2>
<p>Las altas y los pagos por grupo de diagnóstico (DRG) provienen del archivo Medicare Inpatient Hospitals by Provider and Service de CMS (solo pago por servicio). CMS suprime cualquier hospital y grupo con menos de 11 altas; el sitio nunca completa esos vacíos.</p>
<h2 id="outpatient">Servicios ambulatorios de Medicare</h2>
<p>Los servicios y pagos ambulatorios por Clasificación de Pagos Ambulatorios (APC) provienen del archivo Medicare Outpatient Hospitals by Provider and Service de CMS (solo pago por servicio). CMS suprime los grupos con menos de 11 pacientes.</p>
<h2 id="penalties">Programas de pago de Medicare</h2>
<p>Medicare reduce los pagos de hospitalización bajo el programa de reducción de readmisiones (hasta 3%), los recorta 1% para la cuarta parte de hospitales con peores resultados en el programa de condiciones adquiridas en el hospital, y retiene 2% bajo el programa de compras basadas en el valor, que los hospitales recuperan según su desempeño. El sitio estima los dólares aplicando esos porcentajes a los pagos de hospitalización de Medicare de pago por servicio del hospital (archivo Medicare Inpatient Hospitals by Provider). Los ajustes reales usan los pagos DRG base y factores propios de Medicare, así que las cifras son aproximadas y suelen ser algo altas. Los hospitales de acceso crítico se pagan de otra forma y no están en estos programas.</p>
<h2 id="market">Participación de mercado y áreas de servicio</h2>
<p>El origen de los pacientes proviene del archivo Hospital Service Area de CMS: casos de hospitalización de Medicare por hospital y código postal del domicilio del paciente. CMS oculta cualquier combinación de hospital y código postal con menos de 11 casos, así que los totales son menores que todos los casos. Cada código postal se asigna al condado que contiene su centro.</p>
<h2 id="ownership">Propiedad y sistemas de salud</h2>
<p>Los propietarios provienen de los archivos Hospital Enrollments y Hospital All Owners de Medicare. Solo se muestran organizaciones con una participación de 5% o más, una participación en sociedad o control operativo. Nunca se muestran personas. Las organizaciones vinculadas a dos o más hospitales forman un sistema. Las ventas y fusiones provienen del archivo Hospital Change of Ownership.</p>
<h2 id="capabilities">Servicios y personal</h2>
<p>Los servicios, quirófanos y conteos de personal provienen del archivo Provider of Services de Medicare, que refleja la última inspección de certificación y puede estar desactualizado.</p>
<h2 id="executive">Análisis ejecutivo</h2>
<p><strong>Índice de precios de Medicare</strong>: los pagos de Medicare al hospital por sus hospitalizaciones (o servicios ambulatorios) divididos entre lo que se pagó al hospital mediano del estado por los mismos grupos, ponderado por el volumen del hospital. Requiere tres o más grupos. <strong>Razón de cargos a pagos</strong>: los cargos de lista divididos entre los pagos de Medicare por las mismas estancias. <strong>Concentración del mercado</strong>: índice Herfindahl-Hirschman de las participaciones de los hospitales que atienden a los residentes de un condado (más de 2,500 es muy concentrado), solo casos de hospitalización de Medicare.</p>
<h2 id="report">Informes comparativos</h2>
<p>Cada hospital tiene un informe imprimible que lo compara con la mediana de su grupo de comparación (camas y condición rural o urbana) y con la mediana de todos los hospitales del estado.</p>
<h2 id="peers">Hospitales comparables</h2>
<p>Los 10 hospitales comparables de cada hospital son los más parecidos del mismo tipo (agudos, de acceso crítico, infantiles o psiquiátricos), según camas, ubicación rural o urbana, riesgo promedio de los pacientes de Medicare, participación de Medicare y Medicaid en los días de hospitalización y volumen de altas de Medicare.</p>
<h2 id="opportunity">Oportunidad financiera</h2>
<p>Estimaciones anuales aproximadas si el hospital igualara a sus comparables: estancia más corta (días ahorrados por el costo por día y la parte del costo que varía, 30% por defecto), penalización por reingresos (exceso promedio sobre 1.00 por los pagos de Medicare, máximo 3%), penalización por condiciones adquiridas (1%) y participación en su condado (casos recuperados por el pago por alta y el margen, 25% por defecto). Son para iniciar una conversación, no pronósticos.</p>
<h2 id="rural-access">Acceso rural y riesgo de cierre</h2>
<p>Señales de alerta de los últimos tres informes de costos: pérdidas operativas en dos o más años, margen total negativo, razón corriente menor de 1.0, menos de tres pacientes hospitalizados al día y ocupación menor de 20%. Las distancias son en línea recta.</p>
<h2 id="service-lines">Líneas de servicio y profesionales</h2>
<p>Las líneas de servicio agrupan los GRD de Medicare por categoría diagnóstica. Los profesionales vienen de los archivos Doctors and Clinicians de CMS; solo se guardan conteos por especialidad y no se nombra a nadie.</p>
<h2 id="post-acute">Atención después del alta</h2>
<p>Hogares de ancianos y agencias de salud en el hogar a 25 millas en línea recta, con sus calificaciones de CMS. CMS no publica a dónde van los pacientes de cada hospital.</p>
<h2 id="briefing">Presentación para la junta</h2>
<p>Cada hospital tiene una presentación de PowerPoint con gráficos editables, y el informe comparativo se imprime como PDF desde el navegador.</p>
<h2>Antigüedad de los datos</h2>
<p>CMS actualiza los datos de hospitales aproximadamente cada trimestre, y cada medida cubre un período de recolección que suele ser de uno a tres años antes de la publicación. El período aparece junto a cada medida, y cada página muestra cuándo se cargaron los datos y la fecha de publicación de CMS.</p>
"""),
    "sources": ("Fuentes", """
<h1>Fuentes</h1>
<p>Todos los datos provienen de archivos de uso público del <a href="https://data.cms.gov/provider-data/topics/hospitals">CMS Provider Data Catalog</a>, tema de hospitales, filtrados a {state_name} cuando los archivos se publican por hospital o por estado. Los nombres de los conjuntos de datos se muestran como los publica CMS:</p>
<ul>{source_list}</ul>
<p>No se usan datos a nivel de paciente, de investigación ni conjuntos de datos limitados. No se muestran códigos CPT ni UB-04.</p>
"""),
    "about": ("Acerca de", """
<h1>Acerca de {site_name}</h1>
<p>{site_name} convierte los datos públicos y gratuitos de hospitales de Medicare en una página legible por cada hospital de {state_name}. Es una publicación independiente, no afiliada ni respaldada por CMS, Medicare, HHS ni ningún hospital, y no usa logotipos del gobierno.</p>
<p>El sitio no usa cookies, no recopila datos personales y no carga rastreadores de terceros.</p>
"""),
    "disclaimer": ("Aviso legal", """
<h1>Aviso legal</h1>
<p>Este sitio es información, no consejo médico. Las cifras describen el desempeño pasado durante el período de recolección de cada medida y pueden no reflejar la atención actual. Hable con su médico al elegir un hospital.</p>
<p>El sitio reproduce los datos públicos de CMS tal como se publicaron y puede contener errores introducidos al procesarlos. Si encuentra uno, por favor <a href="/corrections/">infórmelo</a>.</p>
"""),
    "corrections": ("Informar una corrección", """
<h1>Informar una corrección</h1>
<p>Si una cifra de este sitio no coincide con los datos publicados por CMS, escriba a <a href="mailto:{contact_email}">{contact_email}</a> con la dirección de la página y la cifra en cuestión. Respondemos los errores informados en un plazo de 5 días hábiles.</p>
<p>Si cree que los datos de CMS son incorrectos, los hospitales pueden comunicarse con CMS mediante el programa Hospital Quality Reporting.</p>
"""),
}
