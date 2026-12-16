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
