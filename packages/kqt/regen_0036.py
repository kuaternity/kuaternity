from pathlib import Path
import difflib

TREE = Path("/workspace/packages/kqt/src/qt-everywhere-opensource-src-4.8.7")
rel = "tools/qdbus/qdbuscpp2xml/qdbuscpp2xml.cpp"
live = TREE / rel
base = Path("/tmp/kqt-base-0036/qdbuscpp2cpp.cpp")
base.parent.mkdir(parents=True, exist_ok=True)
txt = live.read_text()
old = 'BinariesPath) + KQLatin1String("/kmoc"), KQStringList()'
new = 'BinariesPath) + KQLatin1String("/moc"), KQStringList()'
assert txt.count(old) == 1, txt.count(old)
base.write_text(txt.replace(old, new))

a = base.read_text(encoding="utf-8", errors="surrogateescape").splitlines(keepends=True)
b = live.read_text(encoding="utf-8", errors="surrogateescape").splitlines(keepends=True)
d = list(difflib.unified_diff(a, b, fromfile="a/" + rel, tofile="b/" + rel))
out = Path("/workspace/packages/kqt/patches/0036-qdbuscpp2xml-invoke-kmoc.patch")
out.write_text("".join(d), encoding="utf-8", errors="surrogateescape")
print(f"0036: {len(d)} lines")
print("".join(d))
