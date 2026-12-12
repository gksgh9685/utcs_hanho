# Unity 장면 구조

직렬화 포맷 22의 메타데이터를 Python 표준 라이브러리로 읽고 각 객체의 타입 인덱스와 바이트 범위를 확인했습니다. 두 파일에 인라인 TypeTree가 없습니다. 아래 수치는 직렬화 레코드 수이며 실행 중 활성 인스턴스 수는 미검증입니다. [Unity Class ID 표](https://docs.unity3d.com/cn/2022.1/Manual/ClassIDReference.html)

| 파일 | 타입 레코드 | 객체 레코드 | 스크립트 식별자 레코드 |
| --- | ---: | ---: | ---: |
| level0 | 75 | 10325 | 56 |
| globalgamemanagers | 18 | 18 | 0 |

| level0 Class ID | Unity 타입 | 개수 |
| ---: | --- | ---: |
| 1 | GameObject | 2614 |
| 4 | Transform | 2079 |
| 224 | RectTransform | 535 |
| 114 | MonoBehaviour | 698 |
| 23 | MeshRenderer | 1938 |
| 33 | MeshFilter | 1938 |
| 54 | Rigidbody | 4 |
| 20 | Camera | 18 |
| 218 | Terrain | 7 |
| 223 | Canvas | 3 |

기타 ID와 개수는 64(22), 65(6), 81(5), 95(4), 104(1), 108(1), 154(7), 157(1), 196(1), 222(443)입니다. `globalgamemanagers`에서는 각각 한 레코드인 TimeManager(5), TagManager(78), GraphicsSettings(30), QualitySettings(47), PlayerSettings(129), RuntimeInitializeOnLoadManager(300) 등의 전역 카테고리를 확인했습니다.

| 직렬화 파일 | 확인된 외부 파일 참조 |
| --- | --- |
| level0 | `globalgamemanagers.assets`, `sharedassets0.assets`, `Library/unity default resources` |
| globalgamemanagers | 위 세 항목 및 `Resources/unity_builtin_extra`, `resources.assets` |

태그별 차량 구분, 루트 오브젝트 이름과 계층, 컴포넌트 소유권은 확정하지 못했습니다. Rigidbody 4개 자체로 차량 수를 결정할 수 없습니다. API의 두 상태 그룹은 외부 계약의 근거이며, 두 차량이 별도 시뮬레이션 인스턴스인지 또는 같은 장면에서 공통 시간·물리·관리 상태를 공유하는지는 별도 확인이 필요합니다.

추가 장면 검증에는 버전 호환 직렬화 도구인 UnityDataTools와 동일 빌드 에셋이 필요합니다. 허용된 범위에서 GameObject의 컴포넌트 포인터, Transform의 부모, MonoBehaviour의 스크립트 포인터 및 MonoScript의 타입을 연결해야 합니다. TypeTree가 생략된 레코드는 버전과 클래스 스키마에 따라 해석 가능 범위가 달라집니다. [UnityDataTools 직렬화 파일 문서](https://github.com/Unity-Technologies/UnityDataTools/blob/main/Documentation/command-serialized-file.md)
