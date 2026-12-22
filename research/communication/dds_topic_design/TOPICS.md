# 차량 DDS 토픽

`onboard/src/vehicle.py`는 온보드가 시뮬레이터 API와 주고받은 정보를 기록한다. 이 문서는 그 기록을 다른 PC에 보내는 DDS 토픽과, 중앙 서버가 전차에 보내는 경로 지시 토픽의 정의와 사용 규칙을 정리한다. 코드를 받은 뒤 [이전 정의에서 바뀐 점](#이전-정의에서-바뀐-점)과 [주의할 점](#주의할-점)을 먼저 확인한다.

| 위치 | 내용 |
| --- | --- |
| [dds/messages/status.py](dds/messages/status.py) | 두 토픽의 메시지 정의 |
| [dds/vehicle_topics.py](dds/vehicle_topics.py) | vehicle.py 기록을 메시지로 바꾸는 함수와 송신 클래스 `VehicleTopicPublisher` |
| [dds/vehicle_state_demo.py](dds/vehicle_state_demo.py) | 합성 데이터로 두 토픽을 보내고 받는 데모 |
| [tests/test_vehicle_topics.py](tests/test_vehicle_topics.py) | 시간 변환, 메시지 변환, 순번 검사. 실제 `vehicle.py` 클래스로도 검사한다 |
| [dds/messages/route.py](dds/messages/route.py) | 경로 지시 토픽의 메시지 정의 |
| [dds/route_topics.py](dds/route_topics.py) | 경로 튜플 변환, 중앙 서버 송신 클래스 `RoutePublisher`, 전차 수신 클래스 `RouteReceiver` |
| [dds/route_demo.py](dds/route_demo.py) | 경로를 보내고 받는 데모. 경로 계획 CSV를 여러 전차에 같은 경로로, 또는 전차마다 다른 경로로 보낼 수 있다 |
| [tests/test_route_topics.py](tests/test_route_topics.py), [tests/test_route_network.py](tests/test_route_network.py) | 경로 변환·검증·수신 규칙 검사, 늦게 켠 전차의 경로 수신 검사 |

## 토픽 목록

외부 도메인은 기본 71, 내부 도메인은 기본 75다. 두 도메인은 같은 메시지 형식을 사용한다. 차량 상태와 차량 활동의 QoS는 best effort, 차량별 최신 1개(`KeepLast(1)`)다. 경로 지시만 [다른 QoS](#utcsrouteassignmentv1)를 쓴다.

| 토픽 | 방향 | 보내는 시점 | 내용 |
| --- | --- | --- | --- |
| `UtcsVehicleStateV1` (차량 상태) | 내부 → 외부 | 새 위치가 있을 때 외부 최대 1Hz, 내부 최대 10Hz | 위치, 방향, 속도, 포탑 자세 |
| `UtcsVehicleActivityV1` (차량 활동) | 내부 → 외부 | 최대 1Hz | 마지막 충돌 시각, 마지막 주행 명령 |
| `UtcsRouteAssignmentV1` (경로 지시) | 외부 중앙 → 내부 차량 한 대 | 새 경로를 정했을 때 한 번 | 출발부터 도착까지의 경유점 전체 |

게이트웨이는 지정된 차량 ID만 중계하고 원래 순번을 유지한다. 내부 UtcsFrameStatusV1은 게이트웨이를 통과하지 않는다.

### `UtcsVehicleStateV1`

| 필드 | 형식 | 뜻 | vehicle.py 출처 |
| --- | --- | --- | --- |
| `vehicle_id` (key) | 문자열 | 전차 ID. 예: `sim-02` | `Vehicle.vehicle_id` |
| `session_id` | 문자열 | 온보드 서버를 켤 때마다 새로 생기는 ID | `Vehicle.session_id` |
| `sequence` | 정수 | 보낸 순번 | 송신할 때 붙임 |
| `sample_time_ms` | 정수 | 위치를 받은 PC 시각 (Unix epoch ms) | `Position.received_at` 변환 |
| `coordinate_frame` | 문자열 | 좌표 기준. 현재 `local`(그 PC의 지형 기준) | `Position.coordinate_frame` |
| `source` | 문자열 | 받은 경로. 예: `/info` | `Position.source` |
| `x`, `y`, `z` | 실수 | 위치 (m). x·z는 지면, y는 높이 | `Position.x`, `y`, `z` |
| `heading_deg` | 실수 | 차체 방향 (도) | `Telemetry.heading_deg` |
| `speed_mps` | 실수 | 속도. 단위는 아직 확인하지 않았다 | `Telemetry.speed_mps` |
| `turret_time_ms` | 정수 | 포탑 자세를 받은 PC 시각. 없으면 `0` | `TurretPose.received_at` 변환 |
| `turret_yaw_deg` | 실수 | 포탑이 향하는 지도 기준 방향 (도). 없으면 `0.0` | `TurretPose.yaw_deg` |
| `turret_pitch_deg` | 실수 | 포신 각도 (도, 위쪽이 양수). 없으면 `0.0` | `TurretPose.pitch_deg` |

스테레오 카메라가 포탑에 달려 있어서, 포탑 자세는 카메라가 보는 방향을 알려 준다. 깊이맵에서 찾은 물체를 지도에 놓을 때 쓰는 보고용 자세 정보이며, 이 토픽으로 포탑을 제어하지 않는다. 포탑 값은 시뮬레이터 `/info`의 `playerTurretX`, `playerTurretY`에서 기록된다.

### `UtcsVehicleActivityV1`

| 필드 | 형식 | 뜻 | vehicle.py 출처 |
| --- | --- | --- | --- |
| `vehicle_id` (key) | 문자열 | 전차 ID | `Vehicle.vehicle_id` |
| `session_id` | 문자열 | 온보드 세션 ID | `Vehicle.session_id` |
| `sequence` | 정수 | 보낸 순번 | 송신할 때 붙임 |
| `sample_time_ms` | 정수 | 이 요약을 만든 PC 시각 (Unix epoch ms) | `VehicleState.at` 변환 |
| `last_collision_time_ms` | 정수 | 마지막 충돌 PC 시각. 없으면 `0` | `Collision.received_at` 변환 |
| `last_action_time_ms` | 정수 | 마지막 주행 명령 PC 시각. 없으면 `0` | `MovementAction.received_at` 변환 |
| `move_ws` | 문자열 | 앞뒤 명령. `W` 앞, `S` 뒤, `""` 없음 | `MovementAction.move_ws` |
| `ws_weight` | 실수 | 앞뒤 세기 0~1 | `MovementAction.ws_weight` |
| `move_ad` | 문자열 | 좌우 명령. `A` 왼쪽, `D` 오른쪽, `""` 없음 | `MovementAction.move_ad` |
| `ad_weight` | 실수 | 좌우 세기 0~1 | `MovementAction.ad_weight` |

### `UtcsRouteAssignmentV1`

중앙 서버가 계산한 경로를 전차 한 대에 보낸다. vehicle.py 기록이 아니라 중앙 서버의 명령이다.

| 필드 | 형식 | 뜻 |
| --- | --- | --- |
| `target_vehicle_id` (key) | 문자열 | 경로를 받을 전차 ID. 예: `sim-02` |
| `source_id` | 문자열 | 보낸 쪽 ID. 예: `command-center` |
| `route_id` | 정수 | 경로 번호. 1부터 시작하고 다른 경로에 같은 번호를 다시 쓰지 않는다 |
| `sequence` | 정수 | 보낸 순번 |
| `sample_time_ms` | 정수 | 보낸 PC 시각 (Unix epoch ms) |
| `coordinate_frame` | 문자열 | 경유점 좌표 기준. 기본 `local`로 차량 상태 토픽과 같다 |
| `waypoints` | `Waypoint` 목록 | 지나갈 순서대로 놓인 경유점. 최대 4096개 |

`Waypoint`는 경유점 하나이며 `x`, `z`(m) 두 필드만 가진다. 전차 ID나 경로 번호는 메시지에만 있다.

- **경로 전체를 한 번에 보낸다.** 중앙 서버 경로 계획의 `(x, z)` 튜플 리스트를 `to_waypoints()`로 바꿔 메시지 하나에 담는다. 튜플 순서는 경로 CSV의 `x_m`, `z_m`과 같은 `(x, z)`다.
- **전차는 자기 ID의 새 경로만 적용한다.** `RouteReceiver.accept()`는 다른 전차의 경로와 이미 적용한 `route_id`를 무시하고, 새 경로면 `(x, z)` 튜플 리스트를 돌려준다. 전차는 그 점을 순서대로 따라간다.
- **QoS는 reliable, transient_local, 전차별 최신 1개다.** 경로는 가끔 한 번 보내고 잃으면 안 되며 메시지가 커서 여러 조각으로 나뉜다. 빠진 조각은 다시 보내고, 늦게 켠 전차도 마지막 경로를 받는다. 중앙 송신기와 내부 게이트웨이는 각각 살아 있는 동안 마지막 경로를 유지한다.
- 빈 경로, `(x, z)`가 아닌 점, 숫자가 아닌 좌표, 4096개를 넘는 경로는 보내기 전에 거부한다.
- 현재 경로 계획 결과는 0.25m 간격이라 226m 경로가 905개, 긴 경로는 3403개다. 그대로도 보낼 수 있지만, 점을 줄일지는 경로탐색 파트와 정한다.

### 토픽으로 보내지 않는 기록

| vehicle.py 기록 | 이유 |
| --- | --- |
| `StereoFrame`, `DetectModeFrame` | 그 PC 안의 파일 참조라서 다른 PC에서 쓸 수 없다. 영상은 [스테레오 RTSP](../stereo_rtsp/README.md)로 보낸다 |
| `MovementAction.request_position` | 위치는 차량 상태 토픽으로 보낸다 |

## 공통 규칙

| 항목 | 규칙 |
| --- | --- |
| 기준 | 차량 상태와 차량 활동에는 vehicle.py에 기록된 정보만 넣는다. 새 정보가 필요하면 vehicle.py에 기록을 먼저 추가한다. 경로 지시는 중앙 서버의 명령이라 이 기준에서 빠진다 |
| 시간 | 모든 시각은 PC 시각(Unix epoch ms)이다. 기록의 `received_at`(monotonic 초)을 보낼 때 변환한다. PC끼리 비교하려면 각 PC 시계를 NTP로 맞춘다 |
| 순번 | 토픽마다, 전차 세션마다 1부터 센다. 외부에서는 주기 제한으로 순번이 건너뛸 수 있다. 프로그램을 다시 켜면 1부터 다시 시작하고 `session_id`가 바뀐다 |
| 빈 값 | 포탑 자세, 충돌, 주행 명령이 아직 없으면 시각 `0`, 각도 `0.0`, 명령 `""`, 세기 `0.0`을 보낸다. 각도 `0.0`이 실제 값인지는 시각이 `0`인지로 구분한다 |
| QoS | 차량 상태와 차량 활동은 best effort다. 빠진 샘플은 다음 샘플로 대체한다. 경로 지시만 reliable이다 |

## 이전 정의에서 바뀐 점

`UtcsVehicleStateV1`은 이름은 그대로이고 필드가 바뀌었다. 정의가 다른 프로그램끼리는 연결되지 않을 수 있다.

| 항목 | 이전 | 현재 |
| --- | --- | --- |
| 좌표 기준 필드 | `frame_id` | `coordinate_frame` |
| 추가 필드 | | `session_id`, `source`, `heading_deg`, `speed_mps` |
| 포탑 자세 필드 (vehicle.py에 `TurretPose` 추가 후) | | `turret_time_ms`, `turret_yaw_deg`, `turret_pitch_deg` |
| 도메인 설정 | 단일 도메인 | `dds.domains.Domains`의 external, internal |
| QoS 상수 | `vehicle_state_demo.STATE_QOS` | `vehicle_topics.VEHICLE_TOPIC_QOS` |
| 토픽 | `UtcsVehicleStateV1` 하나 | `UtcsVehicleActivityV1`, `UtcsRouteAssignmentV1` 추가 |

## 토픽을 바꿀 때

1. 차량 토픽은 [dds/messages/status.py](dds/messages/status.py), 경로 지시는 [dds/messages/route.py](dds/messages/route.py) 한 곳만 고친다. 개발 단계에서는 토픽 이름을 `V1`으로 유지한다.
2. 변환 함수와 테스트, 이 문서의 필드 표를 함께 고친다.
3. 팀에 토픽 정의가 바뀌었다고 알린다.
4. 모든 PC가 최신 코드를 받은 뒤 송수신 프로그램을 다시 실행한다.

## 주의할 점

- [dds_many_to_many](../dds_many_to_many/README.md)에는 같은 이름 `UtcsVehicleStateV1`을 이전 필드로 쓰는 사본이 있다. 두 폴더의 프로그램을 같은 네트워크와 도메인에서 동시에 실행하지 않는다.
- `speed_mps`는 필드 이름만 m/s다. 시뮬레이터 `playerSpeed`의 단위는 아직 확인하지 않았다.
- 시간 변환은 `received_at`이 `time.monotonic()` 값이라고 전제한다. [vehicle_api.py](../../integration/driving_with_obstacle_detection/src/vehicle_api.py)가 이 시계로 기록하는 것을 확인했다. 다른 시계로 기록하면 변환 결과가 틀린다.
- 시뮬레이터 정보를 vehicle.py에 기록하는 코드는 [vehicle_api.py](../../integration/driving_with_obstacle_detection/src/vehicle_api.py)의 `VehicleSession`에 있다. 이 기록을 두 토픽으로 보내는 연결은 아직 없고, 현재는 데모의 합성 데이터만 보낸다.
- `VehicleSession`은 시뮬레이터의 `GET /init`마다 새 `Vehicle`과 `session_id`를 만든다. 연결할 때는 세션이 바뀌면 `VehicleTopicPublisher`도 새로 만들어 순번을 1부터 다시 시작한다.
- `tests/test_vehicle_topics.py`는 실제 `onboard/src/vehicle.py`로 변환을 검사한다. vehicle.py 필드가 바뀌어 이 테스트가 실패하면 토픽 정의도 함께 맞춘다.

## 실행과 테스트

Python 3.11 가상환경 준비는 [README](README.md#windows-pc-준비)를 따른다. 아래 명령은 이 폴더에서 실행한다.

아래 상태 및 경로 예제를 위해 먼저 별도 창에서 `python -m dds.gateway --vehicle-id sim-02`를 실행한다. [독립 서비스 실행 방법](README.md)을 참고한다.

```powershell
.\.venv\Scripts\python.exe -m dds.vehicle_state_demo receive
```

송신 PC에서 실행한다.

```powershell
.\.venv\Scripts\python.exe -m dds.vehicle_state_demo send --vehicle-id sim-02
```

수신 로그에 `VehicleStateV1`과 `VehicleActivityV1`이 번갈아 나오고, 토픽마다 `sequence`가 증가하면 정상이다.

경로 지시 데모는 송신을 먼저 켜도 된다. 수신 쪽 전차 ID가 `--vehicle-id`와 같을 때만 경로가 표시된다.

```powershell
.\.venv\Scripts\python.exe -m dds.route_demo send --vehicle-id sim-02 --route-id 1
.\.venv\Scripts\python.exe -m dds.route_demo receive --vehicle-id sim-02
```

경로 계획 CSV(`x_m`, `z_m` 열)를 보내려면 송신 명령에 `--csv <CSV 경로>`를 붙인다. 송신 창을 닫으면 나중에 켠 전차는 그 경로를 받지 못한다.

받은 경로로 시뮬레이터 전차를 실제로 움직이려면 [route_drive_bridge.py](dds/route_drive_bridge.py)를 수신 쪽 대신 실행한다. 자기 ID의 새 경로를 받으면 같은 PC의 주행 서버(기본 `http://127.0.0.1:5000`, 예: [simulator_movement_test.py](../../driving/path_planning_and_benchmark/src/simulator_movement_test.py))의 `POST /drive_route`에 한 번 넘긴다. 높이 `y`는 주행 서버 `GET /`의 현재 위치에서 가져오고, 서버가 시뮬레이터 위치를 받을 때까지 최대 30초 다시 시도한다. 경로 첫 점은 전차의 현재 위치 근처여야 한다.

```powershell
.\.venv\Scripts\python.exe -m dds.route_drive_bridge --vehicle-id sim-02
```

전차 쪽 프로그램(`route_drive_bridge`, `route_demo receive`, `vehicle_state_demo send`)은 `--vehicle-id`를 빼면 `ONBOARD_VEHICLE_ID` 환경변수, 그다음 이 폴더의 `.env.simule_id` 파일에서 전차 ID를 읽는다. 각 PC에서 `.env.simule_id.example`을 `.env.simule_id`로 복사해 자기 ID를 입력한다. 게이트웨이도 같은 설정을 읽는다.

DDS 송수신을 포함한 전체 테스트를 실행한다.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

DDS 참여자를 만들지 않는 테스트만 실행하려면 먼저 `$env:UTCS_OFFLINE_TESTS = "1"`을 설정한다.

## 나중에 추가할 토픽

| 토픽 | 필요한 선행 작업 |
| --- | --- |
| 모드 지시 (중앙 → 전차) | 출발·정지·대기 명령을 정의한다. 경로 지시와 같이 시뮬레이터 API 정보가 아니다 |
| 경로 진행 상황 (전차 → 중앙) | 전차가 따라가는 `route_id`와 지금 향하는 경유점 번호. vehicle.py에 기록을 먼저 추가한다 |
| 장애물 정보 | 객체 탐지 결과를 vehicle.py에 기록한 뒤 객체 탐지 파트와 클래스 목록을 정한다 |
