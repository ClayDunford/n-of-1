import re

FIELDS = [("final_diagnosis", "diagnosis_quote"),
          ("grade_written", "grade_quote"),
          ("laterality", "laterality_quote")]
DIAG_WORDS = {
    "glioblastoma": [r"glioblastoma|\bgbm\b"],
    "astrocytoma": [r"\bastrocytoma"],
    "anaplastic astrocytoma": [r"anaplastic", r"\bastrocytoma"],
    "oligodendroglioma": [r"oligodendroglioma"],
    "anaplastic oligodendroglioma": [r"anaplastic", r"oligodendroglioma"],
    "oligoastrocytoma (mixed glioma)": [r"oligoastrocytoma|mixed glioma"],
    "anaplastic oligoastrocytoma": [r"anaplastic", r"oligoastrocytoma|mixed glioma"],
}
ROMAN_GRADES = {
    "I": 1,
    "II": 2,
    "III": 3,
    "IV": 4,
}

GRADE_PATTERN = re.compile(
    r"\bgrade\b[\s.:,-]+(IV|III|II|I|[1-4])\b",
    re.I
)
def norm(s):
    return " ".join(s.split()).lower().strip(" .,;:()")

def grades_in_text(text):
    matches = GRADE_PATTERN.findall(text)
    grades = set()
    for match in matches:
        if match.isdigit():
            grades.add(int(match))
        else:
            grades.add(ROMAN_GRADES[match.upper()])
    return grades

def value_in_quote(field, value, quote):
    if field == "final_diagnosis":
        if value not in DIAG_WORDS:
            return True
        return all(re.search(p, quote, re.I) for p in DIAG_WORDS[value])
    if field == "grade_written":
        return ROMAN_GRADES[value] in grades_in_text(quote)
    if field == "laterality":
        short = {"left": r"|\bL\b|\bLt\b", "right": r"|\bR\b|\bRt\b"}.get(value, "")
        return bool(re.search(rf"\b{value}\b{short}", quote, re.I))
    return False

def verify(answer, text):
    checks = {}
    source = norm(text)
    for field, quote_field in FIELDS:
        value, quote = answer[field], answer[quote_field]
        if value == "not stated":
            checks[field] = "not_stated"
        elif not quote.strip():
            checks[field] = "no_quote"
        elif norm(quote) not in source:
            checks[field] = "quote_not_found"
        elif field == "grade_written" and len(grades_in_text(quote)) > 1:
            checks[field] = "contradictory_evidence"
        elif not value_in_quote(field, value, quote):
            checks[field] = "value_not_in_quote"
        else:
            checks[field] = "ok"
    return checks