"""Publish a synthetic DDS message every second."""

from time import sleep

from cyclonedds.domain import DomainParticipant
from cyclonedds.pub import DataWriter
from cyclonedds.topic import Topic

from dds.messages.smoke import DDS_DOMAIN, DDS_TOPIC, SMOKE_TEXT, SmokeMessage


def main() -> None:
    participant = DomainParticipant(DDS_DOMAIN)
    topic = Topic(participant, DDS_TOPIC, SmokeMessage)
    writer = DataWriter(participant, topic)
    message = SmokeMessage(SMOKE_TEXT)

    try:
        while True:
            writer.write(message)
            print(f"Sent: {message.text}", flush=True)
            sleep(1)
    except KeyboardInterrupt:
        return


if __name__ == "__main__":
    main()
