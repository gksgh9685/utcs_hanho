# DDS 좌표 공유와 독립 지도 뷰어

Windows에서 이 문서 하나로 좌표 콘솔과 지도 창을 설치합니다. 콘솔에 `all 100 5 200`을 입력하면 연결된 다른 뷰어가 X=100, Y=5, Z=200을 표시합니다. X와 Z는 평면에, Y는 숫자로 표시됩니다. 시뮬레이터, HTTP 서버, 이동 제어와 연결되지 않습니다.

**처음이라면** 1–3절을 순서대로 진행합니다. **설치한 PC라면** 이 파일이 있는 폴더에서 4절부터 진행합니다.

## 1. 파일과 Python 준비

[GitHub 원본 문서](https://github.com/gksgh9685/utcs_hanho/blob/sub/readme4.md)에서 **Download raw file**로 `readme4.md`를 빈 폴더에 저장합니다. 렌더링된 본문을 복사하면 부록의 코드 구분자가 사라집니다. 저장소를 이미 받았다면 이 파일이 있는 폴더를 사용합니다.

Windows x64, Python 3.11 또는 3.12 x64, Tcl/Tk, 최초 설치 시 인터넷이 필요합니다. Python이 없다면 [Python Windows 설치 프로그램](https://www.python.org/downloads/windows/)에서 해당 버전을 설치하고 Tcl/Tk와 Python Launcher를 포함합니다. 탐색기에서 문서 폴더를 열고 주소창에 `powershell`을 입력합니다. 각 터미널은 이 폴더에서 시작합니다.

**코딩 도우미에 맡길 때** 아래 문장을 사용합니다.

> 이 폴더의 readme4.md를 읽고 독립 DDS 좌표 뷰어를 설치해 줘. 2절에서 부록의 소스와 테스트를 추출하고 새 가상환경에 의존성을 설치해 줘. 기존 설치가 있으면 덮어쓰지 말고 원본과 비교해 줘. 3절의 로컬 개별 전송과 전체 전송, 수신 확인을 검증해 줘. 현재 PC의 실제 IPv4를 확인하고 4절의 콘솔과 지도 실행 명령을 알려 줘. 다른 PC에서 확인하지 않은 항목은 구분해 줘. 커밋과 푸시는 하지 마.

## 2. 최초 설치와 테스트

아래 PowerShell 블록 전체를 한 번에 실행합니다. 별도 실행 정책 변경이나 가상환경 활성화는 필요 없습니다. 설치기는 같은 폴더에 `coordinate-demo`를 만들고 부록의 두 Python 블록을 순서대로 추출합니다. 기존 폴더가 있으면 중지합니다.

```powershell
& {
    $ErrorActionPreference = 'Stop'
    $doc = Get-Content -LiteralPath .\readme4.md -Raw -Encoding UTF8
    $blocks = [regex]::Matches($doc, '(?ms)^```python\r?\n(.*?)^```\r?$')
    if ($blocks.Count -ne 2) { throw 'Download the original readme4.md file.' }
    if (Test-Path .\coordinate-demo) { throw 'Existing coordinate-demo. Use section 4 or a fresh folder.' }
    $python = $null
    foreach ($candidate in @('py -3.11','py -3.12','python')) {
        $parts = $candidate.Split(' ')
        if (-not (Get-Command $parts[0] -ErrorAction SilentlyContinue)) { continue }
        $opts = @($parts | Select-Object -Skip 1)
        $exe = & $parts[0] @opts -c "import sys,struct,tkinter; assert sys.version_info[:2] in [(3,11),(3,12)] and struct.calcsize('P')==8; print(sys.executable)"
        if ($LASTEXITCODE -eq 0 -and $exe) { $python = $exe; break }
    }
    if (-not $python) { throw 'Install x64 Python 3.11 or 3.12 with Tcl/Tk.' }
    $root = New-Item -ItemType Directory -Path .\coordinate-demo
    Push-Location $root.FullName
    try {
        New-Item -ItemType Directory -Path dds,tests | Out-Null
        New-Item -ItemType File -Path .\dds\__init__.py | Out-Null
        $utf8 = [Text.UTF8Encoding]::new($false)
        [IO.File]::WriteAllText((Join-Path $root.FullName 'dds\coordinate_note.py'),$blocks[0].Groups[1].Value,$utf8)
        [IO.File]::WriteAllText((Join-Path $root.FullName 'tests\test_coordinate_note.py'),$blocks[1].Groups[1].Value,$utf8)
        & $python -m venv .venv
        if ($LASTEXITCODE) { throw 'venv failed' }
        & .\.venv\Scripts\python.exe -X utf8 -m pip install --only-binary=:all: cyclonedds==11.1.0
        if ($LASTEXITCODE) { throw 'pip install failed' }
        & .\.venv\Scripts\python.exe -m pip check
        if ($LASTEXITCODE) { throw 'pip check failed' }
        & .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests -v
        if ($LASTEXITCODE) { throw 'Tests failed' }
    } finally {
        Pop-Location
    }
}
```

`Ran 8 tests`와 `OK`가 표시되면 설치가 끝납니다. 설치에 실패한 경우 오류를 해결한 뒤 새 폴더에서 다시 진행합니다. 기존 설치를 재검사하려면 다음을 실행합니다.

```powershell
Push-Location .\coordinate-demo
try {
    .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests -v
} finally { Pop-Location }
```

## 3. 한 PC에서 개별 전송과 전체 전송 확인

같은 폴더에 PowerShell 창 세 개를 열고 각각 한 줄씩 실행합니다. `127.0.0.1`은 한 PC 안에서만 사용합니다. 이 실험은 별도 도메인 74를 사용합니다.

```powershell
.\coordinate-demo\.venv\Scripts\python.exe -B -X utf8 .\coordinate-demo\dds\coordinate_note.py desk1 --domain 74 --ip 127.0.0.1
```

```powershell
.\coordinate-demo\.venv\Scripts\python.exe -B -X utf8 .\coordinate-demo\dds\coordinate_note.py desk2 --domain 74 --ip 127.0.0.1
```

```powershell
.\coordinate-demo\.venv\Scripts\python.exe -B -X utf8 .\coordinate-demo\dds\coordinate_note.py desk3 --domain 74 --ip 127.0.0.1
```

| 입력 위치 | 프로그램에 입력할 내용 | 확인할 결과 |
|---|---|---|
| desk1 | `status` | 탐색 후 외부 송신자 2 / 외부 수신자 2 |
| desk1 | `desk2 10 0 20` | desk2만 좌표 표시, desk1에서 desk2 응답 확인 |
| desk3 | `show` | 아직 지정 좌표 없음 |
| desk1 | `all 100 5 200` | desk2와 desk3에 표시, desk1에 이름이 다른 응답 두 건 |
| desk2 | `desk1 -10 0 2.5` | desk1에 음수와 소수 표시 |
| 각 창 | `quit` | 해당 프로그램 종료 |

확인 응답의 대괄호 안 번호는 원본 메시지의 reference 앞 8자리입니다. 화면의 “목적지 설정 완료”는 상대 뷰어가 좌표를 메모리에 저장했다는 뜻입니다. 응답이 없는 PC까지 수신했다고 가정하지 마세요.

## 4. 여러 PC에서 실행

모든 PC에 같은 버전을 설치합니다. PC별로 다른 이름을 쓰고, 같은 로컬 네트워크에서 각 PC의 `ipconfig`를 확인합니다. 아래 첫 블록을 각 창에서 실행합니다. 활성 Wi-Fi 또는 이더넷의 **자기 IPv4**를 입력합니다. IP가 바뀌면 다시 입력합니다.

```powershell
ipconfig
$localIP = Read-Host 'Local IPv4'
$env:CYCLONEDDS_URI = $null
```

**desk1에서 콘솔을 실행합니다.**

```powershell
.\coordinate-demo\.venv\Scripts\python.exe -B -X utf8 .\coordinate-demo\dds\coordinate_note.py desk1 --ip $localIP
```

**desk2에서 지도를 실행합니다.** 추가 PC는 `desk2`를 `desk3` 등으로 바꿉니다.

```powershell
.\coordinate-demo\.venv\Scripts\python.exe -B -X utf8 .\coordinate-demo\dds\coordinate_note.py desk2 --map --ip $localIP
```

desk1에서 `status`로 연결을 확인하고 `desk2 10 0 20` 또는 `all 100 5 200`을 입력합니다. 지도에서 X, Y, Z에 각각 0을 넣고 **현재 위치 표시**를 누르면 파란 점과 수신한 주황색 마름모를 비교할 수 있습니다. 축척은 자동으로 변합니다. 다음 메시지가 도착하면 주황색 표시가 갱신됩니다.

지도 창은 입력 명령을 받지 않습니다. 창을 닫고 같은 명령에서 `--map`을 빼면 양방향 콘솔이 됩니다. `show`는 마지막 수신값을 표시합니다. 종료할 때 기록은 사라집니다.

## 5. 통신 규칙과 문제 해결

- 기본 Domain 73, Topic `StandaloneScreenNotes`, `AllowMulticast=spdp`. 참여자 탐색에 멀티캐스트를 사용하고 데이터는 유니캐스트로 전달합니다. `all`은 뷰어의 수신 필터가 인식하는 예약어입니다.
- `ScreenNote` 필드 순서는 author(문자열 키), viewer(문자열 키), reference(문자열), text(문자열)입니다. text는 공백으로 구분한 X Y Z이며 빈 문자열은 개별 확인 응답입니다. 같은 이름의 송신자가 보낸 메시지는 무시합니다.
- `status`는 자신의 엔드포인트를 제외한 매칭 개수입니다. 같은 PC의 다른 프로세스도 포함됩니다. 개별 이름 필터에는 접근 권한을 제한하는 기능이 없습니다. 합성 좌표만 사용합니다.

| 증상 | 확인 방법 |
|---|---|
| 경로 오류 | `Get-Location`과 `Test-Path .\coordinate-demo\.venv\Scripts\python.exe`로 문서 폴더인지 확인 |
| 인터페이스 오류 | 현재 PC의 활성 IPv4를 다시 확인. 인자 없이 자동 선택하려면 `--ip $localIP` 전체를 생략 |
| 매칭 0 | 양쪽 도메인과 토픽, 활성 네트워크, 멀티캐스트 지원 여부 확인. 먼저 3절로 분리 검사 |
| 개별만 수신 | 모든 PC가 이 버전인지, 대소문자와 이름이 정확한지 확인. 이전 `send X Z` 형식은 지원하지 않음 |
| 지도에서 점이 겹침 | X와 Z가 다른 현재 위치를 입력. Y는 화면의 숫자에만 반영 |

## 부록 A. 좌표 뷰어 소스

```python
"""Share X Y Z text notes between standalone display consoles."""

import argparse
from dataclasses import dataclass
from ipaddress import IPv4Address
from math import isfinite
from pathlib import Path
from threading import Lock, Thread
from uuid import uuid4

from cyclonedds.domain import Domain, DomainParticipant
from cyclonedds.idl import IdlStruct
from cyclonedds.idl.annotations import key
from cyclonedds.pub import DataWriter
from cyclonedds.sub import DataReader
from cyclonedds.topic import Topic


ALL_VIEWERS = "all"


@dataclass
class ScreenNote(IdlStruct):
    author: str
    key("author")
    viewer: str
    key("viewer")
    reference: str
    text: str


def coordinates(text):
    x, y, z = text.split()
    if not all(isfinite(float(v)) for v in (x, y, z)):
        raise ValueError
    return x, y, z


def make_note(author, line):
    viewer, text = line.split(maxsplit=1)
    if viewer.casefold() == ALL_VIEWERS:
        viewer = ALL_VIEWERS
    if viewer == author:
        raise ValueError
    return ScreenNote(author, viewer, uuid4().hex, " ".join(coordinates(text)))


def format_point(text):
    x, y, z = coordinates(text)
    return f"X = {x}, Y = {y}, Z = {z}"


class DestinationBoard:
    def __init__(self):
        self.lock = Lock()
        self.marker = None
        self.current = "지정된 목적지가 없습니다."

    def show(self):
        with self.lock:
            print(self.current, flush=True)

    def set_note(self, note):
        with self.lock:
            self.current = f"[{note.reference[:8]}] 현재 목적지  {format_point(note.text)}  (요청: {note.author})"
            self.marker = (note.author, note.text)
            print(self.current, flush=True)


def display(name, note, writer, board):
    if note.author == name or note.viewer not in (name, ALL_VIEWERS):
        return
    if note.viewer == ALL_VIEWERS and not note.text:
        return
    tag = note.reference[:8]
    if not note.text:
        print(f"[{tag}] {note.author} 콘솔에 목적지 설정 완료", flush=True)
        return
    try:
        board.set_note(note)
    except ValueError:
        print(f"[{tag}] 좌표 형식이 잘못되어 무시했습니다.", flush=True)
        return
    writer.write(ScreenNote(name, note.author, note.reference, ""))


def listen(name, reader, writer, board):
    for note in reader.take_iter():
        if isinstance(note, ScreenNote):
            display(name, note, writer, board)


def connection_status(reader, writer):
    # A console's own reader and writer also match each other.
    incoming = sum(
        handle != writer.instance_handle for handle in reader.get_matched_publications()
    )
    outgoing = sum(
        handle != reader.instance_handle for handle in writer.get_matched_subscriptions()
    )
    return f"외부 송신자 {incoming} / 외부 수신자 {outgoing}"


def project(points):
    """Fit an X/Z square to both marks, leaving a margin around the edges."""
    xs = [p[0] for p in points] or [0]
    zs = [p[2] for p in points] or [0]
    cx = min(xs)/2 + max(xs)/2
    cz = min(zs)/2 + max(zs)/2
    radius = max(10, max(xs)/2 - min(xs)/2, max(zs)/2 - min(zs)/2)
    return [(300 + 215*((x-cx)/radius), 260 - 215*((z-cz)/radius)) for x, _, z in points]


def show_map(board, name):
    import tkinter as tk
    from tkinter import ttk

    root = tk.Tk()
    root.title(f"{name} | 좌표 비교")
    root.resizable(False, False)
    canvas = tk.Canvas(root, width=600, height=520, bg="#f3f8fa", highlightthickness=0)
    canvas.pack()
    for n in range(40, 481, 40):
        canvas.create_line(40, n, 560, n, fill="#dbe7ee")
    for n in range(60, 541, 40):
        canvas.create_line(n, 25, n, 495, fill="#dbe7ee")
    canvas.create_text(36, 18, text="Z ↑")
    canvas.create_text(575, 498, text="X →")
    canvas.create_text(300, 505, text="X–Z 평면  ·  자동 확대/축소", fill="#465a69")
    colors = ("#036791", "#b4480a")
    labels = []
    for color in colors:
        label = ttk.Label(root, foreground=color, wraplength=560, padding=5)
        label.pack(anchor="w", padx=16)
        labels.append(label)
    form = ttk.Frame(root, padding=12)
    form.pack()
    fields = []
    for axis in "XYZ":
        ttk.Label(form, text=axis).pack(side="left")
        field = ttk.Entry(form, width=10)
        field.pack(side="left", padx=5)
        fields.append(field)
    warning = ttk.Label(root, foreground="#a13421")
    warning.pack()
    marks = [None, None]

    def redraw():
        canvas.delete("mark")
        points = [tuple(map(float, coordinates(m[1]))) for m in marks if m]
        positions = iter(project(points))
        for index, mark in enumerate(marks):
            title = ("● 현재 위치 (직접 입력)", "◇ 지정 좌표")[index]
            if not mark:
                labels[index].configure(text=title + "   —")
                continue
            x, z = next(positions)
            labels[index].configure(text=f"{title}   {format_point(mark[1])}   {mark[0]}")
            if index == 0:
                canvas.create_oval(x-7, z-7, x+7, z+7, fill=colors[0], outline="", tags="mark")
            else:
                canvas.create_polygon(x,z-14,x+14,z,x,z+14,x-14,z, fill="",
                                      outline=colors[1], width=3, tags="mark")

    def apply(index):
        try:
            point = " ".join(coordinates(" ".join(f.get().strip() for f in fields)))
            if any(len(f.get().split()) != 1 for f in fields):
                raise ValueError
        except ValueError:
            warning.configure(text="X, Y, Z 각 칸에 숫자를 하나씩 입력하세요.")
            return
        warning.configure(text="")
        marks[index] = ("", point)
        redraw()

    previous = None

    def refresh():
        nonlocal previous
        with board.lock:
            marker = board.marker
        if marker is not previous:
            previous = marker
            marks[1] = marker
            redraw()
        root.after(150, refresh)

    ttk.Button(form, text="현재 위치 표시", command=lambda: apply(0)).pack(side="left", padx=4)
    ttk.Button(form, text="지정 좌표 표시", command=lambda: apply(1)).pack(side="left")
    redraw()
    refresh()
    root.mainloop()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name")
    config = Path(__file__).with_suffix(".ip")
    parser.add_argument("--ip", type=IPv4Address, default=config.read_text("ascii").strip() if config.exists() else None)
    parser.add_argument("--domain", type=int, default=73)
    parser.add_argument("--map", action="store_true", help="Open a local coordinate viewer")
    args = parser.parse_args()
    if args.name.casefold() == ALL_VIEWERS:
        parser.error("all은 전체 표시용 예약어입니다.")
    if not args.name or any(c.isspace() for c in args.name):
        parser.error("Use a single word for the console name")
    interface = f'<Interfaces><NetworkInterface address="{args.ip}"/></Interfaces>' if args.ip else ""
    domain = Domain(args.domain, f"<CycloneDDS><Domain><General>{interface}"
                    "<AllowMulticast>spdp</AllowMulticast></General></Domain></CycloneDDS>")
    participant = DomainParticipant(domain.domain_id)
    topic = Topic(participant, "StandaloneScreenNotes", ScreenNote)
    reader = DataReader(participant, topic)
    writer = DataWriter(participant, topic)
    board = DestinationBoard()
    Thread(target=listen, args=(args.name, reader, writer, board), daemon=True).start()
    if args.map:
        show_map(board, args.name)
        return
    print(f"[{args.name}] 목적지 표시 전용 | 상대이름 X Y Z 또는 all X Y Z 입력 | 연결: status | 조회: show | 종료: quit", flush=True)
    try:
        while True:
            line = input().strip()
            if line == "quit":
                break
            if line == "show":
                board.show()
                continue
            if line == "status":
                print(f"[{args.name}] domain={args.domain} ip={args.ip or 'auto'} "
                      f"topic={topic.name} type={topic.typename}", flush=True)
                print(connection_status(reader, writer), flush=True)
                continue
            try:
                note = make_note(args.name, line)
            except ValueError:
                print("상대 콘솔 이름과 X Y Z 숫자 세 개를 입력하세요. 예: desk2 100 5 150 또는 all 100 5 150")
                continue
            print(f"[{note.reference[:8]}] {note.viewer}에 전송 요청  {format_point(note.text)}", flush=True)
            writer.write(note)
    except (KeyboardInterrupt, EOFError):
        pass


if __name__ == "__main__":
    main()
```

## 부록 B. 독립 테스트

```python
import unittest
from unittest.mock import Mock, patch

from dds.coordinate_note import DestinationBoard, ScreenNote, display, make_note, project


class NoteTest(unittest.TestCase):
    def test_map_orientation(self):
        (a, b), (x, z) = project([(-20, 0, -5), (20, 1, 5)])
        self.assertLess(a, x)
        self.assertGreater(b, z)
        self.assertAlmostEqual((x-a)/(b-z), 4)

    def test_same_horizontal_position(self):
        self.assertEqual(project([(7, 5, 9), (7, 8, 9)]), [(300, 260)] * 2)

    def test_recipient_and_confirmation(self):
        note = make_note("desk", "laptop -1.5   3.25 20")
        note = ScreenNote.deserialize(note.serialize())
        self.assertEqual(note.text, "-1.5 3.25 20")
        writer = Mock()
        board = DestinationBoard()
        with patch("builtins.print") as output:
            display("other", note, writer, board)
            output.assert_not_called()
            writer.write.assert_not_called()
            display("laptop", note, writer, board)
            self.assertEqual(board.marker, ("desk", "-1.5 3.25 20"))
            board.show()
            self.assertIn("X = -1.5, Y = 3.25, Z = 20", output.call_args.args[0])
            ack = writer.write.call_args.args[0]
            self.assertEqual(ack.reference, note.reference)
            display("desk", ack, writer, board)
            self.assertIn("목적지 설정 완료", output.call_args.args[0])
            writer.write.assert_called_once()

    def test_invalid_received_text_is_not_confirmed(self):
        board = DestinationBoard()
        writer = Mock()
        before = board.current
        with patch("builtins.print"):
            for text in ("1 2", "X = 1, Y = 2, Z = 3", "1 nan 3"):
                display("desk1", ScreenNote("desk2", "desk1", "id", text), writer, board)
        self.assertEqual(board.current, before)
        writer.write.assert_not_called()

    def test_invalid_notes(self):
        for line in ("a 1 2 3", "b nan 0 1", "b 1 inf 2", "b 2 3", "b x y z", "b 1 2 3 4"):
            with self.assertRaises(ValueError):
                make_note("a", line)

    def test_all_viewers_except_sender(self):
        note = make_note("desk2", "all 100 5 200")
        note = ScreenNote.deserialize(note.serialize())
        self.assertEqual(note.viewer, "all")
        with patch("builtins.print"):
            for name in ("desk1", "desk2", "desk3"):
                board, writer = DestinationBoard(), Mock()
                display(name, note, writer, board)
                if name == "desk2":
                    self.assertIsNone(board.marker)
                    writer.write.assert_not_called()
                else:
                    self.assertEqual(board.marker, ("desk2", "100 5 200"))
                    writer.write.assert_called_once_with(
                        ScreenNote(name, "desk2", note.reference, "")
                    )

    def test_empty_broadcast_is_silent(self):
        writer = Mock()
        with patch("builtins.print") as output:
            display("desk1", ScreenNote("desk2", "all", "id", ""), writer, DestinationBoard())
            output.assert_not_called()
            writer.write.assert_not_called()

    def test_all_case_and_invalid_coordinates(self):
        self.assertEqual(make_note("desk2", "ALL 0 1 2").viewer, "all")
        with self.assertRaises(ValueError):
            make_note("desk2", "all 1 nan 2")
```
