# Windows PC 3대 동시 송수신

기존 프로젝트와 onboard 가상환경이 준비된 PC 세 대에 같은 dds-library/three-pc 폴더를 복사한다.
기존 2대용 프로그램은 Ctrl+C로 종료한다. 프로젝트 최상위에서 각 PC마다 PowerShell 두 개를 열고
각각 아래 명령으로 이동한다.

```powershell
Set-Location .\dds-library\three-pc
```

| PC | 로컬 IP | Request Port | 터미널 1 | 터미널 2 | 수신 ID |
|---|---|---|---|---|---|
| desktop | 192.168.0.82 | 5001 | .\desktop-subscribe.ps1 | .\desktop-publish.ps1 | sim-2, sim-3 |
| laptop | 192.168.0.37 | 5000 | .\laptop-subscribe.ps1 | .\laptop-publish.ps1 | sim-1, sim-3 |
| desktop2 | 192.168.0.20 | 5002 | .\desktop2-subscribe.ps1 | .\desktop2-publish.ps1 | sim-1, sim-2 |

세 PC 모두 같은 멀티캐스트 지원 LAN에서 Domain 72와 UtcsVehicleStatusThreePC 토픽을 사용한다.
각 PC의 시뮬레이터에서 표의 Request Port를 지정하고 세 시뮬레이터를 시작한다.
각 수신 창에서 다른 두 ID의 Time이 계속 갱신되면 여섯 방향 모두 수신한 것이다.
송신 창에는 로컬 ID만 표시된다. 로그 출력은 약 3초 간격이다.

IP가 달라지면 peers.psd1에서 해당 Address를 바꾸거나 두 명령에 모두 -LocalIP 옵션으로 실제 주소를 지정한다.
-ShowConfig 옵션은 실행 없이 설정만 표시한다. 프로젝트 루트의 2대용 스크립트와 혼용하지 않는다.
