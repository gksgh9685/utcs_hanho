# Python 및 HTTP API 구조

제작사 문서의 `POST /info`에서는 **Unity가 HTTP 클라이언트**이고 외부 서비스가 JSON을 받는 엔드포인트를 제공합니다. 기존 Python/Jupyter는 그 외부 서비스의 실행 환경 후보입니다. DLL에서 UnityWebRequest 및 JSON 모듈 참조를 확인했지만 해당 경로의 실제 호출은 미확인입니다. [제작사 API 문서 3.2.2](https://bangbaedong-valley-co-ltd.gitbook.io/tank-challenge/3.-api/3.2-api-docs#id-3.2.2)

| 항목 | 공식 문서에서 확인한 계약 |
| --- | --- |
| 요청 | `POST /info`, `Content-Type: application/json` |
| 샘플 공통 필드 | 숫자 `time`, `distance` |
| 첫 번째 차량 | `playerPos`의 숫자 `x/y/z`, 숫자 `playerSpeed` |
| 두 번째 차량 | `enemyPos`의 숫자 `x/y/z`, 숫자 `enemySpeed` |
| 응답 | 200 응답에 `status`와 `message`가 예시로 있고, 시뮬레이션 상태를 바꾸는 선택 값도 예시에 존재. 400 응답에는 오류 예시가 있음 |

단일 본문에 두 상태가 들어 있으므로 외부 서비스에서 각 상태를 구별할 수 있습니다. 샘플에서 영속 차량 ID와 두 차량의 개별 타임스탬프는 확인되지 않았습니다. 시간 기준과 리셋 시 변화, 속도 단위, 필드 누락, 호출 빈도 및 설정 주소는 해당 빌드로 검증해야 합니다. 예시 본문에는 생략 표시와 구문상 누락이 있어 통째로 유효한 JSON 테스트 입력으로 복사하기 어렵습니다. 실행 검증에는 실제 수신 표본이 필요합니다.

```mermaid
flowchart LR
    U["Unity 시뮬레이터"] -->|"POST /info · JSON"| H["외부 HTTP 서비스"]
    H -->|"HTTP 응답"| U
    H -.->|"일반 상태 변환 제안"| D["DDS 발행 계층"]
```

Python 쪽에서 수신과 유효성 검사, 기록, 일반 상태 변환을 구성할 수 있습니다. Unity 쪽에서 물리 상태와 API 본문을 생성하며, Python에서 접근할 수 있는 경계는 설치 빌드가 노출하는 HTTP 계약입니다.

워크스페이스에서 기존 사용자 Notebook을 찾지 못했습니다. 로컬의 `onboard/src/api/telemetry.py`에는 같은 `POST /info` 선언이 있으나 자리표시 함수로 설명되어 있습니다. 실제 앱의 `onboard/app.py`는 기록용 블루프린트를 별도 등록하므로 동일 경로 여부만으로 사용자 Notebook과 같은 구현이거나 호환된다고 판정할 수 없습니다. [제작사 API 문서](https://bangbaedong-valley-co-ltd.gitbook.io/tank-challenge/3.-api/3.2-api-docs)
