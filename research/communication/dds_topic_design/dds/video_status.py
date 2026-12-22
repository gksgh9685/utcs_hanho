"""Report the latest simulator PNG frame metadata on the internal domain."""
import argparse
from dataclasses import dataclass
from pathlib import Path
import struct
from time import sleep

from cyclonedds.domain import DomainParticipant
from cyclonedds.idl import IdlStruct
from cyclonedds.idl.annotations import key
from cyclonedds.pub import DataWriter
from cyclonedds.topic import Topic

from dds.domains import Domains
from dds.vehicle_topics import VEHICLE_TOPIC_QOS

VIDEO_TOPIC = "UtcsFrameStatusV1"


@dataclass
class FrameStatusV1(IdlStruct):
    vehicle_id: str
    key("vehicle_id")
    camera: str
    key("camera")
    filename: str
    modified_ns: int
    width: int
    height: int


def latest_frame(folder, vehicle_id, camera):
    candidates = []
    for path in folder.glob("*.png"):
        try:
            candidates.append((path.stat().st_mtime_ns, path))
        except FileNotFoundError:
            continue
    for stamp, path in sorted(candidates, reverse=True):
        try:
            with path.open("rb") as stream:
                header = stream.read(24)
                if not header.startswith(b"\x89PNG\r\n\x1a\n") or header[12:16] != b"IHDR":
                    continue
                stream.seek(-12, 2)
                if stream.read() != bytes.fromhex("0000000049454e44ae426082"):
                    continue
            width, height = struct.unpack(">II", header[16:24])
            return FrameStatusV1(vehicle_id, camera, path.name, stamp, width, height)
        except (OSError, struct.error):
            continue
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vehicle-id", required=True)
    parser.add_argument("--folder", type=Path, required=True)
    parser.add_argument("--camera", default="L")
    args = parser.parse_args()
    if not args.folder.is_dir():
        parser.error("Specify a simulator PNG folder")
    participant = DomainParticipant(Domains.for_process().internal)
    writer = DataWriter(participant, Topic(participant, VIDEO_TOPIC, FrameStatusV1),
                        qos=VEHICLE_TOPIC_QOS)
    try:
        while True:
            frame = latest_frame(args.folder, args.vehicle_id, args.camera)
            if frame is not None:
                writer.write(frame)
            sleep(1)
    except KeyboardInterrupt:
        return


if __name__ == "__main__":
    main()
