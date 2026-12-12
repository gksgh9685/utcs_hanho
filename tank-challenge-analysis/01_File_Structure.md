# 파일 구조와 개발 환경

| 파일 | 바이트 | 역할 |
| --- | ---: | --- |
| Assembly-CSharp.dll | 191488 | 프로젝트 관리 타입과 IL |
| level0 | 1294848 | 빌드 장면의 직렬화 객체 |
| globalgamemanagers | 197396 | 플레이어 전역 설정과 리소스 참조 |
| ScriptingAssemblies.json | 3781 | 병렬 `names`, `types` 배열로 기록한 스크립팅 어셈블리 목록. 이름 100개 |
| RuntimeInitializeOnLoads.json | 3101 | 시작 초기화 등록 17개 |
| boot.config | 156 | 그래픽 작업, 디버거 대기, GC 관련 시작 설정과 빌드 GUID |
| mscorlib.dll | 4632064 | .NET 기본 라이브러리 |
| netstandard.dll | 90112 | .NET Standard 호환 어셈블리 |
| Unity.InputSystem.dll | 1101312 | Unity Input System |
| UnityEngine.dll | 150552 | 모듈화된 엔진 API 집계 어셈블리 |
| UnityEngine.CoreModule.dll | 1554456 | Unity 핵심 API |
| UnityEngine.InputLegacyModule.dll | 38936 | 기존 입력 API |
| UnityEngine.JSONSerializeModule.dll | 22040 | Unity JSON 직렬화 API |
| UnityEngine.PhysicsModule.dll | 162328 | 3D 물리 API |
| UnityEngine.UnityWebRequestModule.dll | 58392 | HTTP 요청 지원 API |

`ttt/`에 파일 15개가 있습니다. 폴더와 프로젝트 파일을 검색했으나 추가 ZIP 또는 사용자 Notebook을 찾지 못했습니다. 추가 참조 DLL 15개가 들어 있다는 ZIP은 확인 대상에서 빠져 있습니다.

두 직렬화 파일은 포맷 버전 22, Unity 버전 문자열 `2023.1.9f1`, 플랫폼 코드 19입니다. DLL은 `ILOnly I386` 관리 PE이며 해당 표기는 플레이어 실행 파일의 비트수 판정에 사용할 수 없습니다. CLR 메타데이터 버전은 `v4.0.30319`, 직접 참조인 `netstandard`의 어셈블리 버전은 `2.1.0.0`입니다. Unity의 C# 스크립트 빌드와 부합하지만 원본 언어 버전과 컴파일러 옵션은 미확인입니다. Mono 가능성이 높으며, 최종 배포 백엔드는 실행 파일이나 빌드 설정으로 확정해야 합니다.

초기화 등록은 Cinemachine 5건, Unity.Collections 2건, Unity.InputSystem 2건, Unity.RenderPipelines.Core.Runtime 2건, HighDefinition.Runtime 4건, Universal.Runtime 1건, Unity.VisualScripting.Core 1건입니다. 이 숫자는 JSON의 등록 항목 수입니다. 초기화가 실제 실행되었는지와 장면에서 활성화된 렌더 파이프라인은 미검증입니다.
