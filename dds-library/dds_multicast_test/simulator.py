"""읽기 전용 시뮬레이션 원격 측정 실험입니다. 이 디렉토리에서 직접 실행하세요."""

argparse 가져오기
로깅 가져오기
데이터클래스에서 데이터클래스 가져오기
IP 주소에서 IPv4 주소를 가져옵니다.
from math import isfinite
멀티프로세싱에서 프로세스 가져오기
pathlib에서 Path를 가져옵니다.
임시 파일에서 임시 디렉터리를 가져옵니다.
스레딩에서 가져오기 잠금, 스레드
시간에서 단조로운, 수면으로 가져오기
uuid에서 uuid4를 가져옵니다.

cyclonedds.domain에서 Domain, DomainParticipant를 가져옵니다.
cyclonedds.idl에서 IdlStruct를 가져옵니다.
cyclonedds.idl.annotations에서 key를 가져옵니다.
cyclonedds.pub에서 DataWriter를 가져옵니다.
cyclonedds.qos에서 Policy, Qos를 가져옵니다.
cyclonedds.sub에서 DataReader를 가져옵니다.
cyclonedds.topic에서 Topic을 가져옵니다.
Flask에서 Flask를 가져오고 요청을 보냅니다.
werkzeug.serving에서 make_server 가져오기

probe에서 Stats, configuration, inspect_capture, verdict를 가져옵니다.


@dataclass
클래스 MotionSample(IdlStruct):
    노드: str
    키("노드")
    세션: str
    시퀀스: 정수
    sim_time: float
    x: float
    y: float
    z: float
    속도: float


def motion(data):
    position = data["playerPos"]
    값 = (data["time"], position["x"], position["y"], position["z"], data["playerSpeed"])
    만약 어떤 타입(v)이 (int, float)이 아니거나 isfinite(v)가 아닌 경우 (v가 values에 있는 경우):
        ValueError를 발생시킵니다
    tuple(map(float, values))를 반환합니다


def format_sample(sample, received=None):
    label = f"[{sample.node} / {sample.session[:6]}] [송신 #{sample.sequence}]"
    data = (f"시뮬레이션 시간 {sample.sim_time}초 | "
            f"X={sample.x} Y={sample.y} Z={sample.z} | 속도={sample.speed}")
    수신된 값이 None인 경우:
        return f"----------\n{label} {data}\n----------"
    그렇지 않으면:
        return f"{label} [수신 #{received}]\n{data}"


def receive_samples(reader, node, peers, now, batch):
    reader.take(256)의 항목에 대해:
        아이템이 MotionSample 인스턴스가 아니거나 아이템의 노드가 노드가 아니면:
            계속
        소스 = (item.node, item.session)
        소스가 피어에 없는 경우:
            peers[source] = Stats()
        통계 = 동료[소스]
        item.sequence가 stats.numbers에 있으면:
            계속
        stats.observe(item.sequence, now)
        batch.append((item, len(stats.numbers)))


def flush_received(batch):
    일괄 처리가 아닌 경우:
        반환
    줄 = ["=================="]
    이전 = 없음
    예를 들면, 일괄적으로 개수를 세십시오.
        이전 값이 None이 아니고 이전 값이 sample.node와 같지 않으면:
            lines.append("+++")
        lines.append(format_sample(sample, count))
        이전 = sample.node
    lines.append("-------------------")
    print("\n".join(lines), flush=True)
    batch.clear()


클래스 Publisher:
    def __init__(self, node, writer, hz):
        self.node = 노드
        self.session = uuid4().hex
        self.writer = writer
        self.interval = 1 / hz (Hz이면 1, 그렇지 않으면 0)
        self.next_send = 0
        self.received = self.sent = self.invalid = 0
        self.lock = Lock()

    def publish(self, values):
        self.lock을 사용하면:
            self.received += 1
            now = monotonic()
            현재 값이 self.next_send보다 작으면:
                반환
            샘플 = MotionSample(self.node, self.session, self.sent + 1, *values)
            self.writer.write(샘플)
            self.sent = sample.sequence
            self.next_send = now + self.interval
            print(format_sample(sample), flush=True)


def create_app(publisher):
    앱 = Flask(__name__, static_folder=None)

    @app.post("/info")
    def receive():
        시도해 보세요:
            values ​​= motion(request.get_json(silent=True))
        제외(KeyError, TypeError, ValueError, OverflowError):
            publisher.invalid += 1
            return {"error": "유한한 시간, 플레이어 위치 및 플레이어 속도가 예상됩니다."}, 400
        publisher.publish(values)
        {"상태": "성공", "제어": ""}를 반환합니다.

    앱으로 돌아가기


def reader_tag(node):
    return f"motion-reader:{node}".encode("utf-8")


def external_readers(writer, node, local_reader=None):
    개수 = 0
    writer.get_matched_subscriptions()의 핸들에 대해:
        local_reader가 None이 아니고 handle이 local_reader.instance_handle과 같으면:
            계속
        endpoint = writer.get_matched_subscription_data(handle)
        엔드포인트가 None인 경우:
            계속
        태그 = endpoint.qos[Policy.Userdata]
        태그가 None이거나 tag.data가 reader_tag(node)와 같지 않으면:
            count += 1
    카운트를 반환합니다


def experiment(args, path):
    도메인 = 도메인(args.domain, configuration(args.ip, path))
    participant = DomainParticipant(domain.domain_id)
    토픽 = 토픽(참가자, "멀티캐스트모션실험", 모션샘플)
    리더 = 없음
    args.mode가 "send"가 아니면:
        qos = Qos(Policy.History.KeepLast(256), Policy.Userdata(reader_tag(args.node)))
        reader = DataReader(참가자, 토픽, qos=qos)
    게시자 = 서버 = 없음
    args.mode가 "receive"가 아닌 경우:
        publisher = Publisher(args.node, DataWriter(participant, topic), args.hz)
        logging.getLogger("werkzeug").setLevel(logging.WARNING)
        server = make_server("127.0.0.1", args.port, create_app(publisher))
        스레드(target=server.serve_forever, daemon=True).start()
        print(f"POST http://127.0.0.1:{args.port}/info max_hz={args.hz}", flush=True)
    print(f"{args.node} {args.mode} domain={args.domain} ip={args.ip}", flush=True)
    start = monotonic()
    보고서 = 시작 + 1
    피어 = {}
    배치 = []
    시도해 보세요:
        참인 동안:
            now = monotonic()
            독자가 None이 아닌 경우:
                receive_samples(reader, args.node, peers, now, batch)
            현재 시간이 보고 시간 이상 또는 현재 시간이 시작 시간 + 인수의 초 이상인 경우:
                flush_received(batch)
                line = f"{now-start:.1f}s"
                게시자인 경우:
                    matched = external_readers(publisher.writer, args.node, reader)
                    줄 += (f" HTTP={publisher.received} invalid={publisher.invalid}"
                             f" sent={publisher.sent} external_readers={matched}")
                독자가 None이 아닌 경우:
                    line += f" sources={len(peers)}"
                print(line, flush=True)
                (노드, 세션)에 대해 peers.items()의 통계:
                    print(f" {node}/{session[:6]} "
                          f"received={len(stats.numbers)} gaps={stats.gaps} "
                          f"idle={now-stats.seen_at:.2f}s", flush=True)
                보고서 = 현재 + 1
            현재 시간이 시작 시간 + 인수의 초 이상인 경우:
                휴식
            sleep(0.005)
    KeyboardInterrupt 제외:
        flush_received(batch)
    마지막으로:
        서버인 경우:
            server.shutdown()
            server.server_close()


def parse_args(mode=None, argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("node")
    parser.add_argument("--ip", required=True, type=IPv4Address)
    모드가 None인 경우:
        parser.add_argument("--mode", choices=["send", "receive", "both"], default="both")
    그렇지 않으면:
        parser.set_defaults(mode=mode)
    parser.add_argument("--domain", type=int, default=74)
    모드가 "수신"이 아닌 경우:
        parser.add_argument("--port", type=int, default=5000)
        parser.add_argument("--hz", type=int, choices=[0, 1, 10, 30, 60], default=1)
    parser.add_argument("--seconds", type=int, default=120)
    args = parser.parse_args(argv)
    1 <= args.seconds <= 600이 아니면:
        parser.error("1-600초를 사용하세요")
    인자 반환


def main(mode=None):
    args = parse_args(mode)
    TemporaryDirectory()를 tmp로 사용하는 경우:
        경로 = Path(tmp) / "motion.pcap"
        worker = Process(target=experiment, args=(args, path))
        worker.start()
        시도해 보세요:
            worker.join()
        KeyboardInterrupt 제외:
            worker.join(3)
        작업자의 종료 코드가 0이 아닌 경우:
            SystemExit("작업자가 실패했거나 중단되었습니다. 판단할 수 없습니다.")를 발생시킵니다.
        counts = inspect_capture(path)
        (종류, IP 주소)에 대해 counts.items()의 개수를 세십시오.
            print(f"TX {kind} destination={ip} count={count}")
        print("TX SPDP:", verdict(counts, "SPDP"))
        args.mode가 "receive"가 아닌 경우:
            결과 = 판결(counts, "DATA")
            print("TX 사용자 데이터:", 결과)
            결과가 "MULTICAST_ONLY"가 아닌 경우:
                SystemExit(2)를 발생시킵니다


만약 __name__이 "__main__"과 같다면:
    main()