"""Versioned results shared by the ANPR backend and inspection UI."""

from __future__ import annotations

from enum import Enum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


Confidence = Annotated[float, Field(strict=True, ge=0.0, le=1.0)]
PixelCoordinate = Annotated[float, Field(strict=True, ge=0.0)]
Identifier = Annotated[str, Field(min_length=1, max_length=64, pattern=r"\S")]


class FormatStatus(str, Enum):
    MATCHED = "MATCHED"
    NO_MATCH = "NO_MATCH"
    EMPTY = "EMPTY"


class ReadStatus(str, Enum):
    READ = "READ"
    NEEDS_REVIEW = "NEEDS_REVIEW"
    UNREADABLE = "UNREADABLE"


class ResultStatus(str, Enum):
    COMPLETE = "COMPLETE"
    NEEDS_REVIEW = "NEEDS_REVIEW"
    NO_PLATE = "NO_PLATE"
    UNAVAILABLE = "UNAVAILABLE"


class ReasonCode(str, Enum):
    NO_TEXT = "NO_TEXT"
    OCR_CONFIDENCE_MISSING = "OCR_CONFIDENCE_MISSING"
    LOW_OCR_CONFIDENCE = "LOW_OCR_CONFIDENCE"
    FORMAT_NOT_SUPPORTED = "FORMAT_NOT_SUPPORTED"
    OCR_REVIEW_ONLY = "OCR_REVIEW_ONLY"
    TEXT_CLEANED = "TEXT_CLEANED"
    UNKNOWN_STATE_CODE = "UNKNOWN_STATE_CODE"


class TextCleanup(str, Enum):
    """Explicit, recorded edits that derive ``candidate_text`` from ``normalized_text``."""

    PUNCTUATION_REMOVED = "PUNCTUATION_REMOVED"
    LEADING_EMBLEM_REMOVED = "LEADING_EMBLEM_REMOVED"
    EMBEDDED_EMBLEM_REMOVED = "EMBEDDED_EMBLEM_REMOVED"


class AnprContract(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class PlateBox(AnprContract):
    """Half-open x/y pixel bounds in the EXIF-normalized source image."""

    x1: PixelCoordinate
    y1: PixelCoordinate
    x2: PixelCoordinate
    y2: PixelCoordinate

    @model_validator(mode="after")
    def require_positive_area(self) -> "PlateBox":
        if self.x2 <= self.x1 or self.y2 <= self.y1:
            raise ValueError("Plate box must have positive width and height.")
        return self


class QualityFlag(str, Enum):
    SMALL_CROP = "SMALL_CROP"
    LOW_SHARPNESS = "LOW_SHARPNESS"
    DARK_CROP = "DARK_CROP"
    CLIPPED_HIGHLIGHTS = "CLIPPED_HIGHLIGHTS"
    TILT_OBSERVED = "TILT_OBSERVED"


class PlateImageQuality(AnprContract):
    method: Literal["opencv_review_v1"] = "opencv_review_v1"
    crop_width: int = Field(strict=True, gt=0)
    crop_height: int = Field(strict=True, gt=0)
    sharpness_score: float = Field(ge=0)
    mean_brightness: float = Field(ge=0, le=255)
    clipped_highlight_fraction: float = Field(ge=0, le=1)
    observed_line_tilt_degrees: float | None = Field(default=None, ge=-35, le=35)
    warnings: list[QualityFlag] = Field(default_factory=list)


class RegistrationOrigin(AnprContract):
    """Where a state-series code was issued, from a pinned public RTO directory.

    Describes the issuing office of the code only; it is not a vehicle or owner record.
    ``rto_in_table`` is false when the code is absent from the directory (never guessed).
    """

    state_code: str = Field(min_length=2, max_length=2)
    state_name: str | None = Field(default=None, max_length=120)
    rto_code: str = Field(min_length=4, max_length=5)
    rto_in_table: bool
    rto_office: str | None = Field(default=None, max_length=240)
    rto_jurisdiction: str | None = Field(default=None, max_length=240)
    rto_notes: str | None = Field(default=None, max_length=240)
    source_revision: int = Field(strict=True, gt=0)


class PlateFormatAssessment(AnprContract):
    """Advisory IN_PLATE_V2 check of the review text; never registry verification.

    ``lookalike_suggestions`` are alternative readings formed by swapping look-alike
    characters (for example O/0) so the text fits a supported pattern. They are hints
    for the reviewer and are never applied to any text field.
    """

    profile: Literal["IN_PLATE_V2"] = "IN_PLATE_V2"
    assessed_text_source: Literal["normalized", "candidate"]
    pattern: Literal["STATE_SERIES", "BH_SERIES"] | None
    state_code: str | None = Field(default=None, min_length=2, max_length=2)
    state_code_known: bool | None = None
    lookalike_suggestions: list[str] = Field(default_factory=list, max_length=5)
    registration_origin: RegistrationOrigin | None = None

    @model_validator(mode="after")
    def require_consistent_pattern(self) -> "PlateFormatAssessment":
        if self.registration_origin is not None and (
            self.pattern != "STATE_SERIES" or self.registration_origin.state_code != self.state_code
        ):
            raise ValueError("A registration origin requires a STATE_SERIES with the same state code.")
        if self.pattern == "STATE_SERIES":
            if self.state_code is None or self.state_code_known is None:
                raise ValueError("STATE_SERIES requires a state code and its known flag.")
        elif self.state_code is not None or self.state_code_known is not None:
            raise ValueError("Only STATE_SERIES carries a state code.")
        return self


class OcrAssessment(AnprContract):
    """An OCR candidate and its review decision, never registry verification.

    ``raw_text``, ``normalized_text`` and ``format_status`` (which always describes
    ``normalized_text``) keep their meaning. ``candidate_text`` is present only when an
    explicit removal step (listed in ``text_cleanup``) dropped non-registration marks;
    ``candidate_format_status`` describes it. A cleaned read always carries
    ``TEXT_CLEANED`` and is therefore never automatically accepted.
    """

    raw_text: str = Field(max_length=256)
    normalized_text: str = Field(max_length=256)
    candidate_text: str | None = Field(default=None, min_length=1, max_length=256)
    candidate_format_status: FormatStatus | None = None
    text_cleanup: list[TextCleanup] = Field(default_factory=list)
    plate_format: PlateFormatAssessment | None = None
    ocr_confidence: Confidence | None
    format_profile: Literal["IN_COMMON_V1"] = "IN_COMMON_V1"
    format_status: FormatStatus
    recognition_status: ReadStatus
    reason_codes: list[ReasonCode] = Field(default_factory=list)

    @model_validator(mode="after")
    def require_consistent_read_state(self) -> "OcrAssessment":
        if self.format_status == FormatStatus.EMPTY and self.normalized_text:
            raise ValueError("EMPTY format requires empty normalized text.")
        if self.format_status != FormatStatus.EMPTY and not self.normalized_text:
            raise ValueError("Nonempty format requires normalized text.")
        if self.recognition_status == ReadStatus.READ:
            if (
                self.format_status != FormatStatus.MATCHED
                or self.ocr_confidence is None
                or self.reason_codes
            ):
                raise ValueError("READ requires a format match, confidence and no review reasons.")
        elif not self.reason_codes:
            raise ValueError("A non-READ result requires a review reason.")
        if self.recognition_status == ReadStatus.UNREADABLE and self.normalized_text:
            raise ValueError("UNREADABLE requires empty normalized text.")
        if not (bool(self.text_cleanup) == (self.candidate_text is not None)
                == (self.candidate_format_status is not None)):
            raise ValueError("candidate_text, candidate_format_status and text_cleanup must be present together.")
        if self.candidate_format_status == FormatStatus.EMPTY:
            raise ValueError("A cleaned candidate cannot be empty.")
        if self.text_cleanup:
            if self.candidate_text == self.normalized_text:
                raise ValueError("A cleaned candidate must differ from the normalized text.")
            if ReasonCode.TEXT_CLEANED not in self.reason_codes:
                raise ValueError("A cleaned candidate requires the TEXT_CLEANED review reason.")
        elif ReasonCode.TEXT_CLEANED in self.reason_codes:
            raise ValueError("TEXT_CLEANED requires a cleaned candidate.")
        unknown_state = (self.plate_format is not None and self.plate_format.pattern == "STATE_SERIES"
                         and self.plate_format.state_code_known is False)
        if unknown_state != (ReasonCode.UNKNOWN_STATE_CODE in self.reason_codes):
            raise ValueError("UNKNOWN_STATE_CODE must accompany exactly an unknown STATE_SERIES code.")
        return self


class PlateResult(OcrAssessment):
    plate_id: Identifier
    bbox: PlateBox
    detection_confidence: Confidence
    image_quality: PlateImageQuality | None = None


class AnprImageResult(AnprContract):
    schema_version: Literal["1.0", "1.1", "1.2", "1.3"] = "1.3"
    request_id: Identifier
    status: ResultStatus
    image_width: int = Field(strict=True, gt=0)
    image_height: int = Field(strict=True, gt=0)
    plates: list[PlateResult] = Field(default_factory=list)
    processing_ms: float = Field(strict=True, ge=0.0)
    warnings: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def require_consistent_image_result(self) -> "AnprImageResult":
        if self.status in {ResultStatus.NO_PLATE, ResultStatus.UNAVAILABLE}:
            if self.plates:
                raise ValueError("NO_PLATE and UNAVAILABLE cannot contain plate results.")
        else:
            if not self.plates:
                raise ValueError("COMPLETE and NEEDS_REVIEW require plate results.")
            all_read = all(p.recognition_status == ReadStatus.READ for p in self.plates)
            if (self.status == ResultStatus.COMPLETE) != all_read:
                raise ValueError("COMPLETE requires every plate to be READ; otherwise use NEEDS_REVIEW.")

        plate_ids = [plate.plate_id for plate in self.plates]
        if len(plate_ids) != len(set(plate_ids)):
            raise ValueError("Plate identifiers must be unique within an image.")
        for plate in self.plates:
            if plate.bbox.x2 > self.image_width or plate.bbox.y2 > self.image_height:
                raise ValueError("Plate bounds must remain inside the source image.")
        return self
