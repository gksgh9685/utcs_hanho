# 클래스 구조

`Assembly-CSharp.dll` 모듈 MVID는 `6cfd6a10-91ef-40fb-8e9f-b9e5f9d277c0`입니다. 메타데이터 전용 타입 열거에서 166개 슬롯 중 157개가 반환되고 9개가 해석되지 않았습니다. 반환된 타입에도 선언 상위 타입의 의존성 때문에 네임스페이스 질의가 실패한 경우가 있습니다. 네임스페이스 확인 결과는 전역 139개, `Kataner` 11개, `SFB` 4개, `StarterAssets` 3개이며 전역 집계에는 질의에 실패해 빈 이름으로 묶인 항목이 섞일 수 있습니다. 수치에는 중첩 및 컴파일러 생성 타입이 포함됩니다.

| 관찰된 타입 | 상속 | 확인한 선언 | 해석 |
| --- | --- | --- | --- |
| `SceneAnnotation` | `UnityEngine.MonoBehaviour` | `OnDrawGizmos`, `CompareTo`; `headline`, `textAsset`, `id` | 장면 주석 관련 후보. 호출 조건과 비교 기준은 미확인 |
| `SceneReloadController` | `UnityEngine.MonoBehaviour` | `Start`, `OnResetButtonClicked`, `ReloadCurrentScene`, `OnSceneReloaded`, `RequestInitConfig`; `resetButton`, `previousTerrainIndex` | 장면 수명주기와 초기 설정에 관련된 공통 구성 후보. 장면의 실제 부착 여부는 미확인 |
| `SceneReloadController+InitConfigResponse` | `System.Object` | 중첩 타입. `initialTime`, `initialDistance` 등 필드 | 초기 설정 응답에 관련된 데이터 구조 후보. JSON 처리 경로는 미확인 |
| `TankInfoLogger+Vector3Data` | `System.Object` | 중첩 타입. `x`, `y`, `z` 필드 | 좌표 표현 후보. HTTP 필드와의 직접 대응은 미확인 |
| `TerrainManager`, `TerrainTreeToggle` | `UnityEngine.MonoBehaviour` | 선언과 기반 타입 | 지형 구성 후보. 어떤 지형에 연결되는지 미확인 |
| `SFB.StandaloneFileBrowser` | `System.Object` | 선언과 기반 타입 | 파일 UI 후보. 실제 호출 관계는 미확인 |

클래스명과 멤버명은 실제 DLL에서 관찰했습니다. 확인된 관계는 상속과 중첩 선언입니다. 클래스 간 호출, 필드 타입 전체, 장면 인스턴스의 참조 관계, 차량별 상태 소유권은 미확인입니다. 대표 사례로 `SceneAnnotation`의 두 메서드에서 IL 본문의 존재를 확인했습니다. 메서드 본문을 C#으로 복원하거나 실행한 결과는 없습니다.

`ILSpy` 데스크톱 또는 `ilspycmd`는 관리 IL의 C# 디컴파일 후보입니다. 현재 세션에서 CLI와 .NET SDK 설치를 확인하지 못했습니다. 제작사 허용 범위, 동일 빌드 참조 DLL, 가능하다면 PDB 또는 공식 소스가 확보되면 일반 상태·UI 관련 선언과 참조를 추가 검증할 수 있습니다. PDB는 메타데이터 읽기의 필수 입력은 아니며 원래 소스 위치와 디버그 정보 복구에 도움이 됩니다. [ILSpy 공식 저장소](https://github.com/icsharpcode/ILSpy)
