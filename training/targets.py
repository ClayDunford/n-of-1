"""Shared between the CPU walkthrough and the GPU trainer."""
import json


def answer_text(row):
    return json.dumps(row["answer"], ensure_ascii=False, separators=(",", ":"))


def supervised_pair(context, answer):
    """Answer includes the end-of-message token. Only its segment contributes loss."""
    return context + answer, [-100] * len(context) + answer
