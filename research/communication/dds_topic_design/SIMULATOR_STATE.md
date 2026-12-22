# 시뮬레이터 상태 읽기

기존 Gateway 버전의 dds_topic_design 폴더에 압축을 푼다. 시뮬레이터와 주행 서버가 같은 PC에서 실행되어야 한다. 이 모듈은 HTTP 서버를 시작하지 않는다. GET / 응답에 latest_position, body_heading_degrees, heading_fresh, action_requests가 필요하다.

1. 이전 경로가 다시 전달되지 않게 경로 송신기와 route_drive_bridge를 종료한다. 같은 ID의 합성 송신기(vehicle_state_demo send)도 종료한다.
2. 주행 서버의 상태를 확인한다. 위치가 있고 heading_fresh가 True이며 action_requests가 증가해야 한다.
3. 아래 각 프로그램은 해당 PC의 dds_topic_design 폴더에서 별도 터미널로 실행한다. 이미 같은 ID의 게이트웨이가 실행 중이면 그대로 사용한다.

```powershell
# 시뮬레이터 PC
Invoke-RestMethod http://127.0.0.1:5000/
.\.venv\Scripts\python.exe -m dds.simulator_state --vehicle-id sim-02 --port 5000

# 온보드 게이트웨이 PC
.\.venv\Scripts\python.exe -m dds.gateway --vehicle-id sim-02

# 중앙 PC
.\.venv\Scripts\python.exe -m dds.vehicle_state_demo receive --network external
```

수신 로그의 source가 simulator-http-xz인지 확인한다. 위치는 로컬 좌표이며 속도는 연속된 X/Z 위치와 PC 수신 간격으로 추정한다. 최초 관측, 3초 초과 공백, 카운터 초기화 후에는 다음 관측까지 기다린다. 액션 요청이 멈추거나 방향이 오래되면 송신을 중단한다. 활동, 충돌, 포탑 자세는 수집하지 않는다. turret_time_ms가 0이면 자세는 미수신이다. 종료는 Ctrl+C다.
