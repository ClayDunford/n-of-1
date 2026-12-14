import re

NUMBER = r"(?:\d+(?:\.\d+)?|\.\d+)"
SIZE = re.compile(
    rf"(?<![\w.]){NUMBER}"
    rf"(?:\s*(?:mm|cm)?\s*[x×]\s*{NUMBER}){{0,2}}"
    r"\s*(?:mm|cm)\b",
    re.I,
)

def norm(text):
    return " ".join(text.casefold().split())

def verify_quote(quote, text):
    q = norm(quote)

    if q in ("", "not stated"):
        return "no_quote"

    source = norm(text)
    start = source.find(q)
    if start == -1:
        return "quote_not_found"

    # A quote may start inside "14 mm" or end halfway through "8 mm x 5 mm".
    # Locate measurements in the source before trusting the quote's boundaries.
    spans = [m.span() for m in SIZE.finditer(source)]
    while start != -1:
        end = start + len(q)
        if not any(a < start < b or a < end < b for a, b in spans):
            return "ok"
        start = source.find(q, start + 1)
    return "truncated_measurement"

def size_key(value):
    return re.sub(
        r"\s+",
        "",
        value.casefold().replace("×", "x")
    )

def verify_measurement(value, quote, quote_status):
    if norm(value) == "not stated":
        return "not_stated"

    if quote_status != "ok":
        return quote_status

    if not SIZE.fullmatch(value.strip()):
        return "review_format"

    for match in SIZE.finditer(quote):
        if size_key(match.group()) == size_key(value):
            return "text_match"

    return "value_not_in_quote"

def check_wording(value, text):
    phrase = norm(value)

    if phrase == "not stated":
        return "not_stated"

    pattern = (
        r"(?<!\w)"
        + re.escape(phrase)
        + r"(?!\w)"
    )

    if phrase and re.search(pattern, norm(text)):
        return "text_match"

    return "wording_not_found"

def verify_lesion(lesion, text):
    quote = lesion["evidence_quote"]
    status = verify_quote(quote, text)

    checks = {
        "evidence_quote": status
    }

    for field in ("current_size", "previous_size"):
        checks[field] = verify_measurement(
            lesion[field],
            quote,
            status
        )
    checks["change_as_written"] = check_wording(
        lesion["change_as_written"],
        text
    )

    return checks


def verify(answer, text):
    return {
        "lesions": [
            verify_lesion(lesion, text)
            for lesion in answer["lesions"]
        ]
    }
