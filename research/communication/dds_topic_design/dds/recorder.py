"""Append internal simulator samples to a local JSON Lines file."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
from time import sleep, time_ns

from cyclonedds.domain import DomainParticipant
from cyclonedds.sub import DataReader
from cyclonedds.topic import Topic

from dds.domains import Domains
from dds.messages.route import ROUTE_ASSIGNMENT_TOPIC, RouteAssignmentV1
from dds.messages.status import (
    VEHICLE_ACTIVITY_TOPIC, VEHICLE_STATE_TOPIC, VehicleActivityV1, VehicleStateV1,
)
from dds.route_topics import ROUTE_QOS
from dds.vehicle_topics import VEHICLE_TOPIC_QOS
from dds.video_status import VIDEO_TOPIC, FrameStatusV1


def record(stream, name, sample, vehicle_id):
    owner = sample.target_vehicle_id if isinstance(sample, RouteAssignmentV1) else sample.vehicle_id
    if owner == vehicle_id:
        row = {"received_ns": time_ns(), "topic": name, "data": asdict(sample)}
        stream.write(json.dumps(row, ensure_ascii=False) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vehicle-id", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.suffix != ".jsonl":
        parser.error("Specify a .jsonl file")
    participant = DomainParticipant(Domains.for_process().internal)
    readers = []
    for name, schema, qos in (
        (VEHICLE_STATE_TOPIC, VehicleStateV1, VEHICLE_TOPIC_QOS),
        (VEHICLE_ACTIVITY_TOPIC, VehicleActivityV1, VEHICLE_TOPIC_QOS),
        (ROUTE_ASSIGNMENT_TOPIC, RouteAssignmentV1, ROUTE_QOS),
        (VIDEO_TOPIC, FrameStatusV1, VEHICLE_TOPIC_QOS),
    ):
        readers.append((name, schema, DataReader(participant, Topic(participant, name, schema), qos=qos)))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("a", encoding="utf-8", buffering=1) as stream:
        try:
            while True:
                for name, schema, reader in readers:
                    for sample in reader.take(64):
                        if isinstance(sample, schema):
                            record(stream, name, sample, args.vehicle_id)
                sleep(0.01)
        except KeyboardInterrupt:
            return


if __name__ == "__main__":
    main()
