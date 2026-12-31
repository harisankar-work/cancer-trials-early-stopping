"""Group each trial's free-text conditions into one cancer type.

Rules read the title and conditions. A trial matching two or more
organ groups is 'Multiple types'. This is a rough keyword grouping, not a
clinical classification.
"""
import re

GROUPS = {
    "Breast": r"breast|\btnbc\b|\bdcis\b|mammary",
    "Lung": r"lung|nsclc|sclc|bronchogenic|bronchial|mesotheliom|pulmonary (?:neoplasm|cancer|carcin)",
    "Prostate": r"prostat|\bm?crpc\b",
    "Colorectal and anal": r"colorect|\bcolon|rectal|rectum|\banal\b|\banus\b|\bm?crc\b",
    "Liver, bile duct and pancreas": r"hepatocell|liver|hepatic|hepatoma|\bhcc\b|biliary|bile duct|cholangio|gallbladder|pancrea",
    "Stomach and oesophagus": r"gastric|stomach|esophag|oesophag|gastroesoph|gastro-esoph|\bgej\b",
    "Kidney, bladder and testis": r"\brenal|kidney|bladder|urotheli|testic|testis|seminom|penile|ureter|transitional cell",
    "Gynaecological": r"ovar|cervix|cervical|endometri|uter(?:us|ine)|fallopian|vulv|vagin|gyn(?:a)?ecolog|primary peritoneal|trophoblast",
    "Blood: leukaemia and related": r"leuk(?:a)?emi|\baml\b|\bcll\b|\bcml\b|myelodysplas|\bmds\b|myeloproliferat|myelofib|polycyth|thrombocythemia",
    "Blood: lymphoma": r"lymphom|hodgkin|waldenstr|macroglobulin|mycosis fung|s[eé]zary|dlbcl|lymphoproliferat",
    "Blood: myeloma": r"myelom(?!ono)|plasma cell|plasmacytom",
    "Brain and nerve": r"gliom|glioblastom|brain|astrocytom|medulloblastom|neuroblastom|meningiom|ependymom|central nervous system|\bcns\b|leptomening",
    "Head, neck and thyroid": r"head (?:and|&|/) ?neck|head-neck|\bs?cchn\b|\bhnscc\b|oral (?:cavity|cancer|squam)|oropharyn|laryn|pharyn|nasophar|thyroid|salivary|tongue",
    "Skin": r"melanom|skin (?:cancer|neoplasm|carcin)|basal cell|merkel|cutaneous squamous|actinic kerat",
    "Sarcoma": r"(?<!glio)(?<!carcino)sarcom|\bgist\b|gastrointestinal stromal|desmoid|ewing",
}
_RULES = {k: re.compile(v) for k, v in GROUPS.items()}
_SOLID = re.compile(r"solid (?:tumou?r|neoplas|malignan|cancer)")
_NOT_CANCER = re.compile(r"polycystic ovar\w*|uter\w+ (?:fibroid|leiomyoma|myoma)\w*")
_SPREAD = re.compile(r"(?:brain|liver|hepatic|lung|pulmonary) metasta\w*|"
                     r"metasta\w* (?:to|in) (?:the )?(?:brain|liver|lung)")
MULTIPLE = "More than one organ type"
MULTIPLE_BLOOD = "Blood: more than one type"
SOLID = "Solid tumours, type not given"
OTHER = "Other, unclear or not cancer"


def cancer_type(title, conditions):
    # Conditions decide; the title is used only when they match nothing.
    for text in (conditions, title):
        # Where a cancer has spread to is not the type of cancer.
        text = _SPREAD.sub(" ", _NOT_CANCER.sub(" ", (text or "").lower()))
        hits = [k for k, rx in _RULES.items() if rx.search(text)]
        if len(hits) == 1:
            return hits[0]
        if hits:
            blood = all(h.startswith("Blood") for h in hits)
            return MULTIPLE_BLOOD if blood else MULTIPLE
    text = f"{conditions or ''} {title or ''}".lower()
    return SOLID if _SOLID.search(text) else OTHER
