#!/usr/bin/env python3
"""Fix the hand-written moc blob of KQDBusAdaptorConnector (kqt, QDBus module).

Upstream Qt 4.8.7 keeps a *hand-edited* QMetaObject string table at the bottom
of src/dbus/qdbusabstractadaptor.cpp:

    static const char kqt_meta_stringdata_QDBusAdaptorConnector[] = {
        "QDBusAdaptorConnector\\0\\0obj,metaobject,sid,args\\0"
        "relaySignal(QObject*,const QMetaObject*,int,QVariantList)\\0\\0relaySlot()\\0"
        "polish()\\0"
    };

rename_kqt.py cannot touch it: the literals are concatenated blobs (several C
strings in one literal), so rename_string_literal() deliberately leaves them
verbatim.  But the *call sites* in qdbusintegrator.cpp use the SIGNAL()/SLOT()
macros, i.e. macro stringification of bare identifiers, and those ARE renamed:

    connect(connector, SIGNAL(relaySignal(KQObject*,const KQMetaObject*,int,KQVariantList)),
            this, SLOT(relaySignal(KQObject*,const KQMetaObject*,int,KQVariantList)));

So the blob keeps spelling "QObject*,const QMetaObject*,int,QVariantList" while
the runtime lookup asks for "KQObject*,const KQMetaObject*,int,KQVariantList".
QObject::connect() then reports
    Object::connect: No such signal QDBusAdaptorConnector::relaySignal(...)
and - more importantly - the adaptor signal relay is never connected, so
QDBusConnection with ExportScriptableSignals/ExportNonScriptableSignals stops
exporting signals.

Fix: rename the blob's C++ spellings to the KQ* fork names and recompute every
byte offset in kqt_meta_data_QDBusAdaptorConnector[] (a plain byte offset table
into the blob, exactly like errorMessages_indices in qdbuserror.cpp).

Run inside kuaternity-dev:
    python3 dev-fix-adaptormoc.py [tree]
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

DEFAULT_TREE = Path("/workspace/packages/kqt/src/qt-everywhere-opensource-src-4.8.7")
REL = "src/dbus/qdbusabstractadaptor.cpp"

# New (fork-spelled) string blob, written as the list of C strings it encodes
# in order.  The first literal holds className + 2 NUL bytes + the parameter
# name list, the second the signal signature + 2 NUL bytes + relaySlot(), the
# third polish().
NEW_BLOB_LITERALS = [
    "KQDBusAdaptorConnector\\0\\0obj,metaobject,sid,args\\0",
    "relaySignal(KQObject*,const KQMetaObject*,int,KQVariantList)\\0\\0relaySlot()\\0",
    "polish()\\0",
]


def blob_layout(literals: list[str]) -> list[tuple[int, str]]:
    """[(offset, string)] for every NUL-terminated C string in the blob."""
    out: list[tuple[int, str]] = []
    off = 0
    for lit in literals:
        i = 0
        while i < len(lit):
            j = lit.find("\\0", i)
            if j < 0:
                j = len(lit)
            piece = lit[i:j]
            out.append((off, piece))
            off += len(piece) + 1
            i = j + 2
    return out


def main() -> int:
    tree = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_TREE
    p = tree / REL
    s = p.read_text()

    m = re.search(
        r"static const char kqt_meta_stringdata_\w+\[\] = \{\n(.*?)\n\};\n",
        s, re.S)
    if not m:
        print("ERROR: moc string blob not found", file=sys.stderr)
        return 2
    old_blob = m.group(1)

    layout = blob_layout(NEW_BLOB_LITERALS)
    strings = {txt: off for off, txt in layout}
    # NOTE: "" appears more than once (every \0\0 pair in the blob); the
    # type/tag fields point to the *first* one, the empty string hidden in the
    # class-name's double NUL.  Take it by position, not by dict lookup.
    class_off, params_off = strings["KQDBusAdaptorConnector"], strings["obj,metaobject,sid,args"]
    empty_off = layout[1][0]
    sig_off = strings["relaySignal(KQObject*,const KQMetaObject*,int,KQVariantList)"]
    slot_off = strings["relaySlot()"]
    polish_off = strings["polish()"]

    new_blob = "".join('    "%s"\n' % lit for lit in NEW_BLOB_LITERALS).rstrip("\n")
    s = s.replace(old_blob, new_blob, 1)

    # data table: signature, parameters, type, tag, flags for slots then signals
    old_data = """ // slots: signature, parameters, type, tag, flags
     106,   22,   22,   22, 0x0a,
     118,   22,   22,   22, 0x0a,

 // signals: signature, parameters, type, tag, flags
      47,   23,   22,   22, 0x05,
"""
    new_data = (
        " // slots: signature, parameters, type, tag, flags\n"
        "     %3d,  %3d,  %3d,  %3d, 0x0a,\n"     # relaySlot()
        "     %3d,  %3d,  %3d,  %3d, 0x0a,\n"     # polish()
        "\n"
        " // signals: signature, parameters, type, tag, flags\n"
        "     %3d,  %3d,  %3d,  %3d, 0x05,\n"
    ) % (
        slot_off, params_off, empty_off, empty_off,
        polish_off, params_off, empty_off, empty_off,
        sig_off, params_off, empty_off, empty_off,
    )
    if s.count(old_data) != 1:
        print("ERROR: data table not found (or already rewritten)", file=sys.stderr)
        return 2
    s = s.replace(old_data, new_data, 1)

    # sanity: the offsets must describe the blob we just wrote
    check = blob_layout(NEW_BLOB_LITERALS)
    assert check[0] == (0, "KQDBusAdaptorConnector"), check[:2]
    assert strings["relaySlot()"] > strings["relaySignal(KQObject*,const KQMetaObject*,int,KQVariantList)"]
    assert all(a[0] + len(a[1]) + 1 <= b[0] for a, b in zip(check, check[1:]))
    p.write_text(s)
    print("patched", p)
    print("  classname   @", class_off)
    print("  params      @", params_off)
    print("  signature   @", sig_off)
    print("  relaySlot() @", slot_off)
    print("  polish()    @", polish_off)
    print("  blob size   =", check[-1][0] + len(check[-1][1]) + 1)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())