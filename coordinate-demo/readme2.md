# DDS Library — 3차원 좌표 공유와 지도 표시

**다른 PC에 이 파일 하나만 복사합니다.** Windows PowerShell에서 1~2절을 한 번 진행하면 필요한 소스, 테스트, Python 가상환경이 만들어집니다. Git이나 기존 프로젝트는 필요 없습니다. 처음 설치할 때는 인터넷 연결이 필요합니다.

| 하고 싶은 일 | 순서 |
|---|---|
| 한 PC에서 지도 먼저 보기 | 1 → 2 → 3 |
| 한 PC에서 두 창으로 좌표 전달 확인 | 1 → 2 → 4 |
| 두 PC에서 한쪽은 입력, 다른 쪽은 지도 표시 | 양쪽 모두 1 → 2, 이후 5 |
| 다음 날 다시 실행 | 설치한 폴더에서 3절 또는 5절만 실행 |

이 프로그램은 **독립 좌표 뷰어**입니다. X와 Z를 평면에 표시하고 Y는 숫자로 보여 줍니다. 현재 위치는 직접 입력합니다. 시뮬레이터 내부에 마커를 만들거나 차량을 움직이지 않습니다.

## 1. Windows PC 준비

1. 쓰기 가능한 빈 폴더에 원본 `readme2.md`를 저장합니다. GitHub에서는 **Download raw file**로 받습니다. 화면에 보이는 본문만 복사하거나 `.txt`로 저장하면 설치할 수 없습니다.
2. 탐색기에서 해당 폴더를 열고 주소창에 `powershell`을 입력한 뒤 Enter를 누릅니다. **새 창을 열 때마다 이 폴더에서 시작**합니다.
3. 아래 두 줄을 실행합니다.

```powershell
Test-Path -LiteralPath .\readme2.md
py -3.11 -c "import struct, tkinter; print(struct.calcsize('P') * 8, tkinter.TkVersion)"
```

`True`와 `64 8.6`처럼 64비트와 Tk 버전이 표시되면 2절로 넘어갑니다. Python이 없다면 아래 명령으로 설치하고 PowerShell을 다시 엽니다.

```powershell
winget install --id Python.Python.3.11 --exact --architecture x64 --scope user
```

winget을 사용할 수 없다면 [Python Windows 설치 파일](https://www.python.org/downloads/windows/)에서 Python 3.11 x64를 설치합니다. 설치 옵션에서 py 런처와 Tcl/Tk를 포함합니다.

## 2. 프로그램 생성과 설치

문서가 있는 폴더에서 아래 **코드 블록 전체**를 한 번에 실행합니다. 부록은 따로 복사하지 않습니다. 기존 `coordinate-demo` 폴더는 보호됩니다. 이전 버전을 사용 중이면 새 폴더에 이 문서만 복사해 진행합니다.

```powershell
& {
    $ErrorActionPreference = 'Stop'
    $doc = Get-Content -LiteralPath .\readme2.md -Raw -Encoding UTF8
    $blocks = [regex]::Matches($doc, '(?ms)^```python\r?\n(.*?)^```\r?$')
    if ($blocks.Count -ne 2) { throw 'Expected two Python blocks in the original readme2.md.' }
    py -3.11 -c "import struct, tkinter; assert struct.calcsize('P') == 8"
    if ($LASTEXITCODE -ne 0) { throw 'Python 3.11 x64 required.' }
    if (Test-Path .\coordinate-demo) { throw 'coordinate-demo already exists. Use a new folder.' }
    $root = New-Item -ItemType Directory -Path .\coordinate-demo
    Push-Location $root.FullName
    try {
        New-Item -ItemType Directory -Path dds,tests | Out-Null
        New-Item -ItemType File -Path .\dds\__init__.py | Out-Null
        $utf8 = [Text.UTF8Encoding]::new($false)
        [IO.File]::WriteAllText((Join-Path $root.FullName 'dds\coordinate_note.py'), $blocks[0].Groups[1].Value, $utf8)
        [IO.File]::WriteAllText((Join-Path $root.FullName 'tests\test_coordinate_note.py'), $blocks[1].Groups[1].Value, $utf8)
        Set-Content -Path requirements.txt -Value 'cyclonedds==11.1.0' -Encoding ASCII
        py -3.11 -m venv .venv
        if ($LASTEXITCODE -ne 0) { throw 'venv failed' }
        $python = '.\.venv\Scripts\python.exe'
        & $python -X utf8 -m pip install --only-binary=:all: -r requirements.txt
        if ($LASTEXITCODE -ne 0) { throw 'pip install failed' }
        & $python -B -m unittest discover -s tests -p test_coordinate_note.py -v
        if ($LASTEXITCODE -ne 0) { throw 'Tests failed' }
    } finally {
        Pop-Location
    }
}
```

설치에 성공하면 `Ran 8 tests`와 `OK`가 표시됩니다. 파일은 다음과 같이 구성됩니다.

```text
readme2.md
coordinate-demo/
  .venv/
  requirements.txt
  dds/
    __init__.py
    coordinate_note.py
  tests/
    test_coordinate_note.py
```

## 3. 지도 창에서 직접 확인

설치한 PowerShell에서 아래 한 줄을 실행합니다. 실행 정책 변경이나 가상환경 활성화가 필요 없습니다.

```powershell
.\coordinate-demo\.venv\Scripts\python.exe -B .\coordinate-demo\dds\coordinate_note.py desk2 --map
```

| 순서 | X | Y | Z | 누를 버튼 | 예상 결과 |
|---|---:|---:|---:|---|---|
| 1 | 10 | 0 | 20 | 현재 위치 표시 | 파란 원 |
| 2 | 100 | 5 | 150 | 지정 좌표 표시 | 주황색 마름모 |

두 지점이 함께 보이도록 화면 배율이 자동으로 바뀝니다. 격자 한 칸의 거리는 고정되어 있지 않습니다. X와 Z가 같으면 두 기호가 겹치므로 아래의 Y 값을 확인하세요.

두 버튼은 이 창의 표시만 변경합니다. 지도 창을 닫으면 프로그램이 종료되고 입력한 값이 사라집니다. 다음 실습 전에는 이 창을 닫습니다.

## 4. PC 한 대에서 로컬 송수신 확인

같은 폴더에서 PowerShell 창을 두 개 엽니다. 첫 창에 지도가 나타난 뒤 두 번째 창을 실행합니다.

**창 1 — 지도**

```powershell
.\coordinate-demo\.venv\Scripts\python.exe -B .\coordinate-demo\dds\coordinate_note.py desk2 --map --ip 127.0.0.1
```

**창 2 — 입력 콘솔**

```powershell
.\coordinate-demo\.venv\Scripts\python.exe -B .\coordinate-demo\dds\coordinate_note.py desk1 --ip 127.0.0.1
```

창 2에 `[desk1]` 안내가 나오면 아래 내용을 한 줄씩 입력합니다. 첫 줄의 외부 송신자와 수신자가 각각 1로 표시된 다음 두 번째 줄을 입력합니다.

```text
status
desk2 100 5 150
```

창 1에 주황색 마름모와 `X = 100, Y = 5, Z = 150`이 표시되고 창 2에 같은 참조 번호로 설정 완료가 나오면 성공입니다. 창 2에 `quit`를 입력하고 지도 창을 닫습니다.

## 5. 두 PC에서 실행

Domain 73에서 탐색은 `239.255.0.1`, 좌표와 확인 응답은 `239.255.73.1` 멀티캐스트를 우선합니다. 지정된 콘솔만 표시하며 다른 참여자도 패킷을 받을 수 있습니다.

입력 콘솔에서 `all 100 5 150`을 입력하면 같은 도메인에서 이 버전을 실행하는 다른 모든 콘솔에 좌표가 표시됩니다. 각 콘솔이 개별적으로 확인 응답을 보냅니다. `all`은 콘솔 이름으로 사용할 수 없습니다.

기본 IP를 지정하려면 각 PC의 `coordinate-demo/dds/coordinate_note.ip` 파일에 해당 PC의 IPv4 주소만 한 줄로 저장하세요. 실행할 때 지정한 `--ip`가 우선합니다.

각 PC에서 같은 문서로 설치를 마치고 같은 네트워크에 연결합니다. 4절의 로컬 창은 먼저 종료합니다. 아래 각 명령은 **readme2.md가 있는 폴더**에서 실행합니다.

### 1. 데스크톱 2 — 수신 지도

```powershell
.\coordinate-demo\.venv\Scripts\python.exe -B .\coordinate-demo\dds\coordinate_note.py desk2 --map
```

### 2. 데스크톱 1 — 입력 콘솔

```powershell
.\coordinate-demo\.venv\Scripts\python.exe -B .\coordinate-demo\dds\coordinate_note.py desk1
```

### 3. 표시 확인

데스크톱 1의 프로그램 입력창에 `status`를 입력하고 매칭된 뒤 `desk2 100 5 150`을 입력합니다. 데스크톱 2의 지도에서 지정 좌표를 확인합니다. 새 좌표가 도착하면 주황색 마커만 갱신됩니다. 설정 완료는 상대 콘솔이 좌표를 처리했다는 뜻입니다.

### 4. 양방향 텍스트 콘솔 사용

양쪽에서 모두 입력하려면 데스크톱 2의 지도 창을 닫고 아래 명령으로 입력 콘솔을 엽니다. 데스크톱 1의 콘솔은 그대로 둡니다.

```powershell
.\coordinate-demo\.venv\Scripts\python.exe -B .\coordinate-demo\dds\coordinate_note.py desk2
```

| 입력할 창 | 명령 | 동작 |
|---|---|---|
| desk1 | `desk2 100 5 150` | desk2에 좌표 표시 |
| desk2 | `show` | 방금 받은 좌표 확인 |
| desk2 | `desk1 -10 0 2.5` | 반대 방향으로 음수와 소수 전송 |
| desk1 | `show` | X = -10, Y = 0, Z = 2.5 확인 |
| 각 콘솔 | `quit` | 종료 |

## 6. 문제가 생기면

| 증상 | 확인할 내용 |
|---|---|
| 문서 또는 코드 블록을 찾지 못함 | 파일 이름, 현재 폴더, 원본 Markdown 여부를 확인합니다. |
| `coordinate-demo already exists` | 설치 완료 상태면 3절이나 5절로 이동합니다. 새 버전은 별도 폴더에 설치합니다. |
| Tk 오류 | Python 설치 관리자의 Modify에서 Tcl/Tk를 추가하고 1절을 다시 확인합니다. |
| 외부 송신자와 수신자가 0 | 두 콘솔이 동시에 실행 중인지 확인합니다. PC 간 실행에는 127.0.0.1을 쓰지 않습니다. 여러 어댑터가 있으면 `ipconfig`에서 확인한 해당 PC의 주소를 명령 끝에 `--ip` 옵션으로 지정합니다. |
| 매칭은 됐지만 확인 응답이 없음 | 이름의 대소문자와 양쪽 문서 버전을 확인합니다. 기본 Domain 73, Topic `StandaloneScreenNotes`, 타입 `ScreenNote`를 사용합니다. |
| 좌표 형식 오류 | 상대 이름 뒤에 X Y Z 순으로 숫자 세 개를 공백으로 구분합니다. 기존 두 숫자 형식과 호환되지 않습니다. |
| `show`에 값이 없음 | 해당 창이 받은 마지막 값만 보입니다. 지도 모드에서는 콘솔 입력을 받지 않습니다. |

패키지 다운로드만 실패했다면 인터넷 연결을 확인한 뒤 다음 블록으로 설치와 테스트를 재시도합니다.

```powershell
Push-Location .\coordinate-demo
try {
    .\.venv\Scripts\python.exe -X utf8 -m pip install --only-binary=:all: -r requirements.txt
    if ($LASTEXITCODE -ne 0) { throw 'pip install failed' }
    .\.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_coordinate_note.py -v
} finally {
    Pop-Location
}
```

## 부록 — 2절에서 자동으로 읽는 소스

이 아래 코드는 직접 붙여넣을 필요가 없다.

### dds/coordinate_note.py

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


def configuration(ip):
    selector = f'address="{ip}"' if ip else 'autodetermine="true"'
    return (
        '<CycloneDDS><Domain><General><Interfaces>'
        f'<NetworkInterface {selector} multicast="true" prefer_multicast="true"/>'
        '</Interfaces><AllowMulticast>true</AllowMulticast>'
        '<MulticastTimeToLive>1</MulticastTimeToLive></General><Discovery>'
        '<SPDPMulticastAddress>239.255.0.1</SPDPMulticastAddress>'
        '<DefaultMulticastAddress>239.255.73.1</DefaultMulticastAddress>'
        '</Discovery></Domain></CycloneDDS>'
    )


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
    domain = Domain(args.domain, configuration(args.ip))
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

### tests/test_coordinate_note.py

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

    def test_all_receivers_reply_individually(self):
        note = make_note("desk1", "ALL 100 5 150")
        self.assertEqual(note.viewer, "all")
        with patch("builtins.print"):
            for name in ("desk2", "desk3"):
                writer, board = Mock(), DestinationBoard()
                display(name, note, writer, board)
                self.assertEqual(board.marker, ("desk1", "100 5 150"))
                writer.write.assert_called_once_with(ScreenNote(name, "desk1", note.reference, ""))

    def test_no_self_delivery_or_empty_broadcast(self):
        writer, board = Mock(), DestinationBoard()
        display("desk1", make_note("desk1", "all 1 2 3"), writer, board)
        display("desk1", ScreenNote("desk2", "all", "ref", ""), writer, board)
        self.assertIsNone(board.marker)
        writer.write.assert_not_called()

    def test_multicast_configuration(self):
        from xml.etree import ElementTree
        from dds.coordinate_note import configuration
        for ip in (None, "127.0.0.1"):
            xml = ElementTree.fromstring(configuration(ip))
            self.assertEqual(xml.findtext(".//AllowMulticast"), "true")
            self.assertEqual(xml.find(".//NetworkInterface").get("prefer_multicast"), "true")
            self.assertEqual(xml.findtext(".//SPDPMulticastAddress"), "239.255.0.1")
            self.assertEqual(xml.findtext(".//DefaultMulticastAddress"), "239.255.73.1")
```
