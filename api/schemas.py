from typing import Literal

from pydantic import BaseModel, Field

SAMPLE_MESSAGE = (
    "MSH|^~\\&|EPIC|CITYCLINIC|PIPELINE|HUB|20260405103000+0600||SIU^S12^SIU_S12|MSG00101|P|2.5.1\r"
    "SCH|APT3001^EPIC|APT3001^EPIC|||||SKIN^Skin consultation|NEW|30|MIN|"
    "^^30^20260415110000+0600^20260415113000+0600||||||||||||||Booked\r"
    "PID|1||P30011^^^CITYCLINIC^MR||Islam^Rafiq||19920705|M\r"
    "AIL|1||DERM^112^^CITYCLINIC\r"
    "AIP|1||DR031^Ahmed^Sabina|ATTENDING"
)

Status = Literal["SCHEDULED", "CANCELLED", "NO_SHOW", "DELETED"]


class HL7Payload(BaseModel):
    message: str = Field(..., min_length=1, examples=[SAMPLE_MESSAGE])


class LoadResponse(BaseModel):
    status: Literal["loaded", "duplicate"]
    message_id: str
    appointment_id: str
    event_type: str
    appointment_status: str
