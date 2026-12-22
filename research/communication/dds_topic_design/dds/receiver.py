"""Receive and display synthetic DDS messages."""

from time import sleep

from cyclonedds.domain import DomainParticipant
from cyclonedds.sub import DataReader
from cyclonedds.topic import Topic

from dds.messages.smoke import DDS_DOMAIN, DDS_TOPIC, SmokeMessage


def main() -> None:
    participant = DomainParticipant(DDS_DOMAIN)
    topic = Topic(participant, DDS_TOPIC, SmokeMessage)
    reader = DataReader(participant, topic)

    print("Waiting for DDS messages...", flush=True)
    try:
        while True:
            for sample in reader.take():
                if isinstance(sample, SmokeMessage):
                    print(f"Received: {sample.text}", flush=True)
            sleep(0.2)
    except KeyboardInterrupt:
        return


if __name__ == "__main__":
    main()
