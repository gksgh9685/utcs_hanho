# sim-02 실제 시뮬레이터 상태 연결

Windows x64와 Python 3.11에서 압축을 풀고 이 README가 있는 폴더에서 PowerShell을 연다. 기존 dds-library의 실행 스크립트와 별도 구성이다.

```powershell
if (-not (Test-Path .venv/Scripts/python.exe)) { py -3.11 -m venv .venv }
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements.txt
```

먼저 같은 ID의 합성 송신기와 이전 경로 송신기, route_drive_bridge를 종료한다. 각 명령은 같은 폴더에서 별도의 창으로 실행한다. 이미 실행 중인 주행 서버나 게이트웨이는 중복 실행하지 않는다.

```powershell
# 1. 시뮬레이터 PC에 호환되는 주행 서버가 없을 때만 실행
.\.venv\Scripts\python.exe ..\..\driving\path_planning_and_benchmark\src\simulator_movement_test.py

# 2. 온보드 PC에서 차량별 한 번
.\.venv\Scripts\python.exe -m dds.gateway --vehicle-id sim-02

# 3. 시뮬레이터 PC에서 실제 상태 송신
.\.venv\Scripts\python.exe -m dds.simulator_state --vehicle-id sim-02

# 4. 중앙 PC에서 외부 상태 수신
.\.venv\Scripts\python.exe -m dds.vehicle_state_demo receive --network external
```

시뮬레이터의 Request Port를 5000으로 설정하고 Tracking Mode와 Log Mode를 켠다. 중앙 수신 로그의 차량 ID와 source='simulator-http-xz'를 확인한다. 속도는 위치에서 추정한다. [상세 확인 방법](SIMULATOR_STATE.md)을 참고한다. 아래 합성 데이터 예제는 별도 시험용이다.

# DDS Library — 독립 실험

합성 데이터를 이용한 독립적인 일반 DDS 라이브러리 실험 영역이다.

## Windows PC 준비

- 저장소 접근 권한과 Git을 준비한다.
- **Windows x64용 Python 3.11**과 `py` 런처를 사용한다. `py -3.11 --version`으로 확인한다.
- Cyclone DDS Python 패키지와 버전은 `requirements.txt`에 기록되어 있다. Windows x64용 wheel에 필요한 Cyclone DDS C 라이브러리가 포함되어 있다.

저장소를 받은 뒤 `C:\UTCS\research\communication\dds_topic_design` 또는 해당 PC의 `dds_topic_design` 디렉터리에서 실행한다.

```powershell
py -3.11 --version
if (-not (Test-Path .venv/Scripts/python.exe)) { py -3.11 -m venv .venv }
.\.venv\Scripts\python.exe -X utf8 -m pip install --only-binary=:all: -r requirements.txt
.\.venv\Scripts\python.exe -c "from cyclonedds.domain import DomainParticipant; from importlib.metadata import version; print(version('cyclonedds'))"
```

마지막 명령의 예상 출력은 `11.1.0`이다. `.venv`가 이미 있다면 먼저 `.\.venv\Scripts\python.exe --version`으로 확인한다. 다른 Python 버전으로 만든 환경이 있으면 새 폴더 `.venv/dds311`에 환경을 생성하고, 이후 명령에서 해당 환경의 Python을 사용한다.

Windows용 Python 3.14 wheel은 이 패키지 버전에 제공되지 않는다. `Could not locate cyclonedds`가 나타나면 실행한 Python이 3.11 x64인지, 설치 명령에 `--only-binary=:all:`이 들어 있는지 확인한다. [PyPI 배포 파일](https://pypi.org/project/cyclonedds/11.1.0/#files)

## 로컬 송수신 확인

테스트할 PC의 PowerShell에서 `dds_topic_design` 폴더를 열고, 먼저 아래 블록으로 표준 `venv`의 Python 경로를 선택한다. 새 PowerShell 창을 열면 다시 실행한다.

```powershell
$ddsPython = Get-Item -LiteralPath '.\.venv\Scripts\python.exe', '.\.venv\dds311\Scripts\python.exe' -ErrorAction SilentlyContinue |
    Select-Object -First 1 -ExpandProperty FullName
if (-not $ddsPython) {
    throw 'Open the dds_topic_design directory and create the Python 3.11 venv first.'
}
& $ddsPython --version
```

같은 창에서 아래 블록을 실행한다. 같은 프로세스에서 DDS 참여자 두 개를 만들어 합성 문자열 한 건을 송수신한다.

```powershell
@'
from dataclasses import dataclass
from time import monotonic, sleep

from cyclonedds.domain import DomainParticipant
from cyclonedds.idl import IdlStruct
from cyclonedds.pub import DataWriter
from cyclonedds.sub import DataReader
from cyclonedds.topic import Topic


@dataclass
class SmokeMessage(IdlStruct):
    text: str


sender = DomainParticipant(71)
receiver = DomainParticipant(71)
writer = DataWriter(sender, Topic(sender, "UtcsDdsSmoke", SmokeMessage))
reader = DataReader(receiver, Topic(receiver, "UtcsDdsSmoke", SmokeMessage))

deadline = monotonic() + 8
while monotonic() < deadline:
    writer.write(SmokeMessage("hello-dds"))
    sleep(0.25)
    if any(getattr(sample, "text", None) == "hello-dds" for sample in reader.take()):
        print("DDS smoke test OK")
        break
else:
    raise SystemExit("DDS smoke test failed: no sample received")
'@ | & $ddsPython -
```

`DDS smoke test OK`가 나오면 해당 PC에서 패키지 로드와 로컬 송수신이 동작한 것이다.

## 두 PC 간 송수신 확인

두 PC를 같은 LAN 또는 Wi-Fi에 연결한다. 각 PC의 PowerShell에서 `dds_topic_design` 폴더를 열고, [위의 Python 경로 선택 블록](#로컬-송수신-확인)을 먼저 실행한다. 각자 같은 창에서 아래의 수신 또는 송신 블록을 실행한다.

### 1. 수신 PC

아래 블록을 먼저 실행하고 `Waiting for DDS messages...`가 나오면 창을 열어 둔다.

```powershell
@'
from dataclasses import dataclass
from time import sleep

from cyclonedds.domain import DomainParticipant
from cyclonedds.idl import IdlStruct
from cyclonedds.sub import DataReader
from cyclonedds.topic import Topic


@dataclass
class SmokeMessage(IdlStruct):
    text: str


participant = DomainParticipant(71)
topic = Topic(participant, "UtcsDdsSmoke", SmokeMessage)
reader = DataReader(participant, topic)

print("Waiting for DDS messages...", flush=True)
while True:
    for sample in reader.take():
        if isinstance(sample, SmokeMessage):
            print(f"Received: {sample.text}", flush=True)
    sleep(0.2)
'@ | & $ddsPython -
```

### 2. 송신 PC

아래 블록을 실행하면 합성 메시지를 1초마다 보낸다.

```powershell
@'
from dataclasses import dataclass
from time import sleep

from cyclonedds.domain import DomainParticipant
from cyclonedds.idl import IdlStruct
from cyclonedds.pub import DataWriter
from cyclonedds.topic import Topic


@dataclass
class SmokeMessage(IdlStruct):
    text: str


participant = DomainParticipant(71)
topic = Topic(participant, "UtcsDdsSmoke", SmokeMessage)
writer = DataWriter(participant, topic)

while True:
    writer.write(SmokeMessage("hello-dds"))
    print("Sent: hello-dds", flush=True)
    sleep(1)
'@ | & $ddsPython -
```

수신 PC에 `Received: hello-dds`가 찍히면 송신 PC에서 수신 PC 방향으로 통신에 성공한 것이다. 양방향을 확인하려면 두 PC에서 `Ctrl+C`로 종료하고 역할을 바꿔 다시 실행한다.

수신 로그가 나오지 않으면 두 PC가 같은 네트워크에 연결되어 있는지, Windows 방화벽이 각 PC에서 사용하는 Python의 DDS UDP 통신을 허용하는지 확인한다.

## 유선 LAN 게이트웨이와 독립 프로세스

중앙은 외부 71, 온보드 서비스는 내부 75를 쓴다. 두 도메인에 참여하는 게이트웨이는 차량 ID마다 하나만 실행한다. 기존 --network both 대신 아래 명령을 각각 별도 창에서 실행한다. 같은 75를 공유하는 다른 PC도 메시지를 볼 수 있다. ID 필터는 인증 기능이 아니다.

### 온보드

```powershell
.\.venv\Scripts\python.exe -m dds.gateway --vehicle-id sim-01
.\.venv\Scripts\python.exe -m dds.vehicle_state_demo send --vehicle-id sim-01
.\.venv\Scripts\python.exe -m dds.route_demo receive --vehicle-id sim-01
.\.venv\Scripts\python.exe -m dds.recorder --vehicle-id sim-01 --output records/sim-01.jsonl
```

상태 송신은 합성 데이터다. 경로 데모는 수신 내용만 표시한다. 시뮬레이터 주행용 route_drive_bridge도 내부 75를 쓴다. 중앙 송신기나 게이트웨이가 보관 중인 이전 경로도 전달될 수 있으므로 연결 전에 확인한다.

영상 상태 서비스는 선택 사항이다. 아래 경로를 PNG 입력 폴더로 바꾼다. 매초 수정 시각 기준 최신 PNG의 파일명, 크기와 시각을 75에 알린다. 기존 RTSP 송출은 별도로 실행한다. 기록 서버는 같은 ID의 상태, 활동, 경로, 영상 메타데이터를 JSONL로 누적한다.

```powershell
.\.venv\Scripts\python.exe -m dds.video_status --vehicle-id sim-01 --folder .\capture_images\L --camera L
```

### 중앙 및 확인

```powershell
.\.venv\Scripts\python.exe -m dds.vehicle_state_demo receive --network external
.\.venv\Scripts\python.exe -m dds.route_demo send --vehicle-id sim-01 --route-id 1
```

외부 상태와 활동은 각각 최대 1Hz, 내부 상태는 최대 10Hz다. 내부 수신은 --network internal을 쓴다. 특정 ID를 제외하려면 --exclude-id sim-01을 붙인다. 마지막 상태 수신 후 3초가 지나면 Stale이 표시된다. 게이트웨이 종료 후에도 내부 상태 송신과 기록은 계속된다. 각 창은 Ctrl+C로 종료한다.

도메인은 `UTCS_EXTERNAL_DOMAIN`과 `UTCS_INTERNAL_DOMAIN` 환경변수로 변경한다. 서로 다른 0 이상의 정수를 사용한다. 차량 및 경로 실행기는 시작 시 config/multicast.xml에 두 번호를 적용한다. 기존 `CYCLONEDDS_URI`가 있으면 해당 설정이 우선하므로 도메인 번호와 인터페이스를 확인한다. 설치 확인용 DDS-CHECK-42는 기존 71을 유지한다.

### 차량 상태 데이터 멀티캐스트 검증

송신 PC와 모든 수신 PC에 [multicast.xml](config/multicast.xml)을 복사한다. 기존 송수신을 종료하고, 각 PC의 `dds_topic_design` PowerShell 창에서 다음 설정을 적용한다.

```powershell
$env:CYCLONEDDS_URI = Get-Content -LiteralPath .\config\multicast.xml -Raw -ErrorAction Stop
```

같은 창에서 위의 수신 명령을 각 수신 PC에서 먼저 실행한다. 송신 PC에서는 캡처에서 차량 상태 패킷을 찾을 수 있도록 테스트용 ID를 넣어 실행한다.

```powershell
& $ddsPython -m dds.gateway --vehicle-id DDS-CHECK-42
# Run in a separate terminal
& $ddsPython -m dds.vehicle_state_demo send --vehicle-id DDS-CHECK-42
```

이 설정은 기본 도메인 71과 75에서 검색과 데이터 멀티캐스트를 허용하고 데이터 멀티캐스트를 우선한다. 멀티캐스트를 사용할 수 없으면 Cyclone DDS가 유니캐스트를 사용할 수 있다. 송신 PC에서 패킷을 캡처해 `DDS-CHECK-42`가 들어 있는 RTPS 패킷의 목적지가 멀티캐스트 그룹인지 확인한다. 각 수신 PC에서 공통 순번과 좌표도 확인한다.

테스트 종료 후 같은 PowerShell 창에서 임시 설정을 해제한다.

```powershell
Remove-Item Env:CYCLONEDDS_URI -ErrorAction SilentlyContinue
```
