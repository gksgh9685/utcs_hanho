# 합성 데이터로 DDS 수신 중단 확인하기

M3의 기본값인 `spdp`와 데이터 멀티캐스트도 허용하는 `true`를 비교한다.
`true`는 데이터 멀티캐스트를 강제하지 않는다. 실제 전송 주소는 별도로 확인해야 한다.
기본 도메인은 72이며 전용 토픽 `UtcsSyntheticRateProbe`만 사용한다.
시뮬레이터, HTTP, 기존 송수신 스크립트는 실행하지 않는다.

프로젝트 최상위에서 각 PC의 PowerShell에 다음 두 줄을 입력한다.
여러 어댑터가 있으면 각 명령에 `--ip`와 해당 PC의 실제 LAN 또는 Wi-Fi IPv4를 덧붙인다.

```powershell
$python = (Resolve-Path .\onboard\.venv\Scripts\python.exe).Path
Set-Location .\dds-library
```

각 PC에서 해당 줄만 실행한다. 기본 동작은 동시 송수신이다.

```powershell
# 유선 PC 1
& $python -B -m dds.rate_probe pc1 --policy spdp --hz 10 --seconds 90
# 유선 PC 2
& $python -B -m dds.rate_probe pc2 --mode send --policy spdp --hz 10 --seconds 90
# 무선 노트북
& $python -B -m dds.rate_probe laptop --policy spdp --hz 10 --seconds 90
```

노트북에서 pc1과 pc2의 수신을 확인한 뒤 약 20초 후 PC 2에서 새 창을 연다.
처음 두 줄로 환경을 준비하고 다음 명령을 실행한다. 기존 송신 창은 그대로 둔다.

```powershell
& $python -B -m dds.rate_probe pc2-reader --mode receive --policy spdp --seconds 30
```

노트북에서 **pc1**의 수신량이 추가 구독자 실행 전, 실행 중, 종료 후에 어떻게 바뀌는지 기록한다.
추가 프로세스는 자체 DDS 참여자도 만들므로 구독자 수만의 효과라고 단정할 수 없다.
모든 창이 종료되면 네 명령의 `spdp`를 모두 `true`로 바꿔 반복한다.
이후 정책을 고정하고 세 송신 창의 주파수를 1, 10, 20, 30, 60 Hz로 바꿔 비교한다.

## 출력 해석

- 3초마다 표시하는 sent와 received는 누적 건수다. 설정한 주파수는 목표치이며 실제 발행량은 sent로 확인한다.
- sources는 지금까지 관측한 송신 세션 수다. 같은 PC를 재시작하면 새 세션으로 표시한다.
- idle은 마지막 새 순번을 받은 뒤 흐른 초다. 송신 중인데도 계속 증가하면 수신 중단을 의심한다.
- gaps는 첫 수신 이후 건너뛴 순번 수다. 늦게 들어온 순번은 반영하지 않는다.
  DDS 캐시 덮어쓰기와 처리 지연도 포함될 수 있어 네트워크 패킷 손실률로 해석할 수 없다.
- 이 실험은 작은 합성 메시지를 사용한다. HTTP 처리 비용과 시뮬레이터의 CPU 부하는 재현하지 않는다.
