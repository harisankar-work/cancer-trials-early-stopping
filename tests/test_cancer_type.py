import pytest

from src.cancer_type import MULTIPLE, MULTIPLE_BLOOD, OTHER, SOLID, cancer_type


@pytest.mark.parametrize("conditions, expected", [
    ("Non-Small Cell Lung Cancer", "Lung"),
    ("Leukemia, Myelomonocytic, Acute", "Blood: leukaemia and related"),
    ("Gliosarcoma|Glioblastoma", "Brain and nerve"),
    ("Breast Cancer|Brain Metastases", "Breast"),
    ("Adrenal Gland Tumors", OTHER),
    ("Polycystic Ovary Syndrome", OTHER),
    ("Uterine Fibroids", OTHER),
    ("Leukemia|Lymphoma", MULTIPLE_BLOOD),
    ("Breast Cancer|Lung Cancer", MULTIPLE),
    ("Advanced Solid Tumors", SOLID),
])
def test_grouping(conditions, expected):
    assert cancer_type("A study", conditions) == expected


def test_title_used_only_when_conditions_say_nothing():
    assert cancer_type("Drug X in breast cancer", "Pain") == "Breast"
    assert cancer_type("Drug X in breast cancer", "Lung Cancer") == "Lung"
