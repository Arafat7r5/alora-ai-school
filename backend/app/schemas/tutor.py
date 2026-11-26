from math import isfinite
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class ChartPoint(BaseModel):
    label: str = Field(description="Category or position label from the supplied data.")
    value: float = Field(description="Finite, non-negative numeric value from the supplied data.")

    model_config = ConfigDict(extra="forbid")

    @field_validator("label")
    @classmethod
    def validate_label(cls, value: str) -> str:
        value = value.strip()
        if not value or len(value) > 80:
            raise ValueError("Chart labels must contain 1 to 80 characters")
        return value

    @field_validator("value")
    @classmethod
    def validate_value(cls, value: float) -> float:
        if not isfinite(value) or value < 0:
            raise ValueError("Chart values must be finite and non-negative")
        return value


class BarChart(BaseModel):
    type: Literal["bar_chart"]
    title: str = Field(description="Short title describing the comparison.")
    unit: str = Field(description="Unit for every value, such as ms, %, or lines.")
    points: list[ChartPoint] = Field(description="Labeled values to compare.")

    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="after")
    def validate_chart(self):
        validate_chart_fields(self.title, self.unit, self.points)
        return self


class LineChart(BaseModel):
    type: Literal["line_chart"]
    title: str = Field(description="Short title describing the trend.")
    unit: str = Field(description="Unit for every value, such as ms or lines.")
    points: list[ChartPoint] = Field(description="Ordered observations along the horizontal axis.")

    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="after")
    def validate_chart(self):
        validate_chart_fields(self.title, self.unit, self.points)
        if len(self.points) < 2:
            raise ValueError("Line charts need at least two observations")
        return self


def validate_chart_fields(title: str, unit: str, points: list[ChartPoint]) -> None:
    if not title.strip() or len(title) > 120:
        raise ValueError("Chart titles must contain 1 to 120 characters")
    if len(unit) > 30:
        raise ValueError("Chart units must be at most 30 characters")
    if not 1 <= len(points) <= 12:
        raise ValueError("Charts need 1 to 12 points")


class TutorTable(BaseModel):
    type: Literal["table"]
    title: str = Field(description="Short title describing what the table compares.")
    columns: list[str] = Field(description="Column headings.")
    rows: list[list[str]] = Field(description="Rows with one cell per column.")

    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="after")
    def validate_table(self):
        if not self.title.strip() or len(self.title) > 120:
            raise ValueError("Table titles must contain 1 to 120 characters")
        if not 2 <= len(self.columns) <= 6 or not 1 <= len(self.rows) <= 12:
            raise ValueError("Tables need 2 to 6 columns and 1 to 12 rows")
        if any(not column.strip() or len(column) > 80 for column in self.columns):
            raise ValueError("Table headings must contain 1 to 80 characters")
        if any(len(row) != len(self.columns) for row in self.rows):
            raise ValueError("Every table row must match the column count")
        if any(len(cell) > 500 for row in self.rows for cell in row):
            raise ValueError("Table cells must be at most 500 characters")
        return self


Visualization = BarChart | LineChart | TutorTable


class TutorReply(BaseModel):
    """The required shape of a C tutor response from the AI model."""

    answer: str = Field(description="A concise explanation, with a fenced C example when useful.")
    follow_up_question: str = Field(description="One question that helps the student continue learning C.")
    visualizations: list[Visualization] = Field(
        description="Zero to three structured bar charts, line charts, or tables. Use an empty list when a visual would not clarify the answer."
    )

    model_config = ConfigDict(extra="forbid", revalidate_instances="always")

    @field_validator("answer", "follow_up_question")
    @classmethod
    def validate_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Tutor reply fields cannot be blank")
        return value

    @field_validator("answer")
    @classmethod
    def limit_answer(cls, value: str) -> str:
        if len(value) > 8000:
            raise ValueError("Tutor answer is too long")
        return value

    @field_validator("follow_up_question")
    @classmethod
    def validate_question(cls, value: str) -> str:
        if len(value) > 500 or not value.endswith("?"):
            raise ValueError("Tutor follow-up must be a short question")
        return value

    @field_validator("visualizations")
    @classmethod
    def limit_visualizations(cls, value: list[Visualization]) -> list[Visualization]:
        if len(value) > 3:
            raise ValueError("Tutor replies may contain at most three visualizations")
        return value
