# DDS Library — 독립 실험

합성 데이터를 이용한 독립적인 일반 DDS 라이브러리 실험 영역이다.

## Windows PC 준비

- 저장소 접근 권한과 Git을 준비한다.
- **Windows x64용 Python 3.11**과 `py` 런처를 사용한다. `py -3.11 --version`으로 확인한다.
- Cyclone DDS Python 패키지와 버전은 `requirements.txt`에 기록되어 있다. Windows x64용 wheel에 필요한 Cyclone DDS C 라이브러리가 포함되어 있다.

저장소를 받은 뒤 `C:\UTCS\dds-library` 또는 해당 PC의 `dds-library` 디렉터리에서 실행한다.

```powershell
py -3.11 --version
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -X utf8 -m pip install --only-binary=:all: -r requirements.txt
.\.venv\Scripts\python.exe -c "from cyclonedds.domain import DomainParticipant; from importlib.metadata import version; print(version('cyclonedds'))"
```

마지막 명령의 예상 출력은 `11.1.0`이다. `.venv`가 이미 있다면 먼저 `.\.venv\Scripts\python.exe --version`으로 확인한다. 다른 Python 버전으로 만든 환경이 있으면 새 폴더 `.venv/dds311`에 환경을 생성하고, 이후 명령에서 해당 환경의 Python을 사용한다.

Windows용 Python 3.14 wheel은 이 패키지 버전에 제공되지 않는다. `Could not locate cyclonedds`가 나타나면 실행한 Python이 3.11 x64인지, 설치 명령에 `--only-binary=:all:`이 들어 있는지 확인한다. [PyPI 배포 파일](https://pypi.org/project/cyclonedds/11.1.0/#files)

## 로컬 송수신 확인

테스트할 PC의 PowerShell에서 `dds-library` 폴더를 열고, 먼저 아래 블록으로 표준 `venv`의 Python 경로를 선택한다. 새 PowerShell 창을 열면 다시 실행한다.

```powershell
$ddsPython = Get-Item -LiteralPath '.\.venv\Scripts\python.exe', '.\.venv\dds311\Scripts\python.exe' -ErrorAction SilentlyContinue |
    Select-Object -First 1 -ExpandProperty FullName
if (-not $ddsPython) {
    throw 'Open the dds-library directory and create the Python 3.11 venv first.'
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

두 PC를 같은 LAN 또는 Wi-Fi에 연결한다. 각 PC의 PowerShell에서 `dds-library` 폴더를 열고, [위의 Python 경로 선택 블록](#로컬-송수신-확인)을 먼저 실행한다. 각자 같은 창에서 아래의 수신 또는 송신 블록을 실행한다.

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
