#!/usr/bin/env python3
"""Deterministic post-rename patch generator for tools/qdbus/qdbusxml2cpp.

scripts/rename_kqt.py deliberately does not rewrite identifiers inside C++
string literals.  qdbusxml2cpp.cpp emits most of its C++ output through such
literals, so a separate, auditable pass is required.  Every replacement below
is guarded by an exact expected count: if upstream changes, this script fails
loudly instead of silently producing half-renamed generated code.

D-Bus interface names, annotation keys and method names are NEVER touched.
"""
import sys
from pathlib import Path

# (old, new, expected occurrences)
REPLACEMENTS = [
    # --- forward declarations (emitted into adaptor headers) ----------------
    ('    "class QByteArray;\\n"\n'
     '    "template<class T> class QList;\\n"\n'
     '    "template<class Key, class Value> class QMap;\\n"\n'
     '    "class QString;\\n"\n'
     '    "class QStringList;\\n"\n'
     '    "class QVariant;\\n";',
     '    "class KQByteArray;\\n"\n'
     '    "template<class T> class KQList;\\n"\n'
     '    "template<class Key, class Value> class KQMap;\\n"\n'
     '    "class KQString;\\n"\n'
     '    "class KQStringList;\\n"\n'
     '    "class KQVariant;\\n";', 1),

    # KQVariant::typeToName() now returns "KQString"/"KQVariant"/... .
    ("    if (!arg.startsWith('Q'))", '    if (!arg.startsWith("KQ"))', 1),

    # --- shared class/macros -------------------------------------------------
    ('"class " << className << ": public QDBusAbstractInterface" << endl',
     '"class " << className << ": public KQDBusAbstractInterface" << endl', 1),
    ('"class " << className << ": public QDBusAbstractAdaptor" << endl',
     '"class " << className << ": public KQDBusAbstractAdaptor" << endl', 1),
    ('"    Q_OBJECT" << endl', '"    KQ_OBJECT" << endl', 2),
    ('"    Q_PROPERTY(" << type << " " << property.name',
     '"    KQ_PROPERTY(" << type << " " << property.name', 2),
    ('"public Q_SLOTS: // METHODS" << endl',
     '"public KQ_SLOTS: // METHODS" << endl', 2),
    ('"Q_SIGNALS: // SIGNALS" << endl',
     '"KQ_SIGNALS: // SIGNALS" << endl', 2),
    ('"Q_NOREPLY void "', '"KQ_NOREPLY void "', 2),

    # --- proxy ---------------------------------------------------------------
    ('"(const QString &service, const QString &path, const QDBusConnection &connection, QObject *parent = 0);"',
     '"(const KQString &service, const KQString &path, const KQDBusConnection &connection, KQObject *parent = 0);"', 1),
    ('"(const QString &service, const QString &path, const QDBusConnection &connection, QObject *parent)"',
     '"(const KQString &service, const KQString &path, const KQDBusConnection &connection, KQObject *parent)"', 1),
    ('"    : QDBusAbstractInterface(service, path, staticInterfaceName(), connection, parent)"',
     '"    : KQDBusAbstractInterface(service, path, staticInterfaceName(), connection, parent)"', 1),
    ('"\\", QVariant::fromValue(value)); }" << endl',
     '"\\", KQVariant::fromValue(value)); }" << endl', 1),
    ('"QDBusPendingReply<"', '"KQDBusPendingReply<"', 1),
    ('"        QList<QVariant> argumentList;" << endl',
     '"        KQList<KQVariant> argumentList;" << endl', 2),
    ('" << QVariant::fromValue("', '" << KQVariant::fromValue("', 2),
    ('"        callWithArgumentList(QDBus::NoBlock, "',
     '"        callWithArgumentList(KQDBus::NoBlock, "', 1),
    ('"        return asyncCallWithArgumentList(QLatin1String(\\""',
     '"        return asyncCallWithArgumentList(KQLatin1String(\\""', 1),
    # the two callWithArgumentList() emitters (no-reply + blocking reply)
    ('"        callWithArgumentList(KQDBus::NoBlock, "\n'
     '                   <<  "QLatin1String(\\"" << method.name << "\\"), argumentList);" << endl;',
     '"        callWithArgumentList(KQDBus::NoBlock, "\n'
     '                   <<  "KQLatin1String(\\"" << method.name << "\\"), argumentList);" << endl;', 1),
    ('"        KQDBusMessage reply = callWithArgumentList(KQDBus::Block, "\n'
     '                   <<  "QLatin1String(\\"" << method.name << "\\"), argumentList);" << endl;',
     '"        KQDBusMessage reply = callWithArgumentList(KQDBus::Block, "\n'
     '                   <<  "KQLatin1String(\\"" << method.name << "\\"), argumentList);" << endl;', 1),
    ('"QDBusReply<"', '"KQDBusReply<"', 1),
    ('"        QDBusMessage reply = callWithArgumentList(QDBus::Block, "',
     '"        KQDBusMessage reply = callWithArgumentList(KQDBus::Block, "', 1),
    ('"        if (reply.type() == QDBusMessage::ReplyMessage && reply.arguments().count() == "',
     '"        if (reply.type() == KQDBusMessage::ReplyMessage && reply.arguments().count() == "', 1),

    # --- adaptor -------------------------------------------------------------
    ('"    Q_CLASSINFO(\\"D-Bus Interface\\", \\""',
     '"    KQ_CLASSINFO(\\"D-Bus Interface\\", \\""', 1),
    ('"    Q_CLASSINFO(\\"D-Bus Introspection\\", \\"\\""',
     '"    KQ_CLASSINFO(\\"D-Bus Introspection\\", \\"\\""', 1),
    ('"    { return static_cast<" << parent << " *>(QObject::parent()); }" << endl',
     '"    { return static_cast<" << parent << " *>(KQObject::parent()); }" << endl', 1),
    ('"    : QDBusAbstractAdaptor(parent)" << endl',
     '"    : KQDBusAbstractAdaptor(parent)" << endl', 1),
    ('"    parent()->setProperty(\\"" << property.name << "\\", QVariant::fromValue(value";',
     '"    parent()->setProperty(\\"" << property.name << "\\", KQVariant::fromValue(value";', 1),
    ('static const char invoke[] = "    QMetaObject::invokeMethod(parent(), \\"";',
     'static const char invoke[] = "    KQMetaObject::invokeMethod(parent(), \\"";', 1),
    ('cs << ", Q_RETURN_ARG("', 'cs << ", KQ_RETURN_ARG("', 1),
    ('cs << ", Q_ARG("', 'cs << ", KQ_ARG("', 1),
]

# Namespace wrapping (KQT_NAMESPACE-aware; empty in the default build).
NS_OPS = [
    # writeProxy: open ns in header after includes
    ('    hs << endl;\n\n    if (cppName != headerName) {\n',
     '    hs << "KQT_BEGIN_NAMESPACE" << endl << endl;\n\n'
     '    if (cppName != headerName) {\n', 1),
    # writeProxy: open ns in cpp after the header include block
    ('            cs << "#include \\"" << headerName << "\\"" << endl << endl;\n    }\n\n'
     '    foreach (const KQDBusIntrospection::Interface *interface, interfaces) {\n',
     '            cs << "#include \\"" << headerName << "\\"" << endl << endl;\n    }\n\n'
     '    cs << "KQT_BEGIN_NAMESPACE" << endl << endl;\n\n'
     '    foreach (const KQDBusIntrospection::Interface *interface, interfaces) {\n', 1),
    # writeProxy: close both before #endif
    ('        } while (true);\n    }\n\n'
     '    // close the include guard\n    hs << "#endif" << endl;\n\n'
     '    KQString mocName = kmoc(filename);\n',
     '        } while (true);\n    }\n\n'
     '    hs << "KQT_END_NAMESPACE" << endl << endl;\n\n'
     '    // close the include guard\n    hs << "#endif" << endl;\n\n'
     '    cs << "KQT_END_NAMESPACE" << endl << endl;\n\n'
     '    KQString mocName = kmoc(filename);\n', 1),
    # writeAdaptor: open ns in header (after blank line following includes)
    ('    hs << endl;\n\n    KQString parent = parentClassName;\n',
     '    hs << "KQT_BEGIN_NAMESPACE" << endl << endl;\n\n'
     '    KQString parent = parentClassName;\n', 1),
    # writeAdaptor: open ns in cpp
    ('    if (parentClassName.isEmpty())\n        parent = KQLatin1String("KQObject");\n\n'
     '    foreach (const KQDBusIntrospection::Interface *interface, interfaces) {\n',
     '    if (parentClassName.isEmpty())\n        parent = KQLatin1String("KQObject");\n\n'
     '    cs << "KQT_BEGIN_NAMESPACE" << endl << endl;\n\n'
     '    foreach (const KQDBusIntrospection::Interface *interface, interfaces) {\n', 1),
    # writeAdaptor: close both before #endif
    ('        // close the class:\n        hs << "};" << endl\n'
     '           << endl;\n    }\n\n'
     '    // close the include guard\n    hs << "#endif" << endl;\n\n'
     '    KQString mocName = kmoc(filename);\n',
     '        // close the class:\n        hs << "};" << endl\n'
     '           << endl;\n    }\n\n'
     '    hs << "KQT_END_NAMESPACE" << endl << endl;\n\n'
     '    // close the include guard\n    hs << "#endif" << endl;\n\n'
     '    cs << "KQT_END_NAMESPACE" << endl << endl;\n\n'
     '    KQString mocName = kmoc(filename);\n', 1),
]


def apply(path: Path) -> None:
    text = path.read_text()
    for old, new, count in REPLACEMENTS + NS_OPS:
        found = text.count(old)
        if found != count:
            raise SystemExit(f"expected {count} occurrence(s), found {found}: {old[:90]!r}")
        text = text.replace(old, new)
    path.write_text(text)
    print(f"patched {path} ({len(REPLACEMENTS) + len(NS_OPS)} guarded edits)")


if __name__ == "__main__":
    apply(Path(sys.argv[1]))
