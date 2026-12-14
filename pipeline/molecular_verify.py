import re

def quote_span(text, quote):
    if quote.strip().casefold() in ("", "not stated"):
        return "missing_quote", None
    start = text.find(quote)
    if start == -1:
        return "quote_not_found", None
    if text.find(quote, start + 1) != -1:
        return "ambiguous_quote", None
    return "unique", (start, start + len(quote))

def in_quote(text, span, key, value):
    start,end = span
    left = r"(?<!\w)" if value[0].isalnum() else ""
    right = r"(?!\w)" if value[-1].isalnum() else ""

    if key == "vaf":
        left = r"(?<![\w.])"
        right = r"(?!\w|\.\d|%)"

    pattern = left + re.escape(value) + right

    return any(
        start <= match.start() and match.end() <= end
        for match in re.finditer(pattern, text)
    )

def result_from_quote(finding, quote):
    gene = finding["gene"]
    alteration = finding["alteration"]

    if not re.fullmatch(r"[\w.-]+", gene):
        return None
    if alteration == "not stated":
        subject = re.escape(gene) + r"(?: mutation| variant)?"
    elif re.fullmatch(r"[\w.>+*-]*\d[\w.>+*-]*|amplification", alteration, re.I):
        subject = re.escape(gene) + " " + re.escape(alteration)
    else:
        return None
    q = " ".join(quote.split())
    verb = r"(?:detected|identified|found)"
    if re.fullmatch(rf"No {subject} (?:was )?{verb}\.?", q, re.I):
        return "not detected"

    cue = rf"not {verb}|negative|indeterminate|{verb}|positive|present"
    percent = r"(?: \d+(?:\.\d+)?%)?"
    match = re.fullmatch(
        rf"{subject}:? (?:(?:is|was) )?(?P<cue>{cue}){percent}\.?", q, re.I)
    if match is None:
        return None

    word = match["cue"].lower()
    if word.startswith("not ") or word == "negative":
        return "not detected"
    if word == "indeterminate":
        return "indeterminate"
    return "detected"
SCOPE = re.compile(
    r"\b(?:prior|previous(?:ly)?|historical|history|matched[- ]normal|"
    r"germline|pending|panel menu|immunohistochemistry|IHC)\b", re.I)

def semantic_checks(finding, text, span):
    if span is None:
        return {"result_check": "skipped", "semantic_flags": []}

    start, end = span
    quote = text[start:end]
    line_start = text.rfind("\n", 0, start) + 1
    line_end = text.find("\n", end)
    if line_end == -1:
        line_end = len(text)
    before = text[line_start:start].strip()
    after = text[end:line_end].strip()
    previous = text[:line_start].rstrip().split("\n")[-1]

    starts_clean = before in ("", "*", "•") or before.endswith((".", "!", "?"))
    ends_clean = after == "" or quote.rstrip().endswith((".", "!", "?"))
    cropped = not (starts_clean and ends_clean)
    if before == "" and re.search(r"\b(?:no|not|without)$", previous.rstrip(), re.I):
        cropped = True

    flags = []
    if cropped:
        flags.append("review_quote_context")
    if SCOPE.search(previous + "\n" + text[line_start:line_end]):
        flags.append("review_scope")
    if "::" in finding["alteration"]:
        flags.append("review_fusion_target")
    if finding["vaf"] != "not stated":
        flags.append("review_vaf_link")
    observed = result_from_quote(finding, quote)
    if cropped or observed is None:
        result_check = "unresolved"
    elif observed == finding["result"]:
        result_check = "agrees"
    else:
        result_check = "conflicts"
    return {"result_check": result_check, "semantic_flags": flags}



def verify_finding(finding, text):
    status, span = quote_span(text, finding["evidence_quote"])

    flags = []
    if span is None:
        flags.append(status)
    else:
        for key in ("gene", "alteration", "vaf"):
            value = finding[key]
            if value == "not stated" and key != "gene":
                continue
            if value.strip().casefold() in ("", "not stated"):
                flags.append(f"missing_{key}")
            elif not in_quote(text, span, key, value):
                flags.append(f"unsupported_{key}")
    checks = {"source_span": span, "flags": flags, "literal_fields_supported": not flags,
              "interpretation": "needs_review", }
    checks.update(semantic_checks(finding, text, span))
    return checks