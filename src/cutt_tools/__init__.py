from __future__ import annotations

import json
from datetime import date, datetime, time, timedelta
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

import click
from icalendar import Calendar, Event
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator


class ClassMeeting(BaseModel):
    model_config = ConfigDict(extra="ignore")

    class_nbr: int = Field(alias="CLASS_NBR")
    class_mtg_nbr: int = Field(alias="CLASS_MTG_NBR")
    description: str = Field(alias="DESCR")
    subject: str = Field(alias="SUBJECT")
    catalog_nbr: str = Field(alias="CATALOG_NBR")
    component: str = Field(alias="SSR_COMPONENT", min_length=1, alias_priority=2)
    start_date: date = Field(alias="START_DT")
    end_date: date = Field(alias="END_DT")
    meeting_time_start: str = Field(alias="MEETING_TIME_START")
    meeting_time_end: str = Field(alias="MEETING_TIME_END")
    facility_id: str = Field(alias="FACILITY_ID")
    facility_description: str = Field(alias="FDESCR")
    instructors: str = Field(alias="INSTRUCTORS")
    monday: bool = Field(alias="MON")
    tuesday: bool = Field(alias="TUES")
    wednesday: bool = Field(alias="WED")
    thursday: bool = Field(alias="THURS")
    friday: bool = Field(alias="FRI")
    saturday: bool = Field(alias="SAT")
    sunday: bool = Field(alias="SUN")

    @field_validator("start_date", "end_date", mode="before")
    @classmethod
    def parse_date(cls, value: str) -> date:
        return datetime.strptime(value, "%Y%m%d").date()

    @field_validator(
        "monday",
        "tuesday",
        "wednesday",
        "thursday",
        "friday",
        "saturday",
        "sunday",
        mode="before",
    )
    @classmethod
    def parse_weekday(cls, value: str) -> bool:
        if value not in {"Y", "N"}:
            raise ValueError("weekday flags must be Y or N")
        return value == "Y"

    @property
    def weekdays(self) -> list[int]:
        return [
            weekday
            for weekday, enabled in enumerate(
                (
                    self.monday,
                    self.tuesday,
                    self.wednesday,
                    self.thursday,
                    self.friday,
                    self.saturday,
                    self.sunday,
                )
            )
            if enabled
        ]

    def parsed_time(self, value: str) -> time | None:
        if not value.strip():
            return None
        return datetime.strptime(value.strip(), "%H:%M").time()


class Timetable(BaseModel):
    model_config = ConfigDict(extra="ignore")

    uid: str = Field(alias="UID")
    classes: list[ClassMeeting] = Field(alias="CLASS", min_length=1)


def load_timetable(path: Path) -> Timetable:
    with path.open(encoding="utf-8") as source:
        payload = json.load(source)
    if not isinstance(payload, list) or len(payload) != 1:
        raise ValueError("the JSON root must contain exactly one timetable object")
    return Timetable.model_validate(payload[0])


def build_calendar(timetable: Timetable) -> Calendar:
    calendar = Calendar()
    calendar.add("prodid", "-//cutt-tools//Timetable//EN")
    calendar.add("version", "2.0")
    calendar.add("x-wr-calname", f"Timetable {timetable.uid}")

    for class_meeting in timetable.classes:
        event = Event()
        event.add(
            "uid",
            f"{uuid5(NAMESPACE_URL, f'{timetable.uid}-{class_meeting.class_nbr}-{class_meeting.class_mtg_nbr}')}@cutt-tools",
        )
        event.add("summary", f"{class_meeting.subject} {class_meeting.catalog_nbr}: {class_meeting.description}")
        event.add("location", class_meeting.facility_description)
        event.add("description", f"{class_meeting.component} - {class_meeting.instructors.strip()}")

        start_time = class_meeting.parsed_time(class_meeting.meeting_time_start)
        end_time = class_meeting.parsed_time(class_meeting.meeting_time_end)
        if start_time is None or end_time is None or not class_meeting.weekdays:
            event.add("dtstart", class_meeting.start_date)
            event.add("dtend", class_meeting.end_date + timedelta(days=1))
        else:
            first_date = next(
                class_meeting.start_date + timedelta(days=offset)
                for offset in range((class_meeting.end_date - class_meeting.start_date).days + 1)
                if (class_meeting.start_date + timedelta(days=offset)).weekday() in class_meeting.weekdays
            )
            event.add("dtstart", datetime.combine(first_date, start_time))
            event.add("dtend", datetime.combine(first_date, end_time))
            event.add("rrule", {"freq": "weekly", "until": class_meeting.end_date})

        calendar.add_component(event)

    return calendar


@click.group()
def main() -> None:
    """Convert CUHK timetable data to calendar files."""


@main.command()
@click.argument("input_file", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option(
    "--output",
    "output_file",
    "-o",
    type=click.Path(dir_okay=False, path_type=Path),
    help="Destination .ics file (defaults to INPUT_FILE with an .ics extension).",
)
def ics(input_file: Path, output_file: Path | None) -> None:
    """Convert INPUT_FILE timetable JSON to an iCalendar file."""
    if output_file is None:
        output_file = input_file.with_suffix(".ics")

    try:
        calendar = build_calendar(load_timetable(input_file))
    except (json.JSONDecodeError, OSError, ValueError, ValidationError) as error:
        raise click.ClickException(str(error)) from error

    try:
        output_file.write_bytes(calendar.to_ical())
    except OSError as error:
        raise click.ClickException(str(error)) from error

    click.echo(f"Wrote {len(calendar.subcomponents)} events to {output_file}")
