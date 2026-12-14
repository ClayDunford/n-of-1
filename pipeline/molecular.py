from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

Result = Literal["detected", "not detected", "indeterminate"]

class MolecularFinding(BaseModel):
    model_config = ConfigDict(extra="forbid")

    gene: str = Field(description="Gene as written in the report.")
    alteration: str = Field(description="Exact alteration or 'not stated'.")
    result: Result
    vaf: str = Field(description="Explicit variant allele fraction or 'not stated'.")
    evidence_quote: str = Field(description="Verbatim passage supporting this result.")


class MolecularAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    findings: list[MolecularFinding] = Field(
        description="One entry per reported gene result. Use [] if none qualify."
    )



MOLECULAR_INSTRUCTIONS = (
    'Extract explicit gene-specific test results for this specimen, including '
    'negatives. Exclude historical and matched-normal findings, protein stains, panel '
    'menus and pending tests. Require gene. For fusions copy the full pair as '
    'alteration and the named target as gene, using the second partner as an indexing '
    'convention if only a pair is given. Copy specific alterations including '
    'rearrangement. Use not stated for generic mutation or variant alone. Copy only '
    'explicit allele fractions as vaf. result must be detected, not detected, '
    'indeterminate. Return only JSON {"findings":[...]} in source order, one object per '
    'finding with string fields gene, alteration, result, vaf, evidence_quote. Copy '
    "text exactly except categorical result or status. Use 'not stated' for missing "
    'details. Quote complete supporting sentences verbatim for each finding. If none '
    'qualify return {"findings":[]}.'
)