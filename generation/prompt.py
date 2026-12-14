"""Print one generation request locally without contacting Claude."""
import argparse
from pathlib import Path

TASKS = ("molecular", "pathology", "therapy", "imaging")
SYSTEM = ("Generate only fictional structured oncology examples. Never use files, project "
          "context, prior sessions, actual people or services. Return only requested JSONL.")
# Rotate style to discourage templates despite intentionally stateless calls.
STYLES = ("terse clinical notes and dictated prose","multispecimen and narrative summaries",
          "chronological addenda and corrections","tables and abbreviated consults",
          "community and referral reports","handovers with competing dates",
          "numbered sections and terse bullet lists","technical descriptions and letters")


def request(folder, task, n, attempt=0):
    if task not in TASKS or folder not in ("training", "evaluation"):
        raise ValueError("Unknown assignment")
    if n not in (range(9,52) if folder == "training" else range(1,6)):
        raise ValueError("Outside continuation or evaluation batch range")
    name = "continuation.md" if folder == "training" else "evaluation.md"
    prompt = Path(__file__).with_name(name).read_text()
    stem=f"{task}_{n:03}"
    prefix="eval" if folder=="evaluation" else "train"
    focus=STYLES[(n+attempt+TASKS.index(task)+(3 if prefix=="eval" else 0))%len(STYLES)]
    prompt+=f"""
For this invocation perform ONLY {stem}.jsonl. Use IDs {prefix}_{stem}_01 through {prefix}_{stem}_10.
Return exactly ten raw JSONL lines to stdout, no file writes, Markdown, or status messages.
The local program handles all validation and saving. Mix styles including {focus}.
Use at least 55 and at most 135 words per report for a margin of safety.
Include three empty cases, four with one finding, and three with two or three findings, in irregular order.
Hard cap of THREE eligible findings in each report. For therapy count each distinct date and status
as a separate event, including history. If the report would need four or more, simplify the fictional
history before writing it. Never omit a qualifying finding to satisfy the cap.
For therapy use indirect language in at least six positive reports. For pathology vary headings.
Check that every copied field, including case and punctuation, is inside its exact evidence passage.
Do not emit any examples from another batch. Write all ten now.
"""
    return prompt


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", choices=("training", "evaluation"))
    parser.add_argument("task", choices=TASKS)
    parser.add_argument("batch", type=int)
    args = parser.parse_args()
    print("SYSTEM", SYSTEM, "USER", request(args.folder, args.task, args.batch), sep="\n")
