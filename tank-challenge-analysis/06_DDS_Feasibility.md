# DDS 연동 타당성

| 기준 | A. 기존 HTTP와 외부 Python Bridge | B. 독립 합성 시험 | C. 원본 Unity 공식 확장 |
| --- | --- | --- | --- |
| 가능성 | 문서 계약 기준으로 조건부 가능. 외부 서비스의 일반 상태 수신 경로 사용 | 현재 자료로 설계 가능 | 공식 확장 지점과 제작사 권한에 의존 |
| 개발 환경 | 실행 가능한 제공 빌드, Python 3.11 x64, 기존 HTTP 서비스 또는 Flask | Python 3.11 x64, 독립 송수신 프로세스 | 프로젝트에 지정된 Unity Editor, 원본 프로젝트와 대상 플랫폼 빌드 환경 |
| 라이브러리 | Python 서비스와 Cyclone DDS Python | 로컬 요구사항의 `cyclonedds==11.1.0` | 제작사가 지원하는 SDK 또는 외부 통신 연동 인터페이스. 직접 DDS가 지원되는 경우 해당 바인딩과 네이티브 런타임 |
| 수정 | 기존 수신 서비스에 연동할 수 있으면 시뮬레이터 바이너리 수정 불필요 | 별도 합성 프로그램 | 공식 확장 방식에 따라 설정 또는 원본 프로젝트 작업 필요 |
| 의존성과 제약 | 엔드포인트 버전과 응답 계약, 주소와 포트, DDS 발견, HTTP 응답 지연, 필드 누락 | DDS 도메인, 타입, QoS, Windows 네이티브 wheel, 방화벽 및 네트워크 | 패키지 버전과 플랫폼 ABI, 스크립팅 백엔드, 스레드 및 배포 지원. 공개 문서에서 공식 DDS 확장 확인 불가 |
| 난이도 | 중간 | 낮음 | 높음 또는 자료 확보 전 산정 보류 |

A는 허용된 가상 시험에서 일반 상태만 수신하는 조건으로 평가합니다. 기존 HTTP 응답 계약을 유지하고, DDS 처리 지연이 HTTP 응답 경로에 전파되지 않도록 분리하는 방향이 적절합니다. 두 상태는 한 요청에서 추출되므로, 각각을 식별할 수 있어도 원천 샘플링 시각과 연결 장애는 공유할 수 있습니다.

B는 두 합성 차량이 별도로 실행되는 프로세스에서 자신의 Participant와 Writer를 소유하는 구성입니다. 구독자는 같은 DDS 도메인과 호환되는 타입·QoS로 연결하고 메시지 키로 차량을 구분합니다. Participant 별도 생성은 프로세스 격리나 별도 시뮬레이션 동작을 보장하지 않으므로 각각의 송신 프로세스를 종료하고 다른 쪽의 수신 지속 여부를 검증합니다. [Cyclone DDS Participant 문서](https://cyclonedds.io/docs/cyclonedds/latest/about_dds/domainparticipants.html)

합성 메시지 후보는 `vehicle_id`, `session_id`, `sequence`, `source_time`, `received_at_utc`, 일반 위치와 속도, `connection_status`입니다. 수신 시각과 원천 시각의 기준을 별도로 정의합니다. 호스트 간 단방향 지연을 평가하는 경우 시간 동기화와 오차 한계를 먼저 기록합니다. 최신 상태 보존, 연결 끊김 감지, 재시작 시 키와 시퀀스 처리, 유실과 역순 처리를 별도 시험 항목으로 둡니다. [Cyclone DDS Python IDL 문서](https://cyclonedds.io/docs/cyclonedds-python/latest/idl.html)

`dds-library/README.md`에는 로컬 및 두 PC smoke test가 있고 상태 메시지 모듈에는 TODO가 있습니다. 현재 작업의 DDS 실행 검증은 없습니다.
