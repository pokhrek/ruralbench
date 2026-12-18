"""Everyday words (English and Spanish) for common diagnosis groups, so people can find a service
without knowing Medicare's DRG titles. Matched against the lower-case DRG description."""

DRG_KEYWORDS = [
    ("major joint replacement", "knee hip joint replacement surgery rodilla cadera reemplazo articulación"),
    ("major hip and knee joint replacement", "knee hip joint replacement surgery rodilla cadera reemplazo"),
    ("heart failure", "chf heart corazón insuficiencia cardíaca"),
    ("septicemia", "sepsis blood infection infección sangre"),
    ("pneumonia", "lung infection neumonía pulmón"),
    ("cesarean", "c-section birth baby delivery cesárea parto bebé"),
    ("vaginal delivery", "birth baby childbirth parto bebé nacimiento"),
    ("psychoses", "mental health psychiatric salud mental psiquiátrico"),
    ("renal failure", "kidney riñón insuficiencia renal"),
    ("intracranial hemorrhage or cerebral infarction", "stroke derrame cerebral"),
    ("ischemic stroke", "stroke derrame cerebral"),
    ("percutaneous cardiovascular", "stent angioplasty heart corazón cateterismo"),
    ("spinal fusion", "back spine surgery espalda columna cirugía"),
    ("chronic obstructive pulmonary", "copd lung breathing epoc pulmón respiración"),
    ("g.i. hemorrhage", "stomach bleeding sangrado estómago"),
    ("cellulitis", "skin infection infección piel"),
    ("kidney and urinary tract infections", "uti urinary infection infección urinaria"),
    ("alcohol", "substance addiction detox alcohol drogas adicción"),
    ("drug", "substance addiction detox drogas adicción"),
    ("syncope", "fainting desmayo"),
    ("chest pain", "dolor de pecho"),
    ("diabetes", "diabetes azúcar"),
    ("hip and femur", "hip fracture broken cadera fractura"),
    ("cardiac arrhythmia", "afib atrial fibrillation heart rhythm arritmia corazón"),
    ("pulmonary embolism", "blood clot lung coágulo pulmón"),
    ("coronary bypass", "cabg heart bypass corazón"),
    ("cardiac valve", "heart valve válvula corazón"),
    ("acute myocardial infarction", "heart attack ataque cardíaco infarto"),
    ("respiratory", "breathing lung respiración pulmón"),
    ("esophagitis", "digestive stomach digestivo estómago"),
    ("bowel", "intestine colon intestino"),
    ("gallbladder", "cholecystectomy vesícula"),
    ("appendectomy", "appendix apendicitis"),
    ("hysterectomy", "uterus útero"),
    ("uterine", "uterus útero"),
    ("seizures", "epilepsy convulsiones"),
    ("dementia", "alzheimer demencia"),
    ("pacemaker", "heart device marcapasos"),
]


def drg_keywords(desc: str) -> str:
    d = (desc or "").lower().replace("&", "and")
    return " ".join(k for phrase, k in DRG_KEYWORDS if phrase in d)
