# 데스크톱 2대와 Wi-Fi 노트북 1대에서 DDS 실험하기

같은 ZIP을 세 PC에 복사해 각각 새 폴더에 압축을 푼다. 이 문서와 simulator.py가 있는 폴더에서 탐색기 주소창에 powershell을 입력한다. 기존 M3 파일을 덮어쓰지 않는다.

## 1. 최초 설치

Windows x64, Python 3.11 환경에서 실행한다. Python이 없으면 `winget install --id Python.Python.3.11 --exact --architecture x64 --scope user`로 설치하고 창을 다시 연다.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -X utf8 -m pip install --only-binary=:all: -r requirements.txt
.\.venv\Scripts\python.exe -B -m unittest discover -v
```

9개 테스트와 OK를 확인한다. 별도 가상환경 활성화나 실행 정책 변경은 필요 없다.

## 2. 창을 새로 열 때마다

```powershell
$python = (Resolve-Path .\.venv\Scripts\python.exe).Path
ipconfig
$localIp = Read-Host 'Local IPv4'
```

각 PC에서 공유기에 연결된 어댑터의 IPv4를 입력한다. 데스크톱은 이더넷, 노트북은 Wi-Fi 주소를 선택한다.

## 3. 이전 수신 중단 현상 재현

데스크톱 1에서만 시뮬레이터를 실행한다. 이 PC에서 기존 M3 송신 서버와 5000번 포트가 겹치지 않도록 한다. HTTP 입력 주소는 `http://127.0.0.1:5000/info`다.

**① 노트북에서 먼저 실행**

```powershell
& $python -B simulator.py laptop --ip $localIp --mode receive --seconds 120
```

**② 10초 이내에 데스크톱 1에서 실행**

```powershell
& $python -B simulator.py desk1 --ip $localIp --mode send --seconds 90 --hz 1
```

**③ 송신 시작 30초 후 데스크톱 2에서 실행**

```powershell
& $python -B simulator.py desk2 --ip $localIp --mode receive --seconds 30
```

데스크톱 1의 구독 프로세스 수가 1 → 2 → 1로 변할 때 노트북의 수신 건수, 누락 건수, 마지막 수신 후 경과 시간 변화를 기록한다. 두 번째 실험에서는 데스크톱 1의 `--hz 1`만 `--hz 0`으로 바꾼다. 0은 유효한 HTTP 요청마다 발행한다.

## 4. PC마다 발행과 구독을 두 터미널로 분리

각 PC에서 이 폴더에 PowerShell 두 개를 열고 **두 창 모두 2절을 실행**한다. 두 창의 이름과 IP는 같게, 다른 PC와는 서로 다르게 설정한다. 기존 both 모드나 3절 서버와 중복 실행하지 않는다.

### 구독 창을 먼저 시작

해당 PC의 한 줄만 실행한다. 이 창은 HTTP 서버를 열지 않으며 동일한 이름의 발행 데이터는 표시하지 않는다.

```powershell
& $python -B simulator.py desk1 --ip $localIp --mode subscribe --seconds 180
& $python -B simulator.py desk2 --ip $localIp --mode subscribe --seconds 180
& $python -B simulator.py laptop --ip $localIp --mode subscribe --seconds 180
```

### 발행 창

각 PC의 시뮬레이터 입력을 받는다. 해당 PC의 한 줄만 실행한다. 최근 발행한 값이 1초 간격으로 표시된다. 입력이 없으면 새 데이터를 만들지 않는다.

```powershell
& $python -B simulator.py desk1 --ip $localIp --mode publish --hz 1 --seconds 120
& $python -B simulator.py desk2 --ip $localIp --mode publish --hz 1 --seconds 120
& $python -B simulator.py laptop --ip $localIp --mode publish --hz 1 --seconds 120
```

## 5. 결과 판정

- HTTP 정상 건수가 0이면 로컬 입력이 없다. 입력 오류는 요청 형식 오류 건수다.
- 세 PC가 각자 두 창을 열면 발행 창의 매칭 수에는 같은 PC의 별도 구독 창도 포함되어 3개가 될 수 있다. 구독 창의 누적 송신 세션 2개는 상대 세션 두 개에서 데이터를 받은 적이 있다는 뜻이다.
- 송신 중 수신 건수가 멈추고 마지막 수신 후 경과 시간이 계속 늘어나는지 확인한다. 누락은 관측한 첫 순번과 마지막 순번 사이의 누락 수다. 완전히 끊길 때는 누락 건수가 증가하지 않을 수도 있다.
- 정상 종료 시 송신 창의 `사용자 데이터 전송 방식 | 멀티캐스트만 사용`를 확인한다. 탐색 결과인 `참여자 탐색 방식(SPDP) | 멀티캐스트와 유니캐스트 혼합`와 구분한다. 사용자 데이터에 혼합, 유니캐스트만 사용, 판정 불가가 나오면 종료 코드 2를 반환한다. 수신 전용 창에는 사용자 데이터 송신 판정이 없다.
- DDS가 기록한 송신 목적지를 사후 확인한다. 유니캐스트 대체 전송을 차단하지 않으며 공유기의 실제 무선 전송 방식을 판정하지 않는다.

## 기존 M3에서 달라진 부분

| 파일 | 내용 |
|---|---|
| simulator.py | 읽기 전용 HTTP 입력, 자기 차량의 시간·위치·속도 발행, 상대별 수신 통계, 수신 캐시 256건 |
| probe.py | Cyclone DDS 멀티캐스트 우선 설정, 임시 PCAP 판독, 별도 합성 실험 |
| test_probe.py, test_simulator.py | 설정·판정·입력·발행 주기 테스트 |
| requirements.txt | 주요 패키지 버전 통일 |

Domain 74와 MulticastMotionExperiment 토픽을 사용한다. AllowMulticast=true, prefer_multicast=true로 설정한다. 기존 M3와 실험 프로그램은 서로 다른 토픽을 사용하므로 세 PC 모두 같은 실험 파일을 실행한다. 이 실험에는 이동 명령이나 RTT 응답이 없다.
