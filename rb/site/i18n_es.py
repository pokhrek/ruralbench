"""Spanish strings. The Spanish site is made by translating the rendered English pages:
exact text nodes and attributes are looked up here, numbers and dates by the patterns below.
Hospital, county and city names, and CMS's official DRG descriptions, stay as published."""
import re

ES = {
    # navigation and chrome
    "Skip to content": "Saltar al contenido", "Hospitals": "Hospitales", "Measures": "Medidas",
    "Finances": "Finanzas", "Services": "Servicios", "Compare": "Comparar", "Map": "Mapa", "Data": "Datos",
    "About": "Acerca de", "Sources": "Fuentes", "Methodology": "Metodología", "What changed": "Qué cambió",
    "Download the data": "Descargar los datos", "Disclaimer": "Aviso legal", "Report a correction": "Informar una corrección",
    "English": "English", "Español": "Español",
    "RuralBench is an independent publication. It is not affiliated with or endorsed by CMS, Medicare or any hospital. Source: Centers for Medicare & Medicaid Services, Provider Data Catalog. This site is information, not medical advice.":
        "RuralBench es una publicación independiente. No está afiliada ni respaldada por CMS, Medicare ni ningún hospital. Fuente: Centros de Servicios de Medicare y Medicaid, Provider Data Catalog. Este sitio es información, no consejo médico.",
    # common table words
    "Not available": "No disponible", "Chart": "Gráfico", "Measure": "Medida", "This hospital": "Este hospital",
    "National": "Nacional", "CMS comparison": "Comparación de CMS", "Texas": "Texas", "Hospital": "Hospital", "City": "Ciudad",
    "County": "Condado", "Type": "Tipo", "Overall stars": "Estrellas generales", "Survey stars": "Estrellas de la encuesta",
    "Would recommend": "Lo recomendarían", "Yes": "Sí", "No": "No", "Urban": "Urbano", "Cities": "Ciudades",
    "Counties": "Condados", "Discharges": "Altas", "Texas median": "Mediana de Texas", "Peer median": "Mediana del grupo",
    "Value": "Valor", "Size": "Tamaño", "Beds": "Camas", "Group": "Grupo", "Fiscal year end": "Fin del año fiscal",
    "Hospitals with a published value are listed after them.": "Los hospitales sin valor publicado aparecen después.",
    "Search": "Buscar", "Find a hospital": "Buscar un hospital", "Name, city or county": "Nombre, ciudad o condado",
    "All": "Todos", "Critical access only": "Solo acceso crítico", "Add a hospital": "Agregar un hospital", "Add": "Agregar",
    "Remove": "Quitar",
    # CMS comparison categories
    "No Different Than the National Rate": "No diferente de la tasa nacional",
    "No Different Than the National Value": "No diferente del valor nacional",
    "Better Than the National Rate": "Mejor que la tasa nacional", "Worse Than the National Rate": "Peor que la tasa nacional",
    "Better Than the National Value": "Mejor que el valor nacional", "Worse Than the National Value": "Peor que el valor nacional",
    "No Different than National Benchmark": "No diferente del punto de referencia nacional",
    "Better than the National Benchmark": "Mejor que el punto de referencia nacional",
    "Worse than the National Benchmark": "Peor que el punto de referencia nacional",
    "Number of Cases Too Small": "Número de casos demasiado pequeño", "Number of cases too small": "Número de casos demasiado pequeño",
    "No Different than expected": "No diferente de lo esperado", "Better than expected": "Mejor de lo esperado",
    "Worse than expected": "Peor de lo esperado",
    # hospital types and ownership
    "Acute Care Hospitals": "Hospitales de cuidados agudos", "Critical Access Hospitals": "Hospitales de acceso crítico",
    "Psychiatric": "Psiquiátrico", "Childrens": "Infantil", "Rural Emergency Hospital": "Hospital rural de emergencias",
    "Acute Care - Veterans Administration": "Cuidados agudos - Veteranos", "Acute Care - Department of Defense": "Cuidados agudos - Defensa",
    "Dedicated Cancer Care": "Atención oncológica", "Long-term": "Largo plazo", "Proprietary": "Con fines de lucro",
    "Voluntary non-profit - Private": "Sin fines de lucro - privado", "Voluntary non-profit - Church": "Sin fines de lucro - religioso",
    "Voluntary non-profit - Other": "Sin fines de lucro - otro", "Government - Hospital District or Authority": "Gobierno - distrito hospitalario",
    "Government - Local": "Gobierno - local", "Government - State": "Gobierno - estatal", "Physician": "Médicos",
    "Veterans Health Administration": "Administración de Salud de Veteranos", "Department of Defense": "Departamento de Defensa",
    # hospital page
    "At a glance": "De un vistazo", "Overall star rating": "Calificación general en estrellas", "Notes": "Notas",
    "Patient experience": "Experiencia del paciente", "Readmissions and unplanned visits": "Readmisiones y visitas no planificadas",
    "Deaths and complications": "Muertes y complicaciones", "Infections": "Infecciones",
    "Timely and effective care": "Atención oportuna y eficaz", "Medicare spending per beneficiary": "Gasto de Medicare por beneficiario",
    "Maternal health": "Salud materna", "Outpatient imaging": "Imágenes ambulatorias",
    "Rural emergency hospital measures": "Medidas de hospitales rurales de emergencias",
    "Medicare payment programs": "Programas de pago de Medicare", "Medicare inpatient services": "Servicios de hospitalización de Medicare",
    "Finances (Medicare cost report)": "Finanzas (informe de costos de Medicare)",
    "A ratio of 1.00 equals the national level of Medicare spending per patient for an episode of care around a hospital stay.":
        "Una razón de 1.00 equivale al nivel nacional de gasto de Medicare por paciente en un episodio de atención alrededor de una hospitalización.",
    "Nearest other hospital with an emergency department:": "Otro hospital más cercano con departamento de emergencias:",
    "map": "mapa", "methodology": "metodología", "the compare page": "la página de comparación",
    "Source: CMS Provider Data Catalog, hospital datasets:": "Fuente: CMS Provider Data Catalog, conjuntos de datos de hospitales:",
    ". Compare this hospital on": ". Compare este hospital en",
    "Operating margin": "Margen operativo", "Total margin": "Margen total", "Bed occupancy": "Ocupación de camas",
    "Net patient revenue": "Ingresos netos por pacientes", "Operating expense": "Gastos operativos", "Net income": "Ingreso neto",
    "Uncompensated care cost": "Costo de atención no compensada", "Employees (FTE)": "Empleados (tiempo completo)",
    "Uncompensated care as a share of costs": "Atención no compensada como parte de los costos",
    "Current ratio (current assets / current liabilities)": "Razón corriente (activos / pasivos corrientes)",
    "Share of inpatient days paid by Medicare": "Días de hospitalización pagados por Medicare",
    "Share of inpatient days paid by Medicaid": "Días de hospitalización pagados por Medicaid",
    "Cost-to-charge ratio": "Razón costo-cargo", "Operating margin by fiscal year": "Margen operativo por año fiscal",
    "how the ratios are calculated": "cómo se calculan las razones", "finance table for all hospitals": "tabla financiera de todos los hospitales",
    "and the": "y la", "Financial indicators to note:": "Indicadores financieros a considerar:", "What these mean": "Qué significan",
    "Negative operating margin": "Margen operativo negativo", "Negative total margin": "Margen total negativo",
    "Current liabilities exceed current assets": "Los pasivos corrientes superan los activos corrientes",
    "Bed occupancy under 20%": "Ocupación de camas inferior al 20%",
    "Medicare discharges": "Altas de Medicare", "Medicare patients": "Pacientes de Medicare", "Medicare payments": "Pagos de Medicare",
    "Medicare payment per discharge": "Pago de Medicare por alta", "Average patient risk score": "Puntaje de riesgo promedio",
    "Most common diagnosis groups": "Grupos de diagnóstico más comunes", "Diagnosis group (DRG)": "Grupo de diagnóstico (DRG)",
    "Average Medicare payment": "Pago promedio de Medicare", "Average total payment": "Pago total promedio",
    "Average charges": "Cargos promedio", "Median average Medicare payment": "Mediana del pago promedio de Medicare",
    "Inpatient services": "Servicios de hospitalización", "Diagnosis group": "Grupo de diagnóstico",
    "Median Medicare payment": "Pago mediano de Medicare",
    "Charges are the hospital's list prices; payments are what Medicare and the patient actually paid.":
        "Los cargos son los precios de lista del hospital; los pagos son lo que Medicare y el paciente realmente pagaron.",
    "No Medicare inpatient volume data for this hospital.": "No hay datos de hospitalización de Medicare para este hospital.",
    "No cost report for this hospital was found in CMS's latest cost report file.": "No se encontró un informe de costos de este hospital en el archivo más reciente de CMS.",
    "Meets CMS birthing-friendly criteria": "Cumple los criterios de parto seguro de CMS",
    "Emergency services: Yes": "Servicios de emergencia: Sí", "Emergency services: No": "Servicios de emergencia: No",
    # county page and map
    "See the map": "Ver el mapa", "People with Medicare": "Personas con Medicare", "In Medicare Advantage": "En Medicare Advantage",
    "Also on Medicaid": "También con Medicaid", "Medicare spending per person (standardized)": "Gasto de Medicare por persona (estandarizado)",
    "Emergency visits per 1,000 people": "Visitas de emergencia por cada 1,000 personas",
    "Hospital stays per 1,000 people": "Hospitalizaciones por cada 1,000 personas",
    "Medicare spending per person over time": "Gasto de Medicare por persona a lo largo del tiempo",
    "Source: CMS Medicare Geographic Variation file, people in traditional Medicare except where noted. Spending is standardized to remove regional price differences.":
        "Fuente: archivo de Variación Geográfica de Medicare de CMS, personas en Medicare tradicional salvo que se indique. El gasto está estandarizado para eliminar diferencias regionales de precios.",
    "Shade counties by": "Colorear condados por", "Number of hospitals": "Número de hospitales",
    "Distance to nearest emergency department": "Distancia al departamento de emergencias más cercano",
    "Medicare spending per person": "Gasto de Medicare por persona", "Rural and critical access only": "Solo rurales y de acceso crítico",
    "Counties farthest from an emergency department": "Condados más lejanos de un departamento de emergencias",
    "Miles to nearest emergency department": "Millas al departamento de emergencias más cercano",
    "Lowest": "Más bajo", "Highest": "Más alto", "No data or none": "Sin datos o ninguno",
    "Critical access hospital": "Hospital de acceso crítico", "Rural emergency hospital": "Hospital rural de emergencias",
    "Other hospital": "Otro hospital",
    # dashboard
    "Critical access hospitals": "Hospitales de acceso crítico", "Rural emergency hospitals": "Hospitales rurales de emergencias",
    "Counties with a hospital": "Condados con hospital", "Hospitals with an overall star rating": "Hospitales con calificación general",
    "Average overall stars (rated hospitals)": "Promedio de estrellas (hospitales calificados)", "Hospitals by type": "Hospitales por tipo",
    "Hospitals by ownership": "Hospitales por propiedad", "Largest counties": "Condados más grandes", "All counties": "Todos los condados",
    "All cities": "Todas las ciudades", "Texas against the nation": "Texas frente a la nación",
    "Finances and Medicare volumes": "Finanzas y volúmenes de Medicare",
    "Hospitals with a negative operating margin": "Hospitales con margen operativo negativo",
    "Uncompensated care cost, all hospitals": "Costo de atención no compensada, todos los hospitales",
    "Medicare inpatient discharges": "Altas hospitalarias de Medicare", "Hospital finances": "Finanzas hospitalarias",
    "Inpatient services by diagnosis group": "Servicios de hospitalización por grupo de diagnóstico",
    "T marks the Texas value and N the national value on each chart.": "En cada gráfico, T marca el valor de Texas y N el valor nacional.",
    "Not rated": "Sin calificación", "Acute care": "Cuidados agudos", "Critical access": "Acceso crítico", "Children's": "Infantil",
    "Rural emergency": "Rural de emergencias", "VA acute care": "Veteranos", "DoD acute care": "Defensa",
    "Medians by size": "Medianas por tamaño", "All hospitals": "Todos los hospitales",
    "Critical access hospitals ": "Hospitales de acceso crítico",
    "CSV files": "Archivos CSV", "JSON API": "API JSON", "Changes feed": "Fuente de cambios", "Latest data loads": "Cargas de datos recientes",
    "Hospital changes": "Cambios en hospitales", "Date": "Fecha", "What changed ": "Qué cambió", "Before": "Antes", "After": "Después",
    "Loaded": "Cargado", "Datasets updated": "Conjuntos actualizados", "Rows added, changed, removed": "Filas agregadas, cambiadas, eliminadas",
    "Page not found": "Página no encontrada",
    # measure names
    "Patient survey summary star rating": "Calificación resumida de la encuesta de pacientes",
    "Patients who would definitely recommend the hospital": "Pacientes que definitivamente recomendarían el hospital",
    "Patients who rated the hospital 9 or 10 out of 10": "Pacientes que calificaron el hospital con 9 o 10 de 10",
    "Nurses always communicated well": "Las enfermeras siempre se comunicaron bien", "Doctors always communicated well": "Los médicos siempre se comunicaron bien",
    "Patients always received help as soon as they wanted": "Los pacientes siempre recibieron ayuda en cuanto la pidieron",
    "Staff always explained medicines before giving them": "El personal siempre explicó los medicamentos antes de darlos",
    "Patients were given information about recovery at home": "Los pacientes recibieron información para recuperarse en casa",
    "Room and bathroom were always clean": "La habitación y el baño siempre estuvieron limpios",
    "Area around the room was always quiet at night": "El área alrededor de la habitación siempre estuvo tranquila de noche",
    "Care was always coordinated well": "La atención siempre estuvo bien coordinada",
    "Patients were always given help with emotional needs": "Los pacientes siempre recibieron ayuda con sus necesidades emocionales",
    "Nurse communication star rating": "Estrellas: comunicación de enfermeras", "Doctor communication star rating": "Estrellas: comunicación de médicos",
    "Responsiveness of staff star rating": "Estrellas: respuesta del personal", "Communication about medicines star rating": "Estrellas: comunicación sobre medicamentos",
    "Discharge information star rating": "Estrellas: información al alta", "Cleanliness star rating": "Estrellas: limpieza",
    "Overall hospital rating star rating": "Estrellas: calificación general del hospital", "Willingness to recommend star rating": "Estrellas: disposición a recomendar",
    "Hospital-wide unplanned readmission within 30 days": "Readmisión no planificada en 30 días (todo el hospital)",
    "Readmission after heart attack": "Readmisión después de un ataque cardíaco", "Readmission after heart failure": "Readmisión después de insuficiencia cardíaca",
    "Readmission after pneumonia": "Readmisión después de neumonía", "Readmission after COPD": "Readmisión después de EPOC",
    "Readmission after heart bypass surgery": "Readmisión después de un bypass coronario",
    "Readmission after hip or knee replacement": "Readmisión después de reemplazo de cadera o rodilla",
    "Days back in hospital after heart attack (per 100 discharges)": "Días de regreso al hospital tras ataque cardíaco (por 100 altas)",
    "Days back in hospital after heart failure (per 100 discharges)": "Días de regreso al hospital tras insuficiencia cardíaca (por 100 altas)",
    "Days back in hospital after pneumonia (per 100 discharges)": "Días de regreso al hospital tras neumonía (por 100 altas)",
    "Unplanned visits within 7 days of an outpatient colonoscopy (per 1000)": "Visitas no planificadas 7 días después de una colonoscopia (por 1000)",
    "Hospital admissions within 30 days of outpatient chemotherapy (per 100)": "Hospitalizaciones 30 días después de quimioterapia ambulatoria (por 100)",
    "Emergency visits within 30 days of outpatient chemotherapy (per 100)": "Visitas de emergencia 30 días después de quimioterapia ambulatoria (por 100)",
    "Hospital visits within 7 days of outpatient surgery (ratio)": "Visitas al hospital 7 días después de cirugía ambulatoria (razón)",
    "Hospital-wide death rate within 30 days": "Tasa de mortalidad en 30 días (todo el hospital)",
    "Death rate for heart attack patients": "Tasa de mortalidad por ataque cardíaco", "Death rate for heart failure patients": "Tasa de mortalidad por insuficiencia cardíaca",
    "Death rate for pneumonia patients": "Tasa de mortalidad por neumonía", "Death rate for COPD patients": "Tasa de mortalidad por EPOC",
    "Death rate for stroke patients": "Tasa de mortalidad por derrame cerebral", "Death rate for heart bypass surgery patients": "Tasa de mortalidad por bypass coronario",
    "Complications after hip or knee replacement": "Complicaciones tras reemplazo de cadera o rodilla",
    "Serious complications (patient safety composite)": "Complicaciones graves (indicador de seguridad del paciente)",
    "Pressure ulcers (per 1000 discharges)": "Úlceras por presión (por 1000 altas)",
    "Collapsed lung caused by a medical procedure (per 1000)": "Pulmón colapsado por un procedimiento médico (por 1000)",
    "Hip fracture after a fall in the hospital (per 1000)": "Fractura de cadera por caída en el hospital (por 1000)",
    "Serious bleeding after surgery (per 1000)": "Sangrado grave después de cirugía (por 1000)",
    "Kidney injury needing dialysis after surgery (per 1000)": "Lesión renal con diálisis después de cirugía (por 1000)",
    "Breathing failure after surgery (per 1000)": "Insuficiencia respiratoria después de cirugía (por 1000)",
    "Blood clots after surgery (per 1000)": "Coágulos después de cirugía (por 1000)", "Blood infection after surgery (per 1000)": "Infección de la sangre después de cirugía (por 1000)",
    "Surgical wound splitting open after abdominal surgery (per 1000)": "Apertura de la herida tras cirugía abdominal (por 1000)",
    "Accidental cuts and tears during abdominal procedures (per 1000)": "Cortes accidentales en procedimientos abdominales (por 1000)",
    "Central line bloodstream infections (standardized infection ratio)": "Infecciones de la sangre por vía central (razón estandarizada)",
    "Catheter-associated urinary tract infections (standardized infection ratio)": "Infecciones urinarias por catéter (razón estandarizada)",
    "Surgical site infections after colon surgery (standardized infection ratio)": "Infecciones tras cirugía de colon (razón estandarizada)",
    "Surgical site infections after abdominal hysterectomy (standardized infection ratio)": "Infecciones tras histerectomía abdominal (razón estandarizada)",
    "MRSA bloodstream infections (standardized infection ratio)": "Infecciones de la sangre por SARM (razón estandarizada)",
    "C. difficile intestinal infections (standardized infection ratio)": "Infecciones intestinales por C. difficile (razón estandarizada)",
    "Median time in the emergency department before leaving (minutes)": "Tiempo mediano en emergencias antes de salir (minutos)",
    "Median time in the emergency department for psychiatric patients (minutes)": "Tiempo mediano en emergencias para pacientes psiquiátricos (minutos)",
    "Median time in the emergency department before leaving excluding transfers (minutes)": "Tiempo mediano en emergencias sin traslados (minutos)",
    "Median time in the emergency department for transferred patients (minutes)": "Tiempo mediano en emergencias para pacientes trasladados (minutos)",
    "Patients who left the emergency department before being seen": "Pacientes que salieron de emergencias sin ser atendidos",
    "Stroke patients who got a brain scan within 45 minutes of arrival": "Pacientes con derrame que recibieron un escáner en 45 minutos",
    "Sepsis patients who got appropriate care": "Pacientes con sepsis que recibieron la atención adecuada",
    "Severe sepsis care within 3 hours": "Atención de sepsis grave en 3 horas", "Septic shock care within 3 hours": "Atención de choque séptico en 3 horas",
    "Appropriate follow-up interval after a normal colonoscopy": "Intervalo de seguimiento adecuado tras colonoscopia normal",
    "Improvement in visual function after cataract surgery": "Mejora de la visión tras cirugía de cataratas",
    "Healthcare workers given flu vaccine": "Personal de salud vacunado contra la gripe",
    "Patients given treatment to prevent blood clots": "Pacientes con tratamiento para prevenir coágulos",
    "Intensive care patients given treatment to prevent blood clots": "Pacientes de cuidados intensivos con tratamiento para prevenir coágulos",
    "Stroke patients discharged on blood clot prevention medicine": "Pacientes con derrame dados de alta con medicamento anticoagulante",
    "Stroke patients with atrial fibrillation discharged on anticoagulants": "Pacientes con derrame y fibrilación auricular dados de alta con anticoagulantes",
    "Stroke patients given clot prevention medicine by end of day 2": "Pacientes con derrame con anticoagulante antes del segundo día",
    "Patients prescribed opioids and benzodiazepines together": "Pacientes con opioides y benzodiacepinas a la vez",
    "Emergency department volume": "Volumen del departamento de emergencias",
    "Medicare spending per patient (ratio to national)": "Gasto de Medicare por paciente (razón frente a la nacional)",
    "Excess readmission ratio: heart attack (penalty program)": "Razón de readmisión excesiva: ataque cardíaco (programa de sanciones)",
    "Excess readmission ratio: heart failure (penalty program)": "Razón de readmisión excesiva: insuficiencia cardíaca (programa de sanciones)",
    "Excess readmission ratio: pneumonia (penalty program)": "Razón de readmisión excesiva: neumonía (programa de sanciones)",
    "Excess readmission ratio: COPD (penalty program)": "Razón de readmisión excesiva: EPOC (programa de sanciones)",
    "Excess readmission ratio: heart bypass surgery (penalty program)": "Razón de readmisión excesiva: bypass coronario (programa de sanciones)",
    "Excess readmission ratio: hip or knee replacement (penalty program)": "Razón de readmisión excesiva: cadera o rodilla (programa de sanciones)",
    "Hospital-acquired condition program total score": "Puntaje total del programa de condiciones adquiridas en el hospital",
    "Payment reduced under the hospital-acquired condition program": "Pago reducido por el programa de condiciones adquiridas en el hospital",
    "Value-based purchasing total performance score (out of 100)": "Compras basadas en valor: puntaje total (de 100)",
    "Value-based purchasing: clinical outcomes domain (weighted)": "Compras basadas en valor: resultados clínicos (ponderado)",
    "Value-based purchasing: person and community engagement domain (weighted)": "Compras basadas en valor: participación de la persona y la comunidad (ponderado)",
    "Value-based purchasing: safety domain (weighted)": "Compras basadas en valor: seguridad (ponderado)",
    "Value-based purchasing: efficiency and cost domain (weighted)": "Compras basadas en valor: eficiencia y costo (ponderado)",
    "Meets Medicare's electronic health record interoperability criteria": "Cumple los criterios de interoperabilidad de registros electrónicos de Medicare",
    "Abdomen CT scans done twice (with and without contrast)": "Tomografías abdominales hechas dos veces (con y sin contraste)",
    "Patients called back after a screening mammogram": "Pacientes llamadas de nuevo tras una mamografía de detección",
    "Cesarean births among first-time low-risk mothers": "Cesáreas en madres primerizas de bajo riesgo",
    "Severe complications during birth (per 10000 deliveries)": "Complicaciones graves en el parto (por 10000 partos)",
    "Severe complications during birth excluding transfusion-only cases (per 10000)": "Complicaciones graves en el parto sin casos solo de transfusión (por 10000)",
    "Takes part in a statewide maternal safety program": "Participa en un programa estatal de seguridad materna",
    # footnotes (CMS)
    "(1) The number of cases/patients is too few to report.": "(1) El número de casos o pacientes es demasiado pequeño para informar.",
    "(5) Results are not available for this reporting period.": "(5) No hay resultados para este período.",
    "(7) No cases met the criteria for this measure.": "(7) Ningún caso cumplió los criterios de esta medida.",
    "(12) This measure does not apply to this hospital for this reporting period.": "(12) Esta medida no aplica a este hospital en este período.",
    "(13) Results cannot be calculated for this reporting period.": "(13) No se pueden calcular resultados para este período.",
    "(15) The number of cases/patients is too few to report a star rating.": "(15) Hay muy pocos casos o pacientes para dar una calificación en estrellas.",
    "(19) Data are shown only for hospitals that participate in the Inpatient Quality Reporting (IQR) and Outpatient Quality Reporting (OQR) programs.":
        "(19) Solo se muestran datos de hospitales que participan en los programas de informes de calidad de CMS (IQR y OQR).",
}

ES.update({'Texas hospital median': 'Mediana de hospitales de Texas', 'Texas (hospital median)': 'Texas (mediana de hospitales)', 'Texas hospitals with a published value': 'Hospitales de Texas con valor publicado', 'Texas hospitals': 'Hospitales de Texas', 'Listed in order of the published value, most favourable first. Hospitals without a published value are listed after them.': 'Ordenados por el valor publicado, primero el más favorable. Los hospitales sin valor publicado aparecen después.', 'Listed in order of the published value. Hospitals without a published value are listed after them.': 'Ordenados por el valor publicado. Los hospitales sin valor publicado aparecen después.', 'Each measure shows its collection period. "Not available" means CMS did not publish a value; this site never estimates one. Figures marked': 'Cada medida muestra su período de recolección. "No disponible" significa que CMS no publicó un valor; este sitio nunca lo estima. Las cifras marcadas con', 'are the median of Texas hospitals because CMS publishes no Texas figure for that measure (': 'son la mediana de los hospitales de Texas porque CMS no publica una cifra de Texas para esa medida (', '). T and N on each chart mark the Texas and national values.': '). T y N en cada gráfico marcan los valores de Texas y nacional.', 'On these charts T marks the peer-group median and N the Texas median. See': 'En estos gráficos, T marca la mediana del grupo de comparación y N la mediana de Texas. Vea', 'There are too few measures or measure groups reported to calculate a star rating or measure group score.': 'Hay muy pocas medidas o grupos de medidas informados para calcular una calificación en estrellas o un puntaje de grupo.', 'Not Applicable (our hospital does not provide inpatient labor/delivery care)': 'No aplica (el hospital no ofrece atención de parto con hospitalización)', 'Data are shown only for hospitals that participate in the Inpatient Quality Reporting (IQR) and Outpatient Quality Reporting (OQR) programs.': 'Solo se muestran datos de hospitales que participan en los programas de informes de calidad de CMS (IQR y OQR).', 'Results are not available for this reporting period.': 'No hay resultados para este período.', 'Overall star ratings are not calculated for Department of Defense (DoD) hospitals.': 'No se calculan calificaciones generales para los hospitales del Departamento de Defensa (DoD).', '(3) Results are based on a shorter time period than required.': '(3) Los resultados se basan en un período más corto que el requerido.', '(2) Data submitted were based on a sample of cases/patients.': '(2) Los datos enviados se basan en una muestra de casos o pacientes.', '(4) Data suppressed by CMS for one or more quarters.': '(4) CMS suprimió los datos de uno o más trimestres.', '(6) Fewer than 100 patients completed the HCAHPS survey. Use these scores with caution, as the number of surveys may be too low to reliably assess hospital performance.': '(6) Menos de 100 pacientes completaron la encuesta HCAHPS. Use estos puntajes con precaución, ya que el número de encuestas puede ser demasiado bajo para evaluar al hospital de forma confiable.', '(8) The lower limit of the confidence interval cannot be calculated if the number of observed infections equals zero.': '(8) El límite inferior del intervalo de confianza no se puede calcular si el número de infecciones observadas es cero.', '(29) This measure was calculated using partial performance period data due to a CMS-approved exception.': '(29) Esta medida se calculó con datos parciales del período por una excepción aprobada por CMS.', 'Negative operating margin': 'Margen operativo negativo', 'Negative total margin': 'Margen total negativo', 'Current liabilities exceed current assets': 'Los pasivos corrientes superan a los activos corrientes', 'hospital directory': 'directorio de hospitales', 'The page may have moved. Try the': 'Es posible que la página se haya movido. Pruebe el', 'Page not found': 'Página no encontrada', 'Texas hospitals: Medicare quality and cost data': 'Hospitales de Texas: datos de calidad y costos de Medicare', 'Texas hospital quality and cost data | RuralBench': 'Datos de calidad y costos de hospitales de Texas | RuralBench', 'Medicare inpatient services in Texas': 'Servicios de hospitalización de Medicare en Texas', 'Medicare inpatient services in Texas | RuralBench': 'Servicios de hospitalización de Medicare en Texas | RuralBench', 'Medicare hospital stays and payments by diagnosis group at Texas hospitals.': 'Estancias y pagos de Medicare por grupo de diagnóstico en hospitales de Texas.', 'All Texas hospitals': 'Todos los hospitales de Texas', 'All Texas hospitals | RuralBench': 'Todos los hospitales de Texas | RuralBench', 'Not Available': 'No disponible', 'Texas hospitals by city': 'Hospitales de Texas por ciudad', 'Texas hospitals by city | RuralBench': 'Hospitales de Texas por ciudad | RuralBench', 'Texas hospitals listed by city.': 'Hospitales de Texas por ciudad.', 'Texas hospitals by county': 'Hospitales de Texas por condado', 'Texas hospitals by county | RuralBench': 'Hospitales de Texas por condado | RuralBench', 'Texas hospitals listed by county.': 'Hospitales de Texas por condado.', 'Download the data | RuralBench': 'Descargar los datos | RuralBench', ': one row per hospital with headline figures': ': una fila por hospital con las cifras principales', ': every published measure for every hospital': ': cada medida publicada de cada hospital', ': cost report figures and ratios': ': cifras y razones de los informes de costos', ': Medicare discharges and payments by hospital and diagnosis group': ': altas y pagos de Medicare por hospital y grupo de diagnóstico', ': Medicare population and spending by county and year': ': población y gasto de Medicare por condado y año', 'A read-only, static JSON API. No key, no rate limit beyond fair use.': 'Una API JSON estática de solo lectura. Sin clave y sin límite más allá del uso razonable.', ': API description and data dates': ': descripción de la API y fechas de los datos', ': every hospital with headline figures': ': todos los hospitales con las cifras principales', ': one hospital with all measures, finances and services, for example': ': un hospital con todas sus medidas, finanzas y servicios, por ejemplo', ': measure definitions with Texas and national values': ': definiciones de medidas con valores de Texas y nacionales', ': diagnosis groups with Texas totals': ': grupos de diagnóstico con totales de Texas', 'the Atom feed': 'el canal Atom', 'in any feed reader to hear when ratings or key figures change, or see the': 'en cualquier lector de canales para saber cuándo cambian las calificaciones o las cifras clave, o vea la', 'Free CSV downloads and a JSON API for Texas hospital data.': 'Descargas CSV gratuitas y una API JSON con datos de hospitales de Texas.', 'Every measure shown on hospital pages, grouped by topic.': 'Todas las medidas de las páginas de hospitales, agrupadas por tema.', 'Every Medicare hospital measure shown on this site, in plain English.': 'Todas las medidas de hospitales de Medicare de este sitio, en lenguaje sencillo.', 'Changes in star ratings and headline figures between data loads, newest first.': 'Cambios en las calificaciones y cifras principales entre cargas de datos, primero los más recientes.', 'Follow the feed': 'Seguir el canal', 'No hospital-level changes have been recorded yet. Changes appear here after the next CMS release is loaded.': 'Todavía no se han registrado cambios por hospital. Los cambios aparecerán aquí después de cargar la próxima publicación de CMS.', 'Changes in Texas hospital ratings and figures between Medicare data releases.': 'Cambios en las calificaciones y cifras de hospitales de Texas entre publicaciones de datos de Medicare.', 'Texas hospital finances': 'Finanzas de hospitales de Texas', 'Operating margins, revenue, uncompensated care and cash for Texas hospitals from Medicare cost reports.': 'Márgenes operativos, ingresos y atención no compensada de hospitales de Texas según los informes de costos de Medicare.', 'Rural and critical access hospitals in Texas': 'Hospitales rurales y de acceso crítico en Texas', 'Many have too few cases for CMS to publish some measures.': 'Muchos tienen muy pocos casos para que CMS publique algunas medidas.', 'Critical access and rural emergency hospitals in Texas with Medicare measures.': 'Hospitales de acceso crítico y rurales de emergencias en Texas con medidas de Medicare.', 'Compare hospitals': 'Comparar hospitales', 'Choose up to four hospitals to see their measures side by side.': 'Elija hasta cuatro hospitales para ver sus medidas lado a lado.', "The compare page needs JavaScript. Every hospital's figures are also on its own page; see the": 'La página de comparación necesita JavaScript. Las cifras de cada hospital también están en su propia página; vea el', 'Compare up to four hospitals side by side.': 'Compare hasta cuatro hospitales lado a lado.', 'Map of Texas hospitals': 'Mapa de hospitales de Texas', 'Counties are shaded by the chosen layer; dots are hospitals (orange: critical access, purple: rural emergency, dark: other). Hospital positions are approximate (ZIP code centre). Select a county or hospital to open its page.': 'Los condados se colorean según la capa elegida; los puntos son hospitales (naranja: acceso crítico, morado: rural de emergencias, oscuro: otros). Las posiciones son aproximadas (centro del código postal). Seleccione un condado u hospital para abrir su página.', 'Map of Texas hospitals and counties, with distance to the nearest emergency department.': 'Mapa de hospitales y condados de Texas, con la distancia al departamento de emergencias más cercano.', "Straight-line distance from each county's geographic centre to the nearest hospital listed with emergency services. Driving distances are longer. Free-standing emergency centres are not included.": 'Distancia en línea recta desde el centro geográfico de cada condado hasta el hospital más cercano con servicios de emergencia. Las distancias por carretera son mayores. No se incluyen los centros de emergencia independientes.'})

ES.update({
    "(10) Very few patients were eligible for the CAHPS survey. The scores shown reflect fewer than 50 completed surveys. Use these scores with caution, as the number of surveys may be too low to reliably assess facility performance.":
        "(10) Muy pocos pacientes eran elegibles para la encuesta CAHPS. Los puntajes reflejan menos de 50 encuestas completadas. Úselos con precaución, ya que el número de encuestas puede ser demasiado bajo para evaluar al centro de forma confiable.",
    "What changed": "Qué cambió",
})

ES.update({
    "Search for hospitals, add them to your list, then compare up to six side by side: quality, patient experience, prices and finances.":
        "Busque hospitales, agréguelos a su lista y compare hasta seis lado a lado: calidad, experiencia del paciente, precios y finanzas.",
    "All hospitals": "Todos los hospitales", "Selected": "Seleccionados", "Search hospitals by name, city or county": "Buscar hospitales por nombre, ciudad o condado",
    "Search by name, city or county": "Buscar por nombre, ciudad o condado", "Show": "Mostrar", "Critical access": "Acceso crítico",
    "Has emergency": "Con emergencias", "Clear": "Borrar", "Remove": "Quitar",
    "Tip: double-click a hospital, or press Enter, to add or remove it. You can select several at once.":
        "Consejo: haga doble clic en un hospital, o presione Enter, para agregarlo o quitarlo. Puede seleccionar varios a la vez.",
    "Compare up to six hospitals side by side.": "Compare hasta seis hospitales lado a lado.",
    "Compare prices and quality": "Comparar precios y calidad",
    "Payments for this service at each hospital, beside the hospital's quality results. Type a city, county or hospital to narrow the list, tick up to six hospitals and compare them in full.":
        "Pagos por este servicio en cada hospital, junto a sus resultados de calidad. Escriba una ciudad, condado u hospital para reducir la lista, marque hasta seis hospitales y compárelos en detalle.",
    "Filter by city, county or hospital": "Filtrar por ciudad, condado u hospital", "Compare selected": "Comparar seleccionados",
    "Select": "Seleccionar", "Average Medicare payment": "Pago promedio de Medicare", "Average total payment": "Pago total promedio",
    "Average charges": "Cargos promedio", "Death rate": "Tasa de mortalidad", "Readmission rate": "Tasa de readmisión",
    "Death and readmission rates are each hospital's hospital-wide 30-day rates; lower is better. Stars and \"would recommend\" come from CMS's ratings and patient survey. Medicare payments are for people in traditional Medicare; what you pay depends on your insurance.":
        "Las tasas de mortalidad y readmisión son las tasas de 30 días de todo el hospital; más bajo es mejor. Las estrellas y \"lo recomendarían\" provienen de las calificaciones y la encuesta de pacientes de CMS. Los pagos de Medicare son para personas en Medicare tradicional; lo que usted paga depende de su seguro.",
    "Find a service": "Buscar un servicio", "For example: knee, heart failure, sepsis": "Por ejemplo: rodilla, insuficiencia cardíaca, sepsis",
    "Diagnosis group": "Grupo de diagnóstico", "Median Medicare payment": "Pago mediano de Medicare",
})

ES.update({
    "Ask": "Preguntar", "Ask a question": "Hacer una pregunta", "Your question": "Su pregunta",
    "Ask in plain English or Spanish about Texas hospitals: prices for a service, quality, ratings, or which hospitals are near a town. Answers come only from the figures on this site and link to the pages they use.":
        "Pregunte en español o en inglés sobre hospitales de Texas: precios de un servicio, calidad, calificaciones o qué hospitales están cerca de un pueblo. Las respuestas usan solo las cifras de este sitio y enlazan a las páginas que usan.",
    "Questions need JavaScript. You can still": "Las preguntas necesitan JavaScript. Aún puede",
    "search hospitals": "buscar hospitales", "find a service": "buscar un servicio", "compare hospitals": "comparar hospitales",
    "For example: Which hospitals near Lubbock have the lowest Medicare payment for a knee replacement?":
        "Por ejemplo: ¿Qué hospitales cerca de Lubbock tienen el pago de Medicare más bajo por un reemplazo de rodilla?",
    "Try:": "Pruebe:",
    "Cheapest hospitals for heart failure care in Houston": "Hospitales más económicos para insuficiencia cardíaca en Houston",
    "Which rural hospitals in West Texas have 4 or 5 stars?": "¿Qué hospitales rurales del oeste de Texas tienen 4 o 5 estrellas?",
    "How far is the nearest emergency room from Alpine?": "¿A qué distancia está la sala de emergencias más cercana de Alpine?",
    "Questions are answered by Google Gemini using this site's public data. Google may use questions to improve its products, so please don't include names, health details or anything personal. Answers can be wrong: check the linked pages, and talk to your doctor and insurer before choosing care. This is information, not medical advice.":
        "Las preguntas las responde Google Gemini con los datos públicos de este sitio. Google puede usar las preguntas para mejorar sus productos, así que no incluya nombres, datos de salud ni nada personal. Las respuestas pueden tener errores: revise las páginas enlazadas y hable con su médico y su seguro antes de elegir atención. Esto es información, no consejo médico.",
    "Ask plain-English questions about Texas hospital prices and quality, answered from Medicare data.":
        "Haga preguntas sobre precios y calidad de hospitales de Texas, respondidas con datos de Medicare.",
})

MONTHS = {"Jan": "ene", "Feb": "feb", "Mar": "mar", "Apr": "abr", "May": "may", "Jun": "jun", "Jul": "jul", "Aug": "ago",
          "Sep": "sep", "Oct": "oct", "Nov": "nov", "Dec": "dic"}

# (regex, replacement) applied in order to strings not found in ES. A callable gets (match, tr).

def _t(tr, x):
    return tr(x)


def _county(name):
    return f"Condado de {name}"


def _domain_no(m, tr):
    return f"CMS no publicó medidas de {tr(m.group(1)[0].upper() + m.group(1)[1:]).lower()} para este hospital."


def _bed_group(s):
    s = re.sub(r"^(\d+) to (\d+) beds", r"\1 a \2 camas", s)
    s = re.sub(r"^(\d+) or more beds", r"\1 o más camas", s)
    return s.replace(", urban", ", urbano").replace(", rural", ", rural").replace("Unknown", "Desconocido")


def _hosp_count(m, tr):
    n, word, cah = m.group(1), m.group(2), m.group(3)
    out = f"{n} hospital" + ("es" if word == "hospitals" else "")
    if cah:
        out += f", incluido{'s' if cah != '1' else ''} {cah} de acceso crítico"
    out += "."
    if m.group(4):
        out += f" Calificación general promedio en estrellas entre los {m.group(4)} calificados: {m.group(5)}"
    return out


PATTERNS = [
    (r"^Data loaded (.+) · CMS release (.+)$", r"Datos cargados \1 · Publicación de CMS \2"),
    (r"^(\d) out of 5 stars$", r"\1 de 5 estrellas"),
    (r"^(\d) stars?$", lambda m, tr: f"{m.group(1)} estrella" + ("" if m.group(1) == "1" else "s")),
    (r"^\((-?[\d.,]+%?) to (-?[\d.,]+%?)\)$", r"(\1 a \2)"),
    (r"^Texas (.+) · National (.+)$", lambda m, tr: f"Texas {tr(m.group(1))} · Nacional {tr(m.group(2))}"),
    (r"^Texas median (.+)$", r"Mediana de Texas \1"),
    (r"^Peer median (.+)$", r"Mediana del grupo \1"),
    (r"^, about ([\d.]+) miles away in a straight line \($", r", a unas \1 millas en línea recta ("),
    (r"^, about ([\d.]+) miles away in a straight line\.?$", r", a unas \1 millas en línea recta."),
    (r"^([\d,]+) beds$", r"\1 camas"),
    (r"^(\d+ (?:to \d+|or more) beds(?:, (?:urban|rural))?)$", lambda m, tr: _bed_group(m.group(1))),
    (r"^Diagnosis-related group (\S+) Medicare fee-for-service stays in (\d{4}) at Texas hospitals with (\d+) or more discharges in this group\.$",
     r"Grupo de diagnóstico \1. Estancias de Medicare de pago por servicio en \2 en hospitales de Texas con \3 o más altas en este grupo."),
    (r"^Medicare fee-for-service inpatient stays in (\d{4})\. CMS leaves out any service with fewer than (\d+) discharges\.$",
     r"Estancias de hospitalización de Medicare de pago por servicio en \1. CMS omite cualquier servicio con menos de \2 altas."),
    (r"^Distance from the centre of the county to the nearest hospital emergency department: about ([\d.]+) miles in a straight line\.$",
     r"Distancia del centro del condado al departamento de emergencias de hospital más cercano: unas \1 millas en línea recta."),
    (r"^(\d+) (hospitals?)(?:, including (\d+) critical access)?\.(?: Average overall star rating among the (\d+) rated: ([\d.]+))?$", _hosp_count),
    (r"^From the hospital's cost report for the fiscal year (.+?) to (.+?) as filed with CMS\. Cost reports are self-reported and unaudited\. Peer group: (.+?) \((\d+) Texas hospitals with a cost report\)\.$",
     lambda m, tr: f"Del informe de costos del hospital para el año fiscal {m.group(1)} a {m.group(2)}, presentado a CMS. Los informes de costos son autodeclarados y no auditados. Grupo de comparación: {_bed_group(m.group(3))} ({m.group(4)} hospitales de Texas con informe de costos)."),
    (r"^((?:Negative operating margin|Negative total margin|Current liabilities exceed current assets|Bed occupancy under \d+%)(?:; )?)+\.$",
     lambda m, tr: "; ".join(tr(x) for x in m.group(0).rstrip(".").split("; ")) + "."),
    (r"^Select (.+)$", r"Seleccionar \1"),
    (r"^Bed occupancy under (\d+)%$", r"Ocupación de camas menor de \1%"),
    (r"^(\(\d+\) .+?)(?= \(\d+\) )(.+)$", lambda m, tr: " ".join(tr(x) for x in re.split(r" (?=\(\d+\) )", m.group(0)))),
    (r"^CMS published no (.+) measures for this hospital\.$", _domain_no),
    (r"^Hospitals in (.+) County, Texas$", r"Hospitales en el condado de \1, Texas"),
    (r"^Hospitals in (.+), Texas$", r"Hospitales en \1, Texas"),
    (r"^(\d+) hospitals? in (.+) County, Texas, with Medicare star ratings and survey results\.$",
     r"\1 hospital(es) en el condado de \2, Texas, con calificaciones en estrellas de Medicare y resultados de encuestas."),
    (r"^(\d+) hospitals? in (.+), Texas, with Medicare star ratings and survey results\.$",
     r"\1 hospital(es) en \2, Texas, con calificaciones en estrellas de Medicare y resultados de encuestas."),
    (r"^Hospitals in (.+) County, Texas \| (.+)$", r"Hospitales en el condado de \1, Texas | \2"),
    (r"^Hospitals in (.+), Texas \| (.+)$", r"Hospitales en \1, Texas | \2"),
    (r"^(.+) in Texas hospitals \| (.+)$", lambda m, tr: f"{tr(m.group(1))} en hospitales de Texas | {m.group(2)}"),
    (r"^› (.+)$", lambda m, tr: "› " + tr(m.group(1))),
    (r"^(.+): Texas and national values and every Texas hospital's published result\.$",
     lambda m, tr: f"{tr(m.group(1))}: valores de Texas y nacionales, y el resultado publicado de cada hospital de Texas."),
    (r"^DRG (\S+) (.+) in Texas \| (.+)$", r"DRG \1 \2 en Texas | \3"),
    (r"^(.+): Medicare discharges and payments at Texas hospitals\.$", r"\1: altas y pagos de Medicare en hospitales de Texas."),
    (r"^Medicare quality, patient experience and cost measures for (.+) in (.+), Texas, compared with Texas and national figures\.$",
     r"Medidas de calidad, experiencia del paciente y costo de Medicare para \1 en \2, Texas, comparadas con cifras de Texas y nacionales."),
    (r"^CMS name: (.*?)(?: A (lower|higher) value is better\.)?(?: Collection period (.+))?$",
     lambda m, tr: "Nombre de CMS: " + m.group(1) + ({"lower": " Un valor más bajo es mejor.", "higher": " Un valor más alto es mejor."}.get(m.group(2), "")) + (f" Período de recolección {m.group(3)}" if m.group(3) else "")),
    (r"^(.+), latest data year \(data\.cms\.gov\)$", r"\1, último año de datos (data.cms.gov)"),
    (r"^(.+), (\d) year\(s\) before latest, latest data year \(data\.cms\.gov\)$", r"\1, \2 año(s) antes del último (data.cms.gov)"),
    (r"^([^|]+) \| RuralBench$", lambda m, tr: tr(m.group(1)) + " | RuralBench"),
    (r"(^|· )([A-Z][A-Za-z.' ]+?) County(?=$| ·)", lambda m, tr: m.group(1) + _county(m.group(2))),
    (r"^(\d+) hospitals\. Search, filter and sort; every hospital has its own page\.$", r"\1 hospitales. Busque, filtre y ordene; cada hospital tiene su propia página."),
    (r"^Directory of (\d+) Texas hospitals with star ratings and patient survey results\.$", r"Directorio de \1 hospitales de Texas con calificaciones en estrellas y resultados de encuestas de pacientes."),
    (r"^Plain-English pages for all (\d+) Texas hospitals in Medicare's public data, compared against Texas and national figures\.$", r"Páginas en lenguaje sencillo para los \1 hospitales de Texas en los datos públicos de Medicare, comparados con cifras de Texas y nacionales."),
    (r"^Medicare quality, patient experience and cost data for all (\d+) Texas hospitals\.$", r"Datos de calidad, experiencia del paciente y costos de Medicare para los \1 hospitales de Texas."),
    (r"^CMS does not rate every hospital; (\d+) have no overall rating\.$", r"CMS no califica a todos los hospitales; \1 no tienen calificación general."),
    (r"^Median operating margin \((\d+) cost reports\)$", r"Margen operativo mediano (\1 informes de costos)"),
    (r"^Medicare fee-for-service hospital stays in (\d{4}) by diagnosis-related group \(DRG\), the groups Medicare uses to pay for a hospital stay\. (\d+) groups across Texas hospitals\. CMS leaves out any hospital with fewer than (\d+) discharges in a group\.$",
     r"Estancias hospitalarias de Medicare de pago por servicio en \1 por grupo de diagnóstico (DRG), los grupos que Medicare usa para pagar una hospitalización. \2 grupos en hospitales de Texas. CMS omite cualquier hospital con menos de \3 altas en un grupo."),
    (r"^Every table behind this site, free to reuse\. Files are rebuilt with each data load \(data loaded (.+)\)\. Please credit the Centers for Medicare & Medicaid Services as the source\.$",
     r"Todas las tablas de este sitio, de uso libre. Los archivos se regeneran con cada carga de datos (datos cargados \1). Por favor cite a los Centros de Servicios de Medicare y Medicaid como fuente."),
    (r"^Figures from each hospital's latest Medicare cost report\. Cost reports are self-reported and unaudited; hospitals' fiscal years differ\. (\d+) of (\d+) hospitals have a cost report in CMS's file\. See$",
     r"Cifras del informe de costos de Medicare más reciente de cada hospital. Los informes son autodeclarados y no auditados; los años fiscales de los hospitales difieren. \1 de \2 hospitales tienen un informe de costos en el archivo de CMS. Vea"),
    (r"^(\d+) critical access hospitals and (\d+) rural emergency hospitals\. Critical access hospitals are small rural hospitals with 25 or fewer inpatient beds; rural emergency hospitals provide emergency and outpatient care without inpatient stays\. (.*)$",
     lambda m, tr: f"{m.group(1)} hospitales de acceso crítico y {m.group(2)} hospitales rurales de emergencias. Los hospitales de acceso crítico son hospitales rurales pequeños con 25 camas o menos; los hospitales rurales de emergencias ofrecen atención de emergencia y ambulatoria sin hospitalización. " + tr(m.group(3))),
    (r"^(.+), (\d) year\(s\) before latest, último año de datos \(data\.cms\.gov\)$", r"\1, \2 año(s) antes del último (data.cms.gov)"),
]
