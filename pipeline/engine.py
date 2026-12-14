from typing import Literal, get_args, get_origin
from pydantic import BaseModel,ValidationError
import subprocess
import re
import json
import time
import tempfile
from pathlib import Path
from pipeline.schema_for import schema_for
def parse(out, model_cls):
    try:
        return model_cls.model_validate_json(out)
    except ValidationError:
        pass
    m = re.search(r"\{.*\}", out, re.S)
    if m:
        try:
            return model_cls.model_validate_json(m.group(0))
        except ValidationError:
            pass
    return None

def call_fm(prompt, instructions, schema_file=None, model = "system", greedy=True):
    cmd = ["fm", "respond", "--no-stream", "--model", model, "-i", instructions]
    if greedy:
        cmd.append("-g")
    if schema_file:
        cmd += ["--schema", str(schema_file)]

    result = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=300)
    refused = "refused" in result.stderr.lower()

    if result.returncode != 0:
        return "", refused, result.stderr.strip() or (
            f"fm exited with code {result.returncode}"
        )

    return result.stdout, False, result.stderr.strip()

def describe(annotation):
    origin = get_origin(annotation)
    if origin is Literal:
        return "one of " + ", ".join(
            json.dumps(v) for v in get_args(annotation)
        )
    if annotation is str:
        return "text"
    if origin is list:
        (item_type,) = get_args(annotation)
        return "an array. Each item is " + describe(item_type)
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        return "an object with fields (" + describe_fields(annotation) + ")"
    raise TypeError(f"Unsupported fallback type: {annotation!r}")

def describe_fields(model_cls):
    fields = []
    for name, field in model_cls.model_fields.items():
        detail = describe(field.annotation)
        if field.description:
            detail += f" ({field.description})"
        fields.append(f'"{name}" = {detail}')
    return "; ".join(fields)

def template(model_cls):
    return (
            "Extract from the report above. Return ONE JSON object. "
            "No markdown, schema or commentary. Include these keys:\n"
            + describe_fields(model_cls)
    )

def ask(text, model_cls, instructions, document_type, model = "system", modes = ("schema", "fallback")):
    if not modes or any(
            mode not in ("schema", "fallback")
            for mode in modes
    ):
        raise ValueError("Invalid extraction modes")

    prompt = f"{document_type}:\n{text}"
    with tempfile.TemporaryDirectory() as tmpdir:
        schema_path = Path(tmpdir) / "schema.json"

        schema_path.write_text(
            json.dumps(schema_for(model_cls), indent=2),
            encoding="utf-8"
        )
        first_problem = None
        for mode in modes:
            if mode == "schema":
                p, schema = prompt, schema_path
            else:
                p, schema = prompt + "\n\n" + template(model_cls), None
            t = time.time()
            try:
                out, refused, err = call_fm(p, instructions, schema, model)
            except subprocess.TimeoutExpired:
                out, refused, err = "", False, "timeout"
            seconds = round(time.time() - t, 1)
            answer = parse(out, model_cls)
            record = {"answer": answer.model_dump() if answer else None,
                      "mode": mode, "first_problem": first_problem,
                      "raw": out, "error": err, "seconds": seconds,
                      "model": model, "schema_name": model_cls.__name__,
                      "document_type": document_type}
            if answer:
                return record
            if first_problem is None:
                if refused:
                    first_problem = "refused"
                elif err == "timeout":
                    first_problem = "timeout"
                elif err:
                    first_problem = "error"
                else:
                    first_problem = "invalid"
                record["first_problem"] = first_problem

        return record
