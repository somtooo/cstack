"""Disposable app profiles and synthetic fixtures. No personal profile is copied."""
import json
from pathlib import Path
import struct
import zlib


def png(path, alternate=False):
    width, height = 960, 640
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    a, b = ((35, 120, 210), (235, 90, 60)) if not alternate else ((40, 170, 90), (230, 190, 35))
    pixels = bytearray()
    for y in range(height):
        pixels.append(0)
        for x in range(width):
            pixels.extend(a if ((x // 80) + (y // 80)) % 2 == 0 else b)
    path.write_bytes(b"\x89PNG\r\n\x1a\n"
                     + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(bytes(pixels)))
                     + chunk(b"IEND", b""))


def fixtures(work):
    work = Path(work)
    work.mkdir(parents=True, exist_ok=True)
    (work / "notes.txt").write_text("Private application test\nSecond line for Find\n", encoding="utf-8")
    (work / "hello.py").write_text('print("private test fixture")\n', encoding="utf-8")
    (work / "test.html").write_text("""<!doctype html><meta charset="utf-8">
<title>Private keyboard test</title>
<style>body{font:20px sans-serif;padding:30px}textarea{font:22px monospace;width:90%;height:180px}pre{white-space:pre-wrap}</style>
<h1>Private keyboard test</h1><label for="test">Test text</label><p>
<textarea id="test" autofocus placeholder="Type here"></textarea></p>
<button id="clear" onclick="test.value='';update()">Clear test text</button>
<pre id="status">Ready</pre><script>
const test=document.getElementById('test'),status=document.getElementById('status');
function update(){status.textContent='Value: '+JSON.stringify(test.value)+'\\nCharacters: '+test.value.length}
test.addEventListener('input',update);
</script>""", encoding="utf-8")
    png(work / "image-a.png")
    png(work / "image-b.png", True)


def prepare_app(kind, argv, runtime, work):
    runtime, work = Path(runtime), Path(work)
    profile = runtime / "profile"
    profile.mkdir(mode=0o700, exist_ok=True)
    substitutions = {"{runtime}": str(runtime), "{profile}": str(profile),
                     "{home}": str(runtime / "home"), "{work}": str(work)}
    command = []
    for argument in argv:
        for key, value in substitutions.items():
            argument = argument.replace(key, value)
        command.append(argument)
    if any(arg.split("=", 1)[0] in ("--no-sandbox", "--disable-setuid-sandbox") for arg in command):
        raise ValueError("test applications keep their sandbox enabled, including custom argv")
    extra = {}
    if kind == "zed":
        config = profile / "config"
        config.mkdir(exist_ok=True)
        (config / "settings.json").write_text(json.dumps({
            "session": {"trust_all_worktrees": True}, "auto_update": False,
            "telemetry": {"diagnostics": False, "metrics": False},
        }) + "\n")
    elif kind == "chrome":
        pass
    elif kind == "libreoffice":
        extra.update(SAL_USE_VCLPLUGIN="gtk3", GDK_BACKEND="wayland")
    return command, extra
