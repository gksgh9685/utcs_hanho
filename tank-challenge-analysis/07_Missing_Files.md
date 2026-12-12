# 추가 자료 및 도구

| 자료 | 필요한 이유 |
| --- | --- |
| 추가 참조 라이브러리 ZIP | 요청에서 예고한 압축 파일. 확보 후 별도 분석 폴더로 풀고 DLL의 버전과 참조 이름을 대조 |
| 동일 배포본의 전체 Managed 폴더 | 직접 참조 14개와 간접 참조의 해석. [어셈블리 분석](02_Assembly_Dependencies.md) 참고 |
| `globalgamemanagers.assets`, `sharedassets0.assets`, `resources.assets` | 두 직렬화 파일이 가리키는 스크립트·에셋·리소스의 파일 간 연결 |
| 빌드의 Unity 기본 리소스 및 관련 스트림 파일 | `unity default resources`, `unity_builtin_extra`와 외부 스트림의 동일 버전 해석. 실제 제공 경로는 배포본으로 확인 |
| 배포 실행 파일, `UnityPlayer.dll`, 해당 런타임 폴더 또는 빌드 기록 | Mono/IL2CPP 실증과 API 동작 검증. Mono 배포라면 `MonoBleedingEdge`, IL2CPP 배포라면 `GameAssembly.dll`과 메타데이터 여부를 배포본에서 확인 |
| 기존 Notebook, 실행 환경 의존성, 익명화한 일반 상태 샘플 | 기존 Python 코드와 문서의 입력·응답·단위·버전 대조 |
| 배포본 EULA와 제작사 자료 | 내부 분석, 수정, 재사용의 허용 범위 및 공식 확장 지원 확인 |
| 허가된 프로젝트의 `Assets/`, `Packages/`, `ProjectSettings/` | 공식 확장 옵션 C, 버전과 장면 설정의 소스 수준 검증 |

ILSpy 데스크톱 또는 `ilspycmd`는 관리 IL의 C# 재구성에, UnityDataTools는 직렬화 오브젝트와 외부 에셋 참조 해석에 사용할 후보입니다. 현재 파일의 1차 메타데이터 분석에는 PowerShell과 Python 표준 라이브러리를 사용했습니다. 전문 도구 실행 및 전체 에셋 검증은 수행하지 않았습니다. [ILSpy](https://github.com/icsharpcode/ILSpy) · [UnityDataTools](https://github.com/Unity-Technologies/UnityDataTools)
