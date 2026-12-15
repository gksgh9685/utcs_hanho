# 데스크탑과 노트북 간 Cyclone DDS 양방향 통신

두 Windows PC에서 각각 시뮬레이터를 실행하고 상대 PC의 모의 차량 상태를 수신한다. 아래 구성으로 **데스크탑에서 `sim-2`, 노트북에서 `sim-1`이 동시에 수신되는 것을 확인했다.**

## 통신 구조

각 시뮬레이터는 같은 PC의 Flask 서버로 상태를 보낸다(`POST /info`). Publisher는 그중 `player`의 시각, 위치, 속도를 DDS로 발행한다. 두 PC는 같은 Domain ID `72`를 사용하며 방향별로 토픽을 구분한다.

| 송신 | DDS 토픽 | 수신 |
|---|---|---|
| 데스크탑 `sim-1` | `UtcsVehicleStatusDesktopToLaptop` | 노트북 Subscribe |
| 노트북 `sim-2` | `UtcsVehicleStatusLaptopToDesktop` | 데스크탑 Subscribe |

실행 스크립트는 기존 `CYCLONEDDS_URI` 값을 지우고 `--multicast-interface`로 로컬 어댑터를 선택한다. [통신 모듈](dds/vehicle_telemetry.py)은 해당 인터페이스에서 멀티캐스트를 허용한다. 이전 유니캐스트 구성처럼 상대 PC의 IP를 고정 피어로 지정하지 않는다.

## 1. 두 PC 준비

모든 PowerShell 명령은 **저장소 최상위 폴더**에서 실행한다. 이미 두 PC에서 실행 환경을 준비했다면 2단계로 이동한다.

실행 스크립트는 두 PC 모두 `onboard\.venv\Scripts\python.exe`를 직접 호출한다. [DDS 단독 실험](README.md)에서 만드는 `dds-library\.venv`와 경로가 다르다. 가상환경은 다른 PC에서 복사하지 않고 각 PC에서 만든다.

Windows x64용 Python 3.11과 `py` 런처가 설치된 새 환경에서 다음을 실행한다. 정상적인 `onboard\.venv`가 있으면 생성 명령은 생략한다.

```powershell
py -3.11 --version
py -3.11 -m venv .\onboard\.venv
.\onboard\.venv\Scripts\python.exe -m pip install --only-binary=:all: -r .\dds-library\requirements.txt -r .\onboard\requirements.txt
.\onboard\.venv\Scripts\python.exe -m pip check
```

## 2. 네트워크와 시뮬레이터 설정

두 PC를 멀티캐스트가 허용되는 같은 로컬 네트워크에 연결한다. 각 PC에서 `ipconfig`를 실행해 활성 어댑터의 IPv4 주소를 확인한다.

| 항목 | 데스크탑 | 노트북 |
|---|---|---|
| 확인 당시 네트워크 | 유선 이더넷 | Wi-Fi |
| 로컬 IPv4 주소 | `192.168.0.82` | `192.168.0.37` |
| Simulator ID | `sim-1` | `sim-2` |
| Mode | Simulation | Simulation |
| Request Port | `5001` | `5003` |
| Interval | 0.5초 | 0.5초 |
| Use Enemy Server | 체크 해제 | 체크 해제 |

**IP가 바뀌면 해당 PC의 Publish와 Subscribe 파일 두 개에서 `--multicast-interface` 뒤의 주소를 자기 PC의 새 IPv4 주소로 바꾼다.** 예를 들어 노트북 Wi-Fi 주소가 바뀌면 노트북 파일 두 개만 수정한다. 변경 후 실행 중인 두 프로세스를 다시 시작한다.

Request Port는 로컬 시뮬레이터가 `127.0.0.1`의 Flask 서버에 접속할 때 사용한다. 각 PC의 Publish 파일에 있는 `--port`와 일치해야 한다. PC 간 DDS 통신은 별도의 UDP 포트를 사용한다.

## 3. 터미널 네 개 실행

각 PC에서 PowerShell 창을 두 개씩 연다. 아래 표의 **각 명령을 별도 창**에서 실행한다. 두 수신기를 먼저 시작하고 두 송신기를 실행한 뒤 양쪽 시뮬레이터를 시작한다.

| 순서 | 실행 위치 | 명령 | 데이터가 들어올 때 표시되는 ID |
|---|---|---|---|
| 1 | 데스크탑 수신 | `.\desktop-subscribe.ps1` | `[sim-2 / player]` |
| 2 | 노트북 수신 | `.\laptop-subscribe.ps1` | `[sim-1 / player]` |
| 3 | 데스크탑 송신 | `.\desktop-publish.ps1` | `[sim-1 / player]` |
| 4 | 노트북 송신 | `.\laptop-publish.ps1` | `[sim-2 / player]` |

수신 창에 `Listening on DDS topic`과 토픽 이름이 나타나면 수신 대기 상태다. 이 문구만으로는 상대 송신기와 연결됐는지 알 수 없다.

## 4. 양방향 수신 확인

**양쪽 Subscribe 창에서 상대 ID와 함께 갱신되는 값을 확인한다.** Publish 창에는 자기 PC가 보낸 데이터가 같은 형식으로 표시된다. 송신 로그만으로 상대 PC의 수신 성공을 판단할 수 없다.

예를 들어 노트북 Subscribe 창에는 다음과 같이 표시된다. 숫자는 예시다.

```text
[sim-1 / player]
  Time     2865.031
  Position x=116.694, y=14.361, z=171.280
  Speed    0.017
```

- 두 시뮬레이터가 실행되는 동안 데스크탑 Subscribe에서 `sim-2`, 노트북 Subscribe에서 `sim-1`의 `Time`이 계속 바뀌는지 확인한다.
- 로그는 데이터가 있을 때 약 3초 간격으로 출력된다. 수신기는 그동안 들어온 최신 상태를 표시하므로 양쪽 창의 숫자가 매번 정확히 같을 필요는 없다.
- 출처를 구분하기 어려우면 한쪽 시뮬레이터만 잠시 멈춘다. 마지막 수신분이 표시된 뒤 상대 PC의 해당 ID 갱신이 멈추고, 재개하면 다시 갱신되는지 확인한다.
- 종료할 때는 시뮬레이터를 멈추고 각 PowerShell 창에서 `Ctrl+C`를 누른다.

## 문제 해결

| 증상 | 확인할 사항 |
|---|---|
| `does not match an available interface` | 실행 파일이 현재 PC용인지 확인하고 `ipconfig` 결과와 `--multicast-interface`를 비교한다. |
| `No Python at ...` 또는 `No module named 'flask'` | 해당 PC에서 생성한 `onboard\.venv`인지 확인하고 1단계의 두 의존성 파일을 설치한다. |
| Publish 창에 데이터가 나오지 않음 | 시뮬레이터가 실행 중인지, Request Port가 로컬 Publisher의 `--port`와 일치하는지 확인한다. |
| 한 방향으로만 수신됨 | 문제가 있는 방향의 Publish와 상대 Subscribe에서 토픽 철자와 Domain ID를 비교한다. 두 파일 모두 `--multicast-interface`를 사용하는지 확인한다. |
| 수신 창에 대기 문구만 표시됨 | 두 PC의 네트워크, Wi-Fi 단말 격리, 멀티캐스트 허용 여부, 해당 Python의 Windows 방화벽 UDP 정책을 확인한다. ping 결과만으로 DDS 연결 여부를 판정하지 않는다. |

기존 유니캐스트 설정에서 노트북이 `sim-1`을 받지 못하는 현상이 있었다. 두 PC 모두 멀티캐스트 설정으로 변경한 뒤 양방향 수신을 확인했다. 당시 네트워크와 방화벽 설정도 조정했으므로 최초 장애 원인을 하나로 확정하지는 않았다.
