# 노트북 DDS 송수신

Windows x64 · Python 3.11 · laptop · Wi-Fi 192.168.0.36 · HTTP 5001 · Domain 74 · MulticastMotionExperiment

새 폴더에 압축을 풀고 publish.py가 있는 폴더의 주소창에 powershell을 입력합니다. 모든 파일과 laptop.ini를 함께 두세요. 기존 데스크톱용 가상환경은 복사하지 않습니다.

## 처음 한 번

Python 3.11이 없으면 PowerShell에서 winget install --id Python.Python.3.11 --exact --architecture x64 --scope user 실행 후 새 창을 엽니다.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -X utf8 -m pip install --only-binary=:all: -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -v
ipconfig
```

기본 설정으로 테스트 16개와 OK를 확인합니다. Wi-Fi IPv4가 다르면 laptop.ini의 ip 값을 해당 노트북 주소로 변경합니다. 이 설정은 어댑터 주소를 변경하지 않습니다.

## 창 1 · 수신

```powershell
$env:CYCLONEDDS_URI = $null
.\.venv\Scripts\python.exe -B -X utf8 subscribe.py
```

## 창 2 · 발행

같은 폴더에서 새 창을 엽니다.

```powershell
$env:CYCLONEDDS_URI = $null
.\.venv\Scripts\python.exe -B -X utf8 publish.py
```

로컬 HTTP 입력 주소는 http://127.0.0.1:5001/info 입니다. Request Port를 5001로 맞춥니다. 수신에는 HTTP 포트가 필요 없습니다. 기본 1Hz로 유효한 입력이 있을 때만 발행합니다. 같은 이름의 데이터는 제외하므로 상대 PC에서는 desk1 또는 desk2를 사용하세요.

수신 창에서는 1초 단위로 새 메시지를 묶어 표시하고 송신자가 바뀌면 +++로 구분합니다. 두 창은 각각 Ctrl+C로 종료합니다. 임시 패킷 기록과 통계가 누적되므로 장시간 사용 시 디스크와 메모리를 확인하세요.

## 합성 데이터 한 건 확인

다른 이름의 수신자가 연결된 상태에서 실제 입력을 멈추고 별도 PowerShell 창에서 실행합니다.

```powershell
$body = @{time=1; playerPos=@{x=1; y=2; z=3}; playerSpeed=4} | ConvertTo-Json -Compress
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:5001/info' -ContentType 'application/json' -Body $body
```

HTTP=0이면 입력을, external_readers=0이면 상대 수신 창과 네트워크를 확인합니다. 종료 시 TX user DATA는 발행 목적지 판정이며 상대의 수신 여부는 수신 창에서 확인합니다. 데이터가 없으면 INCONCLUSIVE와 종료 코드 2가 나올 수 있습니다.
