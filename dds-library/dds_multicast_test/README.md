# Cyclone DDS 멀티캐스트 실험

## 시뮬레이터 데이터로 확인하기

`simulator.py`는 로컬 HTTP 요청의 시각, 자기 차량의 X/Y/Z 위치, 속도만 읽어 전용 토픽 `MulticastMotionExperiment`로 보낸다. 기존 M3 및 합성 데이터용 `probe.py`와 별도 실행한다. 5000번 포트를 다른 서버가 사용 중이면 동시에 열 수 없다.

각 PC에 이 폴더의 `probe.py`와 `simulator.py`가 모두 필요하다. 저장소 루트에서 아래 두 줄을 실행한다. 기존 onboard 환경에 Flask와 cyclonedds 11.1.0이 설치되어 있어야 한다.

```powershell
$python = (Resolve-Path .\onboard\.venv\Scripts\python.exe).Path
Set-Location .\dds-library\dds_multicast_test
```

한 PC의 두 창에서 각각 위 준비를 하고 아래 명령을 한 줄씩 실행한다. 수신 창을 먼저 시작한다. 송신 창은 로컬 `POST /info` 요청을 기다린다.

```powershell
& $python -B simulator.py test2 --ip 127.0.0.1 --mode receive --seconds 120
& $python -B simulator.py test1 --ip 127.0.0.1 --mode send --seconds 90 --hz 0
```

두 PC에서는 각 창의 `127.0.0.1`을 해당 PC의 실제 네트워크 IPv4로 바꾼다. 두 창을 분리하는 경우 [실행 가이드 4절](START_HERE.md)을 따른다. 같은 PC의 두 창에는 동일한 이름을 사용한다. 위 루프백 예시만 자기 데이터 필터를 피하도록 서로 다른 이름을 쓴다. HTTP 서버는 항상 로컬에서만 수신한다. `--hz 0`은 유효한 요청마다 발행하며 기본값은 최대 1Hz다. 합성 데이터 실험과 구분해 기록한다.

종료 시 송신 창에 `사용자 데이터 전송 방식 | 멀티캐스트만 사용`가 나와야 해당 실행에서 관측된 사용자 데이터가 모두 멀티캐스트였다고 판정한다. 그 외에는 종료 코드 2를 반환한다. 이 판정은 사후 검증이며 유니캐스트 자체를 차단하지 않는다. `HTTP 정상`이 0이면 입력을, `매칭된 다른 구독 프로세스`가 0이면 구독자 연결을 먼저 확인한다.

## 합성 데이터로 확인하기

유선 PC 두 대와 무선 노트북 한 대에서 두 번째 구독자가 들어올 때 첫 번째 구독자의 수신이 중단되는지 비교한다. 합성 데이터 전용 Domain 74, Topic `SyntheticMulticastExperiment`를 사용한다. M3와 기존 좌표 콘솔에는 영향을 주지 않는다.

| 설정 | M3 | 이 실험 |
|---|---|---|
| AllowMulticast | spdp | true |
| prefer_multicast | 기본값 | true |
| 사용자 데이터 | 유니캐스트 | 구독자 한 명부터 멀티캐스트 우선 |

Cyclone DDS는 멀티캐스트가 불가능하면 유니캐스트로 전환할 수 있다. 그래서 실험 종료 시 **송신 PC의 TX user DATA** 판정을 확인한다. 참여자 탐색 응답 등 일부 제어 트래픽은 유니캐스트일 수 있다.

## Windows 준비

각 PC에 이 폴더를 복사한다. 탐색기에서 `probe.py`가 있는 폴더를 열고 주소창에 `powershell`을 입력한다. Python 3.11 x64와 Cyclone DDS 11.1.0을 사용한다. 저장소의 기존 가상환경이 없으면 아래 블록이 이 폴더에 설치한다.

```powershell
$python = '..\.venv\Scripts\python.exe'
if (!(Test-Path $python)) {
    $python = '.\.venv\Scripts\python.exe'
    if (!(Test-Path $python)) { py -3.11 -m venv .venv }
    & $python -m pip install --only-binary=:all: cyclonedds==11.1.0
}
& $python -c "from importlib.metadata import version; print(version('cyclonedds'))"
ipconfig
$localIp = Read-Host 'Local IPv4'
```

각 PC의 실제 IPv4를 입력한다. 노트북은 Wi-Fi, 데스크톱은 이더넷 주소를 사용한다. 새 창마다 위 블록을 실행한다.

## 실험 1 — 구독자 수만 변경

**① Wi-Fi 노트북**에서 먼저 실행한다.

```powershell
& $python -B .\probe.py laptop --ip $localIp --mode receive --seconds 120
```

**② 유선 데스크톱 1**에서 10초 이내에 실행한다.

```powershell
& $python -B .\probe.py desk1 --ip $localIp --mode send --hz 1 --seconds 90
```

**③ 유선 데스크톱 2**에서 송신 시작 30초 후 실행한다.

```powershell
& $python -B .\probe.py desk2 --ip $localIp --mode receive --seconds 30
```

프로세스를 끝까지 실행한다. 송신 창의 `external_readers`가 1 → 2 → 1로 바뀌는 동안 노트북의 `received`가 계속 증가하는지 확인한다. 종료 후 매칭 해제까지 지연될 수 있다.

## 결과 해석

- `TX SPDP`는 송신한 참여자 탐색 메시지, `TX user DATA`는 송신한 사용자 데이터의 목적지 판정이다. 수신 전용 창에는 사용자 데이터 송신 판정이 없다.
- `MULTICAST_ONLY`는 관측한 해당 종류가 전부 멀티캐스트였다는 뜻이다. `MIXED`는 혼합, `UNICAST_ONLY`는 전부 유니캐스트, `INCONCLUSIVE`는 판정할 표본이 없다는 뜻이다.
- `sent`는 발행 횟수, `received`는 고유 순번 수다. `range`는 관측한 순번 범위, `gaps`는 그 범위 안의 누락 수다. 늦게 참여하면 처음과 끝에 놓친 데이터가 집계되지 않는다. `idle`은 마지막 새 순번을 받은 후 경과한 초다.
- 송신 중 수신이 완전히 멈추면 `gaps`가 그대로여도 `idle`이 늘어난다. 송신 종료 후에는 정상이다.
- Cyclone DDS가 생성한 임시 PCAP에서 송신 방향의 SPDP와 일반 사용자 DATA 및 DATA_FRAG만 집계한 뒤 파일을 지운다. 조각 수가 발행 횟수와 다를 수 있다. 실제 무선 구간의 전달 방식과 모든 RTPS 제어 패킷은 판정 대상에서 제외한다.

## 실험 2 — 전송 빈도와 크기 변경

실험 1을 반복하면서 송신 창의 `--hz`만 1, 10, 30, 60으로 변경한다. 그다음 10Hz로 고정하고 `--padding`을 0, 256, 512, 1024로 바꾼다. 이 값은 합성 문자열에 더하는 바이트 수다. 양방향 비교는 각 PC에서 `--mode both`로 별도 진행한다.

한 PC에서 먼저 확인하려면 각 창의 IPv4에 `127.0.0.1`을 입력한다. 단위 테스트는 `& $python -B -m unittest -v test_probe`로 실행한다.

설정 근거는 [Cyclone DDS 공식 설정 문서](https://cyclonedds.io/docs/cyclonedds/latest/config/config_file_reference.html)의 AllowMulticast, prefer_multicast, PacketCaptureFile 항목에서 확인할 수 있다.
