# 어셈블리 의존성

Windows PowerShell의 `ReflectionOnlyLoadFrom`과 `GetReferencedAssemblies`로 로컬 DLL 9개를 읽었습니다. `Assembly-CSharp`가 선언한 직접 참조는 **21개이며 로컬 제공 7개, 미제공 14개**입니다.

| 제공 여부 | 직접 참조 어셈블리와 버전 |
| --- | --- |
| 제공 | `netstandard 2.1.0.0`, `Unity.InputSystem 1.6.3.0`, `UnityEngine.CoreModule`, `UnityEngine.UnityWebRequestModule`, `UnityEngine.PhysicsModule`, `UnityEngine.InputLegacyModule`, `UnityEngine.JSONSerializeModule` |
| 미제공 | `Unity.TextMeshPro`, `UnityEngine.UI 1.0.0.0`, `UnityEngine.ParticleSystemModule`, `UnityEngine.AIModule`, `UnityEngine.AudioModule`, `UnityEngine.AnimationModule`, `UnityEngine.TerrainModule`, `UnityEngine.UnityWebRequestWWWModule`, `System.Windows.Forms 2.0.0.0`, `Ookii.Dialogs 1.0.0.0`, `UnityEngine.ImageConversionModule`, `UnityEngine.IMGUIModule`, `UnityEngine.UIModule`, `UnityEngine.TextRenderingModule` |

버전을 생략한 직접 참조의 어셈블리 버전은 `0.0.0.0`입니다. 파일 호환성은 같은 배포본 기준으로 판단해야 합니다.

확인한 간접 참조는 다음과 같습니다.

- `netstandard` → 제공된 `mscorlib` 및 누락된 `System`, `System.Core`, `System.Data`, `System.Data.DataSetExtensions`, `System.Drawing`, `System.IO.Compression`, `System.IO.Compression.FileSystem`, `System.ComponentModel.Composition`, `System.Net.Http`, `System.Numerics`, `System.Runtime.Serialization`, `System.Transactions`, `System.Xml`, `System.Xml.Linq`. 모두 참조 버전 `4.0.0.0`입니다.
- `Unity.InputSystem` → 외부 `UnityEngine.XRModule`, `UnityEngine.UI`, `UnityEngine.UIModule`, `UnityEngine.Physics2DModule`, `UnityEngine.InputModule`, `UnityEngine.VRModule`, `UnityEngine.UIElementsModule` 및 제공된 `netstandard`, `CoreModule`, `PhysicsModule`, `JSONSerializeModule`.
- `UnityEngine.CoreModule` → `netstandard`, 누락된 `UnityEngine.SharedInternalsModule`. 제공된 입력·JSON·물리·웹 요청 모듈도 세 어셈블리를 직접 참조합니다.
- 제공된 `UnityEngine.dll` 자체는 다수 엔진 모듈을 참조합니다. 위 직접 참조 21개에 `UnityEngine.dll` 및 `mscorlib.dll`은 포함되지 않습니다.

```mermaid
flowchart LR
    App["Assembly-CSharp"] --> NS["netstandard"]
    App --> Input["Unity.InputSystem"]
    App --> Core["UnityEngine.CoreModule"]
    NS --> Base["mscorlib"]
    NS --> System["System 계열"]
    Input --> Core
    Input --> UI["Unity UI 및 기타 엔진 모듈"]
    Core --> Shared["UnityEngine.SharedInternalsModule"]
```

간접 목록은 제공된 직접 참조에서 읽은 한 단계의 범위입니다. 누락된 DLL에서 이어지는 전이 참조와 동적·네이티브 의존성은 미확인입니다. `ReflectionOnlyLoadFrom`에서 어셈블리 메타데이터를 여는 것과 전체 타입을 로딩하는 결과는 다릅니다. `GetTypes()`가 보고한 구체적인 해석 오류는 `UnityEngine.UI` 관련 8건과 `System.Windows.Forms` 관련 1건입니다.
