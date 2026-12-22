"""Internal vehicle state and activity scheduling."""
from time import monotonic, perf_counter

from dds.vehicle_topics import create_vehicle_publisher


class StatePublisher:
    def __init__(self, participant, vehicle, *, clock=perf_counter, factory=create_vehicle_publisher):
        self.participant = participant
        self.vehicle = vehicle
        self.clock = clock
        self.factory = factory
        self.publisher = None

    def publish(self, position, telemetry, turret=None):
        if self.publisher is None or self.session != self.vehicle.session_id:
            self.publisher = self.factory(self.participant, self.vehicle)
            self.session = self.vehicle.session_id
            self.next_state = self.next_activity = 0
            self.last_position = -1
        now = self.clock()
        sent = []
        if now >= self.next_state and position.received_at > self.last_position:
            sent.append(self.publisher.publish_state(position, telemetry, turret))
            self.last_position = position.received_at
            self.next_state = now + 0.1
        if now >= self.next_activity:
            sent.append(self.publisher.publish_activity())
            self.next_activity = now + 1
        return sent


class InternalStates:
    """Latest local arrival per remote vehicle, without forwarding."""
    def __init__(self, own_id, *, clock=monotonic, timeout=3):
        self.own_id = own_id
        self.clock = clock
        self.timeout = timeout
        self.latest = {}

    def accept(self, sample):
        if sample.vehicle_id == self.own_id:
            return False
        self.latest[sample.vehicle_id] = (sample, self.clock())
        return True

    def stale(self):
        now = self.clock()
        return {key for key, (_, at) in self.latest.items() if now - at >= self.timeout}
