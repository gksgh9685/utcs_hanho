"""Message and channel for the synthetic DDS smoke test."""

from dataclasses import dataclass

from cyclonedds.idl import IdlStruct

DDS_DOMAIN = 71
DDS_TOPIC = "UtcsDdsSmoke"
SMOKE_TEXT = "hello-dds"


@dataclass
class SmokeMessage(IdlStruct):
    text: str
