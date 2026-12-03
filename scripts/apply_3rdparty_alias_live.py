#!/usr/bin/env python3
"""Apply the generated 3rdparty compatibility aliases to the live compat header."""
from pathlib import Path

p = Path("/workspace/packages/kqt/src/qt-everywhere-opensource-src-4.8.7/compat/include/kqt_3rdparty_compat.h")
s = p.read_text()
old = "#ifndef qTan\n#define qTan kqTan\n#endif\n#endif\n"
assert s.count(old) == 1, s.count(old)
aliases = """#ifndef QString
#define QString KQString
#endif
#ifndef QStringList
#define QStringList KQStringList
#endif
#ifndef QLatin1String
#define QLatin1String KQLatin1String
#endif
#ifndef QLatin1Char
#define QLatin1Char KQLatin1Char
#endif
#ifndef QByteArray
#define QByteArray KQByteArray
#endif
#ifndef QVector
#define QVector KQVector
#endif
#ifndef QDir
#define QDir KQDir
#endif
#ifndef QFile
#define QFile KQFile
#endif
#ifndef QFileInfo
#define QFileInfo KQFileInfo
#endif
#ifndef QIODevice
#define QIODevice KQIODevice
#endif
#ifndef QDateTime
#define QDateTime KQDateTime
#endif
#ifndef QTime
#define QTime KQTime
#endif
#ifndef QCryptographicHash
#define QCryptographicHash KQCryptographicHash
#endif
namespace KQt {}
namespace Qt = KQt;
"""
p.write_text(s.replace(old, "#ifndef qTan\n#define qTan kqTan\n#endif\n" + aliases + "#endif\n"))
print("updated", p)
