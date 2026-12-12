# Tank Challenge 정적 분석

분석일은 2026-12-11이며 입력은 워크스페이스의 `ttt/`입니다. 이 폴더는 Unity Player의 분석용 부분 사본입니다. Unity 직렬화 헤더, .NET 어셈블리 메타데이터, 시작 설정과 공식 HTTP 계약을 확인했습니다.

| 질문 | 결론 |
| --- | --- |
| Unity 버전 | 두 직렬화 파일에 `2023.1.9f1` 기록 |
| 실행 백엔드 | 유효한 관리 IL과 기본 라이브러리 구성은 Mono 빌드에 부합함. 실행 배포본의 네이티브 런타임은 미제공 |
| 차량 상태 분리 | 문서상 두 차량의 위치와 속도를 구분할 수 있음. 장면 인스턴스 연결과 내부 상태 소유권은 미확인 |
| DDS 개발 방향 | 합성 데이터 시험 B를 먼저 검토하고, 제작사 지원과 시험 범위가 확인되면 기존 HTTP를 통한 읽기 전용 A를 평가 |
| 실행 검증 | 시뮬레이터, HTTP 연결 및 DDS 송수신은 미실행 |

[파일 구조](01_File_Structure.md) · [어셈블리](02_Assembly_Dependencies.md) · [클래스](03_Class_Architecture.md) · [장면](04_Scene_Architecture.md) · [API](05_API_Architecture.md) · [DDS](06_DDS_Feasibility.md) · [추가 자료](07_Missing_Files.md) · [로드맵](08_Development_Roadmap.md)

원본 경로와 분리하기 위해 보고서 위치를 `tank-challenge-analysis/`로 정했습니다. 분석 과정에서 원본 파일 변경, 압축 해제, 구현, 외부 업로드를 수행한 내역은 없습니다. 공개 개발 문서는 HTTP 사용 계약의 근거입니다. 제공 폴더와 확인 가능한 문서에서 내부 코드의 디컴파일·수정·재사용 허용 조항은 확인되지 않았습니다. 해당 범위는 동일 배포본의 EULA와 제작사의 조건으로 확인해야 합니다. [제작사 개발 문서](https://bangbaedong-valley-co-ltd.gitbook.io/tank-challenge)
