from typing import Literal
from pydantic import BaseModel, Field

CHANGE = Literal[
    "new",
    "increased",
    "decreased",
    "stable",
    "resolved",
    "not stated"
]
IMAGING_INSTRUCTIONS = (
    "You extract tumor findings from radiology reports. "
    "Use only information explicitly stated in the report. "
    "Extract each individually described tumor lesion separately. "
    "Include lesions even when they have no measurement. "
    "Do not invent individual lesions from collective descriptions. "
    "Distinguish current measurements from previous measurements. "
    "Preserve all dimensions and units exactly as written. "
    "Do not calculate measurements or infer change. "
    "Do not assign an overall assessment to individual lesions. "
    "Copy supporting evidence exactly. "
    "Use 'not stated' when information is unavailable. "
    "Do not guess."
)

class LesionMention(BaseModel):
    label_as_written: str = Field(
        description=(
            "Explicit lesion identifier such as 'lesion A' "
            "or 'nodule 2'. Use 'not stated' if absent."
        )
    )

    location_as_written: str = Field(
        description=(
            "Copy the anatomical location exactly as written, "
            "including vertebral levels, anatomical landmarks, "
            "compartment and side when available. "
            "Use 'not stated' if absent."
        )
    )

    current_size: str = Field(
        description=(
            "Copy the current lesion dimensions exactly as written, "
            "including all dimensions, units and axis labels. "
            "Use 'not stated' if no current measurement is given."
        )
    )

    previous_size: str = Field(
        description=(
            "Copy the explicitly reported previous measurement "
            "for this lesion, including dimensions and units. "
            "Use 'not stated' if absent."
        )
    )
    measurement_plane: str = Field(
        description=(
            "Copy the imaging plane associated with the current "
            "measurement, such as axial, sagittal or coronal. "
            "Use 'not stated' if absent."
        )
    )

    comparison_date: str = Field(
        description=(
            "Copy the date explicitly associated with the prior "
            "measurement of this lesion. "
            "Use 'not stated' if absent or ambiguous."
        )
    )

    change: CHANGE = Field(
        description=(
            "The radiologist's explicitly stated assessment of "
            "change for this individual lesion. "
            "Do not infer change from measurements alone. "
            "Use 'not stated' if absent or uncertain."
        )
    )

    change_as_written: str = Field(
        description=(
            "Copy the exact wording describing change, "
            "such as 'slightly increased in size'. "
            "Use 'not stated' if absent."
        )
    )

    evidence_quote: str = Field(
        description=(
            "Copy the complete sentence or consecutive sentences "
            "that support this lesion's location and measurements "
            "exactly as written in the report."
        )
    )

class ImagingAnswer(BaseModel):
    lesions: list[LesionMention] = Field(
        description=(
            "Individual tumor lesion mentions described in the report. "
            "Include measurable and unmeasured lesions. "
            "Return an empty list if no individual tumor lesions "
            "are described."
        )
    )
    overall_assessment: str = Field(
        description=(
            "Copy the radiologist's overall assessment of tumor "
            "burden or disease change from the impression. "
            "Use 'not stated' if absent."
        )
    )
