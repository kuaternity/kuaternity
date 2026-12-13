#!/usr/bin/env python3
"""Deterministic scratch-tree modifications for the kdelibs Phase 3B build.

Run INSIDE the kuaternity-dev container.  Baseline is a pristine tarball
extract + scripts/rename_kqt.py; this script adds only the Kuaternity
compatibility/rebrand changes that become packages/kdelibs/patches/*.patch.
"""
from pathlib import Path
import re

ROOT = Path("/tmp/kdelibs-work/kdelibs-4.14.38")
CANON = Path("/workspace/packages/phonon/FindKQt4.cmake")


# ---- 0007b: capitalized UiTools forwarding header --------------------------
# Kqt does not install /opt/kuaternity/include/KQtUiTools/KQUiLoader as a
# forwarding <KQUiLoader>, so address the class header directly.
for _p in sorted(ROOT.rglob("*.cpp")) + sorted(ROOT.rglob("*.h")):
    s = _p.read_text(encoding="utf-8", errors="surrogateescape")
    s2 = s.replace("#include <KQUiLoader>", "#include <KQtUiTools/KQUiLoader>")
    if s2 != s:
        _p.write_text(s2, encoding="utf-8", errors="surrogateescape")


def edit(rel, old, new, count=1):
    p = ROOT / rel
    s = p.read_text()
    n = s.count(old)
    if n < count:
        raise SystemExit(f"MISSING in {rel}: {old[:90]!r} (found {n}, want {count})")
    p.write_text(s.replace(old, new, count if count else -1))


# ---- 0001: CMake 4.x minimum-version hygiene --------------------------------
for p in ROOT.rglob("CMakeLists.txt"):
    s = p.read_text()
    s2 = re.sub(r"cmake_minimum_required\(VERSION (?:2\.[0-9]+(?:\.[0-9]+)?)(?: FATAL_ERROR)?\)",
                "cmake_minimum_required(VERSION 3.10)", s)
    if s2 != s:
        p.write_text(s2)
for rel in ["cmake/modules-tests/TestFindPackage.cmake",
            "kjsembed/qtonly/FindQJSInternal.cmake"]:
    p = ROOT / rel
    s = p.read_text()
    s2 = re.sub(r"cmake_minimum_required\(VERSION (?:2\.[0-9]+(?:\.[0-9]+)?)(?: FATAL_ERROR)?\)",
                "cmake_minimum_required(VERSION 3.10)", s)
    if s2 != s:
        p.write_text(s2)

# ---- 0002: canonical FindKQt4 ----------------------------------------------
(ROOT / "cmake/modules/FindKQt4.cmake").write_text(CANON.read_text())

# KDE 4 has many plain test executables that do not honour KDE4_BUILD_TESTS.
# Guard every test subdirectory with the option we pass as OFF; this avoids
# stale moc/automoc assumptions and keeps the runtime install lean.
for p in ROOT.rglob("CMakeLists.txt"):
    lines = p.read_text().splitlines(keepends=True)
    out = []
    changed = False
    for line in lines:
        if re.match(r"^\s*add_subdirectory\s*\(\s*[^)]*test[^)]*\s*\)\s*$", line, re.I):
            indent = re.match(r"^\s*", line).group(0)
            out.append(f"{indent}if(KDE4_BUILD_TESTS)\n")
            out.append(line)
            out.append(f"{indent}endif(KDE4_BUILD_TESTS)\n")
            changed = True
        else:
            out.append(line)
    if changed:
        p.write_text("".join(out))

# ---- 0003: restore QUIET keyword collateral from rename_kqt.py -------------
for p in list(ROOT.rglob("*.cmake")) + list(ROOT.rglob("CMakeLists.txt")):
    s = p.read_text()
    s2 = re.sub(r"\bKQUIETLY\b", "QUIETLY", s)
    s2 = re.sub(r"\bKQUIET\b", "QUIET", s2)
    if s2 != s:
        p.write_text(s2)

# ---- 0004: KQt4 compatibility variables and lowercase macro aliases --------
alias_lines = []
for alias in [
    "add_dbus_adaptor", "add_dbus_interface", "add_dbus_interfaces",
    "generate_dbus_interface", "generate_moc", "get_moc_flags",
    "wrap_cpp", "wrap_ui", "add_resources", "create_translation",
    "add_translation", "automoc",
]:
    upper = alias.upper()
    alias_lines.append(
        "if(NOT COMMAND qt4_{0} AND COMMAND KQT4_{1})\n"
        "  macro(qt4_{0})\n"
        "    KQT4_{1}(${{ARGN}})\n"
        "  endmacro()\n"
        "endif()".format(alias, upper)
    )

compat = """
# ---- Kuaternity kdelibs compatibility layer --------------------------------
# The canonical fork finder above intentionally stays minimal.  The KDE 4
# build system below also reads a few legacy FindQt4 variables; derive them
# from the same kqmake query instead of letting CMake fall back to Qt5/Qt6.
set(KQT_INCLUDE_DIR "${KQT_INSTALL_HEADERS}")
set(KQT_QTCORE_INCLUDE_DIR "${KQT_INSTALL_HEADERS}/KQtCore")
set(KQT_QTGUI_INCLUDE_DIR "${KQT_INSTALL_HEADERS}/KQtGui")
set(KQT_QT_INCLUDE_DIR "${KQT_INSTALL_HEADERS}")
set(KQT_LIBRARY_DIR "${KQT_INSTALL_LIBS}")
set(KQT_BINARY_DIR "${KQT_INSTALL_BINS}")
set(KQT_HEADERS_DIR "${KQT_INSTALL_HEADERS}")
set(KQT_TRANSLATIONS_DIR "${KQT_INSTALL_PREFIX}/translations")
set(KQT_DOC_DIR "${KQT_INSTALL_PREFIX}/doc")
set(KQT_LIBINFIX "")
set(KQT_QMAKE_CHANGED FALSE)
set(KQT_USE_FILE "${CMAKE_ROOT}/Modules/UseQt4.cmake")
set(KQT_CONFIG "release")
set(KQT_QCONFIG "release-shared")
set(KQT_IS_STATIC FALSE)
set(KQT_QT3SUPPORT_FOUND FALSE)
set(KQT_QTWEBKIT_FOUND FALSE)
set(KQT_QTWEBKIT_LIBRARY "KQT_QTWEBKIT_LIBRARY-NOTFOUND")
find_library(KQT_QTTEST_LIBRARY NAMES KQtTest HINTS "${KQT_INSTALL_LIBS}")
find_library(KQT_QTSVG_LIBRARY  NAMES KQtSvg  HINTS "${KQT_INSTALL_LIBS}")
find_library(KQT_QTSQL_LIBRARY  NAMES KQtSql  HINTS "${KQT_INSTALL_LIBS}")
# QtScript and QtDeclarative (QML 1) are built again in Kqt 4.8.7-2: they are
# mandatory for libplasma, kross, kwin scripting and libkdeclarative.
find_library(KQT_QTSCRIPT_LIBRARY     NAMES KQtScript     HINTS "${KQT_INSTALL_LIBS}")
find_library(KQT_QTDECLARATIVE_LIBRARY NAMES KQtDeclarative HINTS "${KQT_INSTALL_LIBS}")
foreach(_kqt_mod QTCORE QTGUI QTDBUS QTNETWORK QTOPENGL QTXML QTSVG QTSQL QTTEST
                QTSCRIPT QTDECLARATIVE)
  set(KQT_${_kqt_mod}_LIB_DEPENDENCIES "")
  # The deterministic rename turns ${QT_QTSQL_LIBRARIES} into
  # ${KQT_QTSQL_LIBRARIES}; expose the plural spellings (and the original
  # unprefixed names for any un-renamed CMake snippet) alongside the singular
  # names the canonical finder sets, so link lines never end up empty.
  if(KQT_${_kqt_mod}_LIBRARY)
    set(KQT_${_kqt_mod}_LIBRARIES ${KQT_${_kqt_mod}_LIBRARY})
    set(QT_${_kqt_mod}_LIBRARIES  ${KQT_${_kqt_mod}_LIBRARY})
    set(QT_${_kqt_mod}_LIBRARY    ${KQT_${_kqt_mod}_LIBRARY})
  endif()
endforeach()

# KDE 4 CMake code still uses the lowercase Qt 4 helper names.  Emit explicit
# literal aliases so every renamed KQt4 macro keeps its historical spelling.
""" + "\n".join(alias_lines) + "\n"

p = ROOT / "cmake/modules/FindKQt4.cmake"
p.write_text(p.read_text() + compat)

edit("cmake/modules/FindKDE4Internal.cmake",
     "set(KQT_USE_IMPORTED_TARGETS TRUE)",
     "# Kuaternity's minimal FindKQt4 does not create imported targets.\n"
     "set(KQT_USE_IMPORTED_TARGETS FALSE)")

# ---- 0005: optional dependencies and link-interface modernization ----------
edit("CMakeLists.txt",
     'set_package_properties(LibAttica PROPERTIES DESCRIPTION "Support for Get Hot New Stuff"\n'
     '                       URL "https://projects.kde.org/attica"\n'
     '                       TYPE REQUIRED\n'
     '                      )',
     'set_package_properties(LibAttica PROPERTIES DESCRIPTION "Support for Get Hot New Stuff"\n'
     '                       URL "https://projects.kde.org/attica"\n'
     '                       TYPE OPTIONAL\n'
     '                      )')
edit("CMakeLists.txt", "find_package(LibAttica 0.4.2)\n",
     "find_package(LibAttica 0.4.2 QUIET)\n")
edit("CMakeLists.txt",
     'set_package_properties(DBusMenuQt PROPERTIES DESCRIPTION "Support for notification area menus via the DBusMenu protocol"\n'
     '                       URL "https://launchpad.net/libdbusmenu-qt"\n'
     '                       TYPE REQUIRED\n'
     '                      )',
     'set_package_properties(DBusMenuQt PROPERTIES DESCRIPTION "Support for notification area menus via the DBusMenu protocol"\n'
     '                       URL "https://launchpad.net/libdbusmenu-qt"\n'
     '                       TYPE OPTIONAL\n'
     '                      )')
edit("CMakeLists.txt", "add_subdirectory( kdewebkit )",
     "if(KQT_QTWEBKIT_FOUND)\n"
     "  add_subdirectory(kdewebkit)\n"
     "else(KQT_QTWEBKIT_FOUND)\n"
     '  message(STATUS "Kuaternity: QtWebKit was gutted from Kqt; skipping kdewebkit")\n'
     "endif(KQT_QTWEBKIT_FOUND)")
edit("CMakeLists.txt", "add_subdirectory( kdoctools  )",
     "if(WITH_KDOCTOOLS)\n"
     "  add_subdirectory( kdoctools )\n"
     "else(WITH_KDOCTOOLS)\n"
     '  message(STATUS "Kuaternity: DocBook toolchain gutted; skipping kdoctools")\n'
     "endif(WITH_KDOCTOOLS)")
edit("CMakeLists.txt", "macro_optional_add_subdirectory( doc  )",
     "if(WITH_KDOCTOOLS)\n"
     "  macro_optional_add_subdirectory( doc  )\n"
     "endif(WITH_KDOCTOOLS)")
edit("CMakeLists.txt",
     'option(WITH_SOLID_UDISKS2 "Enable the udisks2 solid backend instead" "ON")',
     'option(WITH_SOLID_UDISKS2 "Enable the udisks2 solid backend instead" "ON")\n'
     'option(WITH_KDOCTOOLS "Build kdoctools (needs DocBook DTD/XSL)" OFF)')
edit("knewstuff/CMakeLists.txt", "add_subdirectory(knewstuff3)",
     "if(LIBATTICA_FOUND)\n"
     "  add_subdirectory(knewstuff3)\n"
     "else(LIBATTICA_FOUND)\n"
     '  message(STATUS "Kuaternity: libattica unavailable; skipping knewstuff3")\n'
     "endif(LIBATTICA_FOUND)")
# KQtScript/KQtDeclarative are back in Kqt 4.8.7-2, so kross, libplasma and
# experimental/libkdeclarative build unconditionally again (no guards needed).
# libplasma does link ${KQT_QTWEBKIT_LIBRARY}; keep it conditional so CMake never
# aborts over a "-NOTFOUND" link entry (QtWebKit stays gutted from Kqt).
edit("plasma/CMakeLists.txt",
     "target_link_libraries(plasma LINK_PRIVATE ${KQT_QTUITOOLS_LIBRARY} ${KQT_QTWEBKIT_LIBRARY}\n"
     "                             ${KQT_QTSCRIPT_LIBRARY} ${KQT_QTNETWORK_LIBRARY} ${KQT_QTXML_LIBRARY} ${KQT_QTSQL_LIBRARY} ${KQT_QTDECLARATIVE_LIBRARY}\n"
     "                             ${KDE4_KDEUI_LIBS} ${KDE4_KDNSSD_LIBS} ${KDE4_THREADWEAVER_LIBS} ${PLASMA_EXTRA_LIBS})",
     "target_link_libraries(plasma LINK_PRIVATE ${KQT_QTUITOOLS_LIBRARY}\n"
     "                             ${KQT_QTSCRIPT_LIBRARY} ${KQT_QTNETWORK_LIBRARY} ${KQT_QTXML_LIBRARY} ${KQT_QTSQL_LIBRARY} ${KQT_QTDECLARATIVE_LIBRARY}\n"
     "                             ${KDE4_KDEUI_LIBS} ${KDE4_KDNSSD_LIBS} ${KDE4_THREADWEAVER_LIBS} ${PLASMA_EXTRA_LIBS})\n"
     "if(KQT_QTWEBKIT_LIBRARY)\n"
     "  target_link_libraries(plasma LINK_PRIVATE ${KQT_QTWEBKIT_LIBRARY})\n"
     "endif(KQT_QTWEBKIT_LIBRARY)")
# kjsembed only provides legacy KJS scripting bindings and is not needed for the
# Kuaternity desktop or apps.  kqt 4.8.7-2 builds libKQtUiTools.a with -fPIC, so
# the original blocker is gone, but the subdirectory stays off anyway: kjsembed
# is dead upstream code (replaced by kross/Declarative) and not worth the build
# time.  Re-enable by setting WITH_KJSEMBED=ON if anything ever needs it.
edit("CMakeLists.txt", "add_subdirectory( kjsembed )",
     'option(WITH_KJSEMBED "Build kjsembed KJS scripting bindings" OFF)\n'
     "if(WITH_KJSEMBED)\n"
     "  add_subdirectory( kjsembed )\n"
     "else(WITH_KJSEMBED)\n"
     '  message(STATUS "Kuaternity: kjsembed disabled (legacy KJS bindings)")\n'
     "endif(WITH_KJSEMBED)")
# KJS embed bindings: kjsembed is disabled, so the kross/kjs plugin must not
# link a non-existent kjsembed library.
edit("kross/kjs/CMakeLists.txt",
     "target_link_libraries(krosskjs ${KDE4_KDEUI_LIBS} ${KDE4_KDECORE_LIBS} krosscore kjs kjsembed)",
     "target_link_libraries(krosskjs ${KDE4_KDEUI_LIBS} ${KDE4_KDECORE_LIBS} krosscore kjs)")
# (values_p.h is handled by the generic KQUiLoader repair below)

# kross/kjs is the legacy KJS-embed backend: it needs libkjsembed, which is
# disabled, so gut that subdirectory (the KQtScript backend in kross/qts
# remains the scripting engine of choice).
edit("kross/CMakeLists.txt", "add_subdirectory( kjs )",
     "# Kuaternity: kross/kjs requires kjsembed, which is gutted; use kross/qts\n")
# The rename script K-prefixed the resolver constant that comes from
# <arpa/nameser.h>; restore the system spelling.
edit("kio/misc/kpac/discovery.cpp", "dn_skipname( pos, end ) + KQFIXEDSZ;",
     "dn_skipname( pos, end ) + QFIXEDSZ;")

# KPAC's proxyscout plugin and the proxy-model demo require KQtScript.
edit("kio/misc/kpac/CMakeLists.txt", "set(kded_proxyscout_PART_SRCS",
     "if(KQT_QTSCRIPT_LIBRARY)\nset(kded_proxyscout_PART_SRCS")
edit("kio/misc/kpac/CMakeLists.txt",
     "install(TARGETS kded_proxyscout  DESTINATION ${PLUGIN_INSTALL_DIR} )",
     "install(TARGETS kded_proxyscout  DESTINATION ${PLUGIN_INSTALL_DIR} )\nendif(KQT_QTSCRIPT_LIBRARY)")
edit("kdeui/tests/CMakeLists.txt", "add_subdirectory(proxymodeltestapp)",
     "if(KQT_QTSCRIPT_LIBRARY)\n"
     "  add_subdirectory(proxymodeltestapp)\n"
     "endif(KQT_QTSCRIPT_LIBRARY)")

edit("kdeui/CMakeLists.txt", "set(KDEUI_NO_ATTICA FALSE)",
     "set(KDEUI_NO_ATTICA TRUE) # Kuaternity: no Qt4 libattica available")
edit("kdeui/CMakeLists.txt",
     " ${DBUSMENUQT_INCLUDE_DIR}\n)",
     ")\n\n"
     "if(DBUSMENUQT_INCLUDE_DIR)\n"
     "  include_directories(${DBUSMENUQT_INCLUDE_DIR})\n"
     "endif(DBUSMENUQT_INCLUDE_DIR)\n\n"
     "if(DBUSMENUQT_FOUND)\n"
     "  add_definitions(-DHAVE_DBUSMENUQT=1)\n"
     "else(DBUSMENUQT_FOUND)\n"
     '  message(STATUS "Kuaternity: DBusMenuQt unavailable; KStatusNotifierItem uses the plain menu path")\n'
     "endif(DBUSMENUQT_FOUND)")
edit("kdeui/CMakeLists.txt",
     "target_link_libraries(kdeui  LINK_PRIVATE ${KQT_QTSVG_LIBRARY} ${DBUSMENUQT_LIBRARIES})",
     "target_link_libraries(kdeui  LINK_PRIVATE ${KQT_QTSVG_LIBRARY})\n"
     "if(DBUSMENUQT_FOUND)\n"
     "  target_link_libraries(kdeui LINK_PRIVATE ${DBUSMENUQT_LIBRARIES})\n"
     "endif(DBUSMENUQT_FOUND)")

cpp = "kdeui/notifications/kstatusnotifieritem.cpp"
edit(cpp, "#include <dbusmenuexporter.h>",
     "#ifdef HAVE_DBUSMENUQT\n#include <dbusmenuexporter.h>\n#endif")
edit(cpp,
     "class KDBusMenuExporter : public DBusMenuExporter\n{\npublic:\n"
     "    KDBusMenuExporter(const KQString &dbusObjectPath, KQMenu *menu, const KQDBusConnection &dbusConnection)\n"
     "    : DBusMenuExporter(dbusObjectPath, menu, dbusConnection)\n"
     "    {}\n",
     "#ifdef HAVE_DBUSMENUQT\n"
     "class KDBusMenuExporter : public DBusMenuExporter\n{\npublic:\n"
     "    KDBusMenuExporter(const KQString &dbusObjectPath, KQMenu *menu, const KQDBusConnection &dbusConnection)\n"
     "    : DBusMenuExporter(dbusObjectPath, menu, dbusConnection)\n"
     "    {}\n")
p = ROOT / cpp
s = p.read_text()
marker = "};\n\n"
idx = s.index("#ifdef HAVE_DBUSMENUQT\nclass KDBusMenuExporter")
end = s.index(marker, idx) + len(marker)
p.write_text(s[:end] + "#endif // HAVE_DBUSMENUQT\n\n" + s[end:])
edit(cpp,
     "            new KDBusMenuExporter(d->menuObjectPath, menu, d->statusNotifierItemDBus->dbusConnection());",
     "#ifdef HAVE_DBUSMENUQT\n"
     "            new KDBusMenuExporter(d->menuObjectPath, menu, d->statusNotifierItemDBus->dbusConnection());\n"
     "#else\n"
     '            d->menuObjectPath = "/NO_DBUSMENU";\n'
     "            menu->installEventFilter(this);\n"
     "#endif")

edit("kdecore/CMakeLists.txt", "kdecore_LINK_INTERFACE_LIBRARIES",
     "kdecore_INTERFACE_LINK_LIBRARIES", count=0)
edit("cmake/modules/KDE4Macros.cmake",
     'set_target_properties(${_target_NAME} PROPERTIES LINK_INTERFACE_LIBRARIES "" )',
     'set_target_properties(${_target_NAME} PROPERTIES INTERFACE_LINK_LIBRARIES "" )')
# automoc4 only creates "<target>_automoc" when a source needs moc; CMake 4
# rejects add_dependencies() on a target that was never created.
edit("cmake/modules/KDE4Macros.cmake",
     "      _automoc4_kde4_post_target_handling(${_target_NAME})",
     "      if(TARGET ${_target_NAME}_automoc)\n"
     "        _automoc4_kde4_post_target_handling(${_target_NAME})\n"
     "      endif()",
     count=0)
edit("cmake/modules/KDE4Macros.cmake",
     "        _automoc4_kde4_post_target_handling(kdeinit_${_target_NAME})",
     "        if(TARGET kdeinit_${_target_NAME}_automoc)\n"
     "          _automoc4_kde4_post_target_handling(kdeinit_${_target_NAME})\n"
     "        endif()")
p = ROOT / "kdeui/tests/proxymodeltestsuite/CMakeLists.txt"
p.write_text(p.read_text().replace('LINK_INTERFACE_LIBRARIES ""',
                                   'INTERFACE_LINK_LIBRARIES ""'))

# ---- D0: libplasma without QtWebKit/knewstuff3 -----------------------------
# libplasma unconditionally compiles two QtWebKit-backed translation units
# (private/animablegraphicswebview.cpp, widgets/webview.cpp).  Kqt gutted
# QtWebKit, so drop them and tell plasma's CMakeLists about it.
edit("plasma/CMakeLists.txt", "    private/animablegraphicswebview.cpp\n", "")
edit("plasma/CMakeLists.txt", "    widgets/webview.cpp\n", "")
edit("CMakeLists.txt", "add_subdirectory( plasma )",
     "set(PLASMA_NO_KDEWEBKIT TRUE)\n"
     "set(PLASMA_NO_KNEWSTUFF TRUE)\n"
     "add_subdirectory( plasma )")

# ---- 0007: repair root-level forwarding includes --------------------------
# The deterministic rename turns <QtFoo> into <KQtFoo>, but only real module
# directories are installed under /opt/kuaternity/include.  Map the module
# shims to the concrete headers that exist in the isolated Kqt install.
include_map = {
    "KQtCore": "KQtCore/KQtCore",
    "KQtGui": "KQtGui/KQtGui",
    "KQtDBus": "KQtDBus/KQtDBus",
    "KQtTest": "KQtTest/KQtTest",
    "KQtDebug": "KQtCore/qdebug.h",
    "KQtAlgorithms": "KQtCore/qalgorithms.h",
    "KQtGlobal": "KQtCore/qglobal.h",
    "KQtEndian": "KQtCore/qendian.h",
    "KQtConcurrentRun": "KQtCore/KQtConcurrentRun",
}
for p in ROOT.rglob("*"):
    if p.suffix not in (".h", ".cpp"):
        continue
    s = p.read_text(encoding="utf-8", errors="surrogateescape")
    out = s
    for old, new in include_map.items():
        out = out.replace(f"#include <{old}>", f"#include <{new}>")
    # KQtCrypto/QCA is guarded by disabled feature macros; leave those alone.
    if out != s:
        p.write_text(out, encoding="utf-8", errors="surrogateescape")

# ---- KQBool relational comparisons ----------------------------------------
# KQBool is a class with only operator const void*() (see KQtCore/qglobal.h),
# so "contains(...) > 0" compares a pointer to int and is rejected by GCC 16.
# Drop the " > 0" — the object is directly usable in a boolean context.
edit("kdecore/localization/klocale_kde.cpp",
     "    if ((timeFormat().contains(KQString::fromLatin1(\"%I\")) > 0) ||\n"
     "        (timeFormat().contains(KQString::fromLatin1(\"%l\")) > 0)) {",
     "    if (timeFormat().contains(KQString::fromLatin1(\"%I\")) ||\n"
     "        timeFormat().contains(KQString::fromLatin1(\"%l\"))) {")
edit("kio/kfile/kpropertiesdialog.cpp",
     "        terminalCloseBool = (d->m_terminalOptionStr.contains( \"--noclose\" ) > 0);",
     "        terminalCloseBool = d->m_terminalOptionStr.contains( \"--noclose\" );")

# ---- OpenSSL 4.x opaque ASN1 / const-returning accessors in kio/kssl -------
# The 0000 patch (applied pre-rename) ports most of kio/kssl to OpenSSL 3.x,
# but OpenSSL 4.x (and even early 3.x) still rejects what remains:
#   * struct asn1_string_st is opaque, so ASN1_UTCTIME/ASN1_BIT_STRING member
#     access (tm->length, tm->data, sig->length, sig->data) is invalid;
#   * X509_get_subject_name()/X509_get_issuer_name()/X509_get_ext() now return
#     const pointers while KOpenSSLProxy keeps its historical non-const
#     signatures (every caller only reads the data, so const_cast is safe);
#   * ::TLSv1_client_method() was removed outright (TLS_client_method() is the
#     modern generic replacement) and ::ASN1_STRING_data() was replaced by
#     ASN1_STRING_get0_data().
edit("kio/kssl/ksslutils.cpp",
     "  i = tm->length;\n"
     "  v = (char *)tm->data;\n",
     "  i = ASN1_STRING_length(tm);\n"
     "  v = (char *)ASN1_STRING_get0_data(tm);\n")
edit("kio/kssl/ksslcertificate.cpp",
     "    n = sig->length;\n"
     "    s = (char*)sig->data;\n",
     "    n = ASN1_STRING_length(sig);\n"
     "    s = (char*)ASN1_STRING_get0_data(sig);\n")
edit("kio/kssl/kopenssl.cpp",
     "const SSL_METHOD *KOpenSSLProxy::TLSv1_client_method()\n"
     "{\n"
     "    return ::TLSv1_client_method();\n"
     "}",
     "const SSL_METHOD *KOpenSSLProxy::TLSv1_client_method()\n"
     "{\n"
     "    return ::TLS_client_method();\n"
     "}")
edit("kio/kssl/kopenssl.cpp",
     "X509_NAME *KOpenSSLProxy::X509_get_subject_name(X509 *a)\n"
     "{\n"
     "    return ::X509_get_subject_name(a);\n"
     "}\n"
     "\n"
     "X509_NAME *KOpenSSLProxy::X509_get_issuer_name(X509 *a)\n"
     "{\n"
     "    return ::X509_get_issuer_name(a);\n"
     "}",
     "X509_NAME *KOpenSSLProxy::X509_get_subject_name(X509 *a)\n"
     "{\n"
     "    return const_cast<X509_NAME *>(::X509_get_subject_name(a));\n"
     "}\n"
     "\n"
     "X509_NAME *KOpenSSLProxy::X509_get_issuer_name(X509 *a)\n"
     "{\n"
     "    return const_cast<X509_NAME *>(::X509_get_issuer_name(a));\n"
     "}")
edit("kio/kssl/kopenssl.cpp",
     "X509_EXTENSION *KOpenSSLProxy::X509_get_ext(X509 *x, int loc)\n"
     "{\n"
     "    return ::X509_get_ext(x, loc);\n"
     "}",
     "X509_EXTENSION *KOpenSSLProxy::X509_get_ext(X509 *x, int loc)\n"
     "{\n"
     "    return const_cast<X509_EXTENSION *>(::X509_get_ext(x, loc));\n"
     "}")
edit("kio/kssl/kopenssl.cpp",
     "unsigned char *KOpenSSLProxy::ASN1_STRING_data(ASN1_STRING *x)\n"
     "{\n"
     "    return ::ASN1_STRING_data(x);\n"
     "}",
     "unsigned char *KOpenSSLProxy::ASN1_STRING_data(ASN1_STRING *x)\n"
     "{\n"
     "    return const_cast<unsigned char *>(::ASN1_STRING_get0_data(x));\n"
     "}")

# ---- dead auto-include ------------------------------------------------------
# kbookmarkimporter.cc defines no Q_OBJECT class, so the generated .kmoc include
# is unused; automoc4 never produces it (no KQ_OBJECT in the .cc), and the
# KQ_OBJECT classes it uses (in kbookmarkimporter.h) get their moc from
# moc_kbookmarkimporter.cpp instead.  Drop the include.
edit("kio/bookmarks/kbookmarkimporter.cc",
     "#include <kbookmarkimporter.kmoc>\n", "")

# ---- D-Bus QtTypeName annotation names ------------------------------------
# rename_kqt.py prefixed the annotation names to com.trolltech.KQtDBus.KQtTypeName,
# but qdbusxml2cpp only recognises com.trolltech.QtDBus.QtTypeName (and the
# org.qtproject spelling).  Keep the K-prefixed *values* (qdbusxml2cpp echoes them
# as C++ type names and its output rewriting keeps them K-prefixed); revert only
# the annotation *name* so type resolution works again.
for p in ROOT.rglob("*.xml"):
    s = p.read_text(encoding="utf-8", errors="surrogateescape")
    s2 = s.replace("com.trolltech.KQtDBus.KQtTypeName",
                   "com.trolltech.QtDBus.QtTypeName")
    if s2 != s:
        p.write_text(s2, encoding="utf-8", errors="surrogateescape")

# ---- renamed-tool quoted includes -----------------------------------------
# rename_kqt.py renames header files (QBrush_bind.h -> KQBrush_bind.h) but not
# quoted string-literal includes, so repair the bind-file includes by hand.
edit("kjsembed/kjsembed/KQBrush_bind.cpp",
     '#include "QBrush_bind.h"', '#include "KQBrush_bind.h"')
edit("kjsembed/kjsembed/test/KQByteArray_bind.cpp",
     '#include "QByteArray_bind.h"', '#include "KQByteArray_bind.h"')

# ---- JasPer 2.x stream-callback signatures --------------------------------
# JasPer 2.x jas_stream_ops_t read/write callbacks use ssize_t + size_t + const
# char*; KDE 4's jp2.cpp used int + int + char* (JasPer 1.x), which is rejected.
edit("kimgio/jp2.cpp",
     "static int qiodevice_read(jas_stream_obj_t *obj, char *buf, int cnt)\n"
     "{\n"
     "        KQIODevice *io = (KQIODevice*) obj;\n"
     "        return io->read(buf, cnt);\n"
     "}\n"
     "\n"
     "static int qiodevice_write(jas_stream_obj_t *obj, char *buf, int cnt)\n"
     "{\n"
     "        KQIODevice *io = (KQIODevice*) obj;\n"
     "        return io->write(buf, cnt);\n"
     "}",
     "static ssize_t qiodevice_read(jas_stream_obj_t *obj, char *buf, size_t cnt)\n"
     "{\n"
     "        KQIODevice *io = (KQIODevice*) obj;\n"
     "        return (ssize_t)io->read(buf, cnt);\n"
     "}\n"
     "\n"
     "static ssize_t qiodevice_write(jas_stream_obj_t *obj, const char *buf, size_t cnt)\n"
     "{\n"
     "        KQIODevice *io = (KQIODevice*) obj;\n"
     "        return (ssize_t)io->write(buf, cnt);\n"
     "}")

# ---- qplatformdefs.h --------------------------------------------------------
# Kqt no longer installs a qplatformdefs.h; the KQ_OS_* macros it used to provide
# now live in KQtCore/qglobal.h (pulled in via KQApplication).  Drop the include.
edit("kdeui/kernel/kglobalsettings.cpp",
     '#include "qplatformdefs.h"\n', "")
edit("kinit/klauncher.cpp",
     "#include <KQtCore/KQFile>\n"
     "#include <qplatformdefs.h>\n",
     "#include <KQtCore/KQFile>\n")
# qplatformdefs.h also provided the QT_WRITE() portability macro (renamed to
# KQT_WRITE by the deterministic rename).  On Unix it is plain write(2).
edit("kinit/klauncher.cpp",
     "    K_EINTR_LOOP(ret, KQT_WRITE(fd, buf, count));",
     "    K_EINTR_LOOP(ret, ::write(fd, buf, count));")

# ---- kconfig_compiler generated-code emissions ------------------------------
# kconfig_compiler emits Qt API names into generated .kcfg sources via string
# literals.  rename_kqt.py deliberately leaves string-literal contents alone, so
# the emitted text still says QLatin1String/QString/QColor/QList/Q_ASSERT.  Kqt
# has no unprefixed Qt names, so rewrite those tokens to their K-prefixed
# equivalents.
#
# The rewrite is applied to EVERY string literal in the file rather than to a
# hand-collected list of line numbers: the first revision missed the type
# tables (param()/cppType()/defaultValue() and the IntList emitter), so any
# .kcfg entry of type Color/Font/Rect/Size/Point/DateTime/IntList emitted
# un-prefixed Qt types and broke every consumer (kde-runtime's
# LayoutSettings.kcfg -> "QList does not name a type").  Code identifiers in
# this file are already renamed by rename_kqt.py, so the only remaining bare
# Q* tokens are inside string literals, which makes the substitution exact.
# Lowercase Qt types (qint64, quint64) and comparison strings ("intlist") are
# not touched.
import re as _re

_KC_LITERAL_TOKENS = [
    ( _re.compile(r"(?<!K)QLatin1String"), "KQLatin1String" ),
    ( _re.compile(r"(?<!K)QStringList"),   "KQStringList"   ),
    ( _re.compile(r"(?<!K)QString"),       "KQString"       ),
    ( _re.compile(r"(?<!K)Q_ASSERT"),      "KQ_ASSERT"      ),
    ( _re.compile(r"(?<!K)QFont"),         "KQFont"         ),
    ( _re.compile(r"(?<!K)QRect"),         "KQRect"         ),
    ( _re.compile(r"(?<!K)QSize"),         "KQSize"         ),
    ( _re.compile(r"(?<!K)QColor"),        "KQColor"        ),
    ( _re.compile(r"(?<!K)QPoint"),        "KQPoint"        ),
    ( _re.compile(r"(?<!K)QDateTime"),     "KQDateTime"     ),
    ( _re.compile(r"(?<!K)QList"),         "KQList"         ),
]

def _kc_fix():
    p2 = Path(ROOT) / "kdecore/kconfig_compiler/kconfig_compiler.cpp"
    text = p2.read_text()
    def _fix_literal(m):
        lit = m.group(0)
        for pat, repl in _KC_LITERAL_TOKENS:
            lit = pat.sub(repl, lit)
        return lit
    text = _re.sub(r"""(?:"(?:[^"\\\n]|\\.)*")""", _fix_literal, text)
    p2.write_text(text)

_kc_fix()

# ---- dnssd/servicemodel.cpp narrowing (GCC 16) ------------------------------
# ServicePtrRole = 0xA06519DE is an unsigned enumerator used as a `case` label in
# `switch (role)` where role is int.  Converting that value to int is a narrowing
# conversion that GCC 16 rejects with -Wnarrowing.  Cast the label explicitly and
# scope the case body in braces (the KQVariant local is then not in the switch
# scope, which is also cleaner).
edit("dnssd/servicemodel.cpp",
     "\tcase ServicePtrRole: KQVariant ret;\n"
     "\t\t\t     ret.setValue(srv[index.row()]);\n"
     "\t\t\t    return ret;",
     "\tcase (int)ServicePtrRole: {\n"
     "\t\tKQVariant ret;\n"
     "\t\t\tret.setValue(srv[index.row()]);\n"
     "\t\t\treturn ret;\n"
     "\t}")

# ---- kio/kfile/kopenwithdialog.cpp KQBool comparison ------------------------
# contains() returns KQBool (class with operator const void*); " > 0" compares a
# pointer to int, rejected by GCC 16.  Drop the " > 0".
edit("kio/kfile/kopenwithdialog.cpp",
     "d->nocloseonexit->setChecked((terminalOptions.contains(KQLatin1String(\"--noclose\")) > 0));",
     "d->nocloseonexit->setChecked(terminalOptions.contains(KQLatin1String(\"--noclose\")));")

# ---- kdeui generated ui files ---------------------------------------------
# KQ_WS_X11 is passed as a compile definition (-DKQ_WS_X11) but is not a CMake
# configure variable, so the `if (KQ_WS_X11)` guard around these two .ui files
# evaluates FALSE at configure time and no ui_* header rule is generated, while
# kdeprintdialog.cpp unconditionally includes kcupsoptionspageswidget_p.h which
# needs ui_kcupsoptionspageswidget.h.  Keep them unconditional.
edit("kdeui/CMakeLists.txt",
     "if (KQ_WS_X11)\n"
     "    set( kdeui_UI ${kdeui_UI} dialogs/kcupsoptionspageswidget.ui\n"
     "                              dialogs/kcupsoptionsjobwidget.ui\n"
     "    )\n"
     "endif (KQ_WS_X11)\n",
     "set( kdeui_UI ${kdeui_UI} dialogs/kcupsoptionspageswidget.ui\n"
     "                          dialogs/kcupsoptionsjobwidget.ui\n"
     ")\n")

# ---- kimgio JPEG2000 plugin (JasPer 1.x API removed in 2.x) ---------------
# jp2.cpp calls jp2_encode() which does not exist in JasPer 2.x.  The plugin is
# optional; drop the target instead of porting the JPEG2000 codec.
edit("kimgio/CMakeLists.txt",
     "if(JASPER_FOUND)\n"
     "\n"
     "    include_directories( ${JASPER_INCLUDE_DIR} )\n"
     "    set(kimg_jp2_LIB_SRCS jp2.cpp)\n"
     "    kde4_add_plugin(kimg_jp2 ${kimg_jp2_LIB_SRCS})\n"
     "    target_link_libraries(kimg_jp2  ${KDE4_KDECORE_LIBS} ${KQT_QTGUI_LIBRARY} ${JASPER_LIBRARIES} )\n"
     "\n"
     "    install(TARGETS kimg_jp2  DESTINATION ${PLUGIN_INSTALL_DIR}/plugins/imageformats/ )\n"
     "    install( FILES jp2.desktop DESTINATION  ${SERVICES_INSTALL_DIR}/qimageioplugins/ )\n"
     "\n"
     "endif(JASPER_FOUND)\n",
     "# Kuaternity: JasPer 2.x removed the jp2_encode() API used by jp2.cpp;\n"
     "# the kimg_jp2 plugin is disabled.\n"
     "# if(JASPER_FOUND)\n"
     "#\n"
     "#     include_directories( ${JASPER_INCLUDE_DIR} )\n"
     "#     set(kimg_jp2_LIB_SRCS jp2.cpp)\n"
     "#     kde4_add_plugin(kimg_jp2 ${kimg_jp2_LIB_SRCS})\n"
     "#     target_link_libraries(kimg_jp2  ${KDE4_KDECORE_LIBS} ${KQT_QTGUI_LIBRARY} ${JASPER_LIBRARIES} )\n"
     "#\n"
     "#     install(TARGETS kimg_jp2  DESTINATION ${PLUGIN_INSTALL_DIR}/plugins/imageformats/ )\n"
     "#     install( FILES jp2.desktop DESTINATION  ${SERVICES_INSTALL_DIR}/qimageioplugins/ )\n"
     "#\n"
     "# endif(JASPER_FOUND)\n")

# ---- QtUiTools for kjsembed -----------------------------------------------
# KQUiLoader (QtUiTools) is only shipped as a static libKQtUiTools.a and
# FindKQt4.cmake never looks for it, so kjsembed's link fails on undefined
# KQUiLoader symbols.  Point KQT_QTUITOOLS_LIBRARY at the static archive.
p = ROOT / "cmake/modules/FindKQt4.cmake"
s = p.read_text()
s2 = s + '\nfind_library(KQT_QTUITOOLS_LIBRARY NAMES KQtUiTools HINTS "${KQT_INSTALL_LIBS}")\n'
if s2 == s:
    raise SystemExit("FindKQt4.cmake already has QTUITOOLS?")
p.write_text(s2)

# ---- 0006: user-facing rebrand --------------------------------------------
rel = "kdeui/dialogs/kaboutkdedialog_p.cpp"
edit(rel, 'setPlainCaption(i18n("About KDE"));',
     'setPlainCaption(i18n("About Kuaternity"));')
edit(rel,
     'titleWidget->setText(i18n("<html><font size=\\"5\\">KDE - Be Free!</font><br />'
     '<b>Platform Version %1</b></html>",',
     'titleWidget->setText(i18n("<html><font size=\\"5\\">Kuaternity - Be Free!</font><br />'
     '<b>Kuaternity Desktop Version %1</b></html>",')
edit(rel,
     '        "<b>KDE</b> is a world-wide network of software engineers, artists, writers, translators and facilitators "\n'
     '        "who are committed to <a href=\\"%1\\">Free Software</a> development. "\n'
     '        "This community has created hundreds of Free Software applications as part of the KDE "\n'
     '        "Development Platform and KDE Software Distribution.<br /><br />"\n'
     '        "KDE is a cooperative enterprise in which no single entity controls the "\n'
     '        "efforts or products of KDE to the exclusion of others. Everyone is welcome to join and "\n'
     '        "contribute to KDE, including you.<br /><br />"\n'
     '        "Visit <a href=\\"%2\\">%2</a> for "\n'
     '        "more information about the KDE community and the software we produce.</html>",',
     '        "<b>Kuaternity</b> is a solo, non-profit project that preserves the KDE 4 desktop "\n'
     '        "experience on modern Arch Linux and X11. It is built against the isolated Kqt "\n'
     '        "toolkit, so Plasma, KWin and the KDE 4 applications can run next to a system "\n'
     '        "Qt 5 or Qt 6 install.<br /><br />"\n'
     '        "Kuaternity does not accept donations. It is made possible by the "\n'
     '        "<a href=\\"%1\\">Free Software</a> work of the worldwide KDE community, whose "\n'
     '        "libraries and applications form its foundation. If you want to contribute or "\n'
     '        "support this kind of software, please join and help KDE instead.<br /><br />"\n'
     '        "Visit <a href=\\"%2\\">%2</a> to learn more about the KDE community and the "\n'
     '        "software it produces.</html>",')
# ---- 0006: the "Join" tab ------------------------------------------------
# Upstream sells the KDE contribution paths.  Kuaternity keeps the KDE
# information but opens with the plain solo / non-profit / no-donations
# statement, because this dialog is now About *Kuaternity*.
edit(rel,
     '    join->setText(i18n("<html>"\n'
     '        "You do not have to be a software developer to be a member of the "\n'
     '        "KDE team. You can join the national teams that translate "\n'
     '        "program interfaces. You can provide graphics, themes, sounds, and "\n'
     '        "improved documentation. You decide!"\n'
     '        "<br /><br />"\n'
     '        "Visit "\n'
     '        "<a href=\\"%1\\">%1</a> "\n'
     '        "for information on some projects in which you can participate."\n'
     '        "<br /><br />"\n'
     '        "If you need more information or documentation, then a visit to "\n'
     '        "<a href=\\"%2\\">%2</a> "\n'
     '        "will provide you with what you need.</html>",\n',
     '    join->setText(i18n("<html>"\n'
     '        "Kuaternity is a solo, non-profit project and does not accept donations."\n'
     '        "<br /><br />"\n'
     '        "Every application in this desktop is a KDE application, so the best "\n'
     '        "way to help Kuaternity is to help KDE itself. You do not have to be "\n'
     '        "a software developer to do that. You can join the national teams that "\n'
     '        "translate program interfaces. You can provide graphics, themes, "\n'
     '        "sounds, and improved documentation. You decide!"\n'
     '        "<br /><br />"\n'
     '        "Visit "\n'
     '        "<a href=\\"%1\\">%1</a> "\n'
     '        "for information on some projects in which you can participate."\n'
     '        "<br /><br />"\n'
     '        "If you need more information or documentation, then a visit to "\n'
     '        "<a href=\\"%2\\">%2</a> "\n'
     '        "will provide you with what you need.</html>",\n')
# ---- 0006: the "Support" tab ---------------------------------------------
# Upstream tab asks for money.  In the Kuaternity dialog it states plainly
# that there are no Kuaternity donations and points at KDE e.V. instead.
edit(rel,
     '    support->setText(i18n("<html>"\n'
     '        "KDE software is and will always be available free of charge, however creating it is not free.<br /><br />"\n'
     '        "To support development the KDE community has formed the KDE e.V., a non-profit organization "\n'
     '        "legally founded in Germany. KDE e.V. represents the KDE community in legal and financial matters. "\n'
     '        "See <a href=\\"%1\\">%1</a>"\n'
     '        " for information on KDE e.V.<br /><br />"\n'
     '        "KDE benefits from many kinds of contributions, including financial. "\n'
     '        "We use the funds to reimburse members and others for expenses "\n'
     '        "they incur when contributing. Further funds are used for legal "\n'
     '        "support and organizing conferences and meetings. <br /> <br />"\n'
     '        "We would like to encourage you to support our efforts with a "\n'
     '        "financial donation, using one of the ways described at "\n'
     '        "<a href=\\"%2\\">%2</a>."\n'
     '        "<br /><br />Thank you very much in advance for your support.</html>",\n',
     '    support->setText(i18n("<html>"\n'
     '        "Kuaternity is a solo, non-profit project and does not accept donations. "\n'
     '        "There is nothing to pay for here, and Kuaternity has no donation page."\n'
     '        "<br /><br />"\n'
     '        "If you would like to support open-source desktop software, please join and "\n'
     '        "help KDE instead. KDE software is and will always be available free of "\n'
     '        "charge, however creating it is not free. To support development the KDE "\n'
     '        "community has formed the KDE e.V., a non-profit organization legally "\n'
     '        "founded in Germany. KDE e.V. represents the KDE community in legal and "\n'
     '        "financial matters. See <a href=\\"%1\\">%1</a> for information on KDE e.V."\n'
     '        "<br /><br />"\n'
     '        "KDE benefits from many kinds of contributions, including financial. "\n'
     '        "The funds reimburse members and others for expenses they incur when "\n'
     '        "contributing, and they pay for legal support and community events. "\n'
     '        "Anything you can give goes to KDE, using one of the ways described at "\n'
     '        "<a href=\\"%2\\">%2</a>."\n'
     '        "<br /><br />Thank you very much in advance for supporting KDE.</html>",\n')
edit(rel, '        "Software can always be improved, and the KDE team is ready to "',
     '        "Software can always be improved, and the Kuaternity team is ready to "')
edit(rel, '        "KDE has a bug tracking system. Visit "',
     '        "Kuaternity uses the KDE bug tracking system. Visit "')
edit(rel, 'tabWidget->addTab(about, i18nc("About KDE","&About"));',
     'tabWidget->addTab(about, i18nc("About Kuaternity","&About"));')
edit(rel, 'tabWidget->addTab(join, i18n("&Join KDE"));',
     'tabWidget->addTab(join, i18n("&Join Kuaternity"));')
edit(rel, 'tabWidget->addTab(support, i18n("&Support KDE"));',
     'tabWidget->addTab(support, i18n("&Support Kuaternity"));')

# ---- rename collateral: DOM exception constants -----------------------------
# rename_kqt.py prefixes every leading-Q identifier (Q[A-Z] -> KQ...), which
# wrongly renamed the W3C DOM exception constant QUOTA_EXCEEDED_ERR.  It is a
# DOM constant, not a Qt type: restore it in the khtml/dom enum, the switch
# labels and the JavaScript-visible DOMString name.  The un-renamed lut table
# in kjs_dom.cpp (inside a comment block the lexer copies verbatim) already
# spells DOM::DOMException::QUOTA_EXCEEDED_ERR.
edit("khtml/dom/dom_exception.h",
     "        KQUOTA_EXCEEDED_ERR = 22, ///< @since 4.5.2",
     "        QUOTA_EXCEEDED_ERR = 22, ///< @since 4.5.2")
edit("khtml/dom/dom_node.cpp",
     "    case KQUOTA_EXCEEDED_ERR:\n"
     "        return DOMString( \"KQUOTA_EXCEEDED_ERR\" );",
     "    case QUOTA_EXCEEDED_ERR:\n"
     "        return DOMString( \"QUOTA_EXCEEDED_ERR\" );")
# rename_kqt.py renamed every PLATFORM(QT) use in khtml/kjs to PLATFORM(KQT),
# which the wtf macro turns into WTF_PLATFORM_KQT, but khtml/CMakeLists.txt
# still defines the old WTF_PLATFORM_QT.  Rename the definition to match the
# renamed uses, otherwise the whole Qt branch of the WebCore platform layer
# (KQMatrix m_transform, <KQMatrix> includes) compiles out.
edit("khtml/CMakeLists.txt",
     "add_definitions(-DWTF_PLATFORM_QT)",
     "add_definitions(-DWTF_PLATFORM_KQT)")

# ---- install the canonical FindKQt4.cmake ------------------------------------
# rename_kqt.py path-renames Qt4Macros.cmake -> KQt4Macros.cmake (a word
# starting with "Qt"), but FindQt4.cmake keeps its name (the word starts with
# "F"), so the cmake/modules install list still references the stale upstream
# FindQt4.cmake and the canonical FindKQt4.cmake written above is never
# installed.  Without it, any out-of-tree consumer (kactivities, kde-workspace,
# ...) that does find_package(Qt4/KQt4) fails on a clean install.
# ---- install the canonical FindKQt4.cmake ------------------------------------
# rename_kqt.py path-renames Qt4Macros.cmake -> KQt4Macros.cmake (a word
# starting with "Qt"), but FindQt4.cmake keeps its name (the word starts with
# "F"), so the cmake/modules install list still references the stale upstream
# FindQt4.cmake and the canonical FindKQt4.cmake written above is never
# installed.  Without it, any out-of-tree consumer (kactivities, kde-workspace,
# ...) that does find_package(Qt4/KQt4) fails on a clean install.
edit("cmake/modules/CMakeLists.txt",
     "               FindQt4.cmake\n",
     "               FindKQt4.cmake\n")

# ---- optional exported tool targets ------------------------------------------
# kdelibs only exports the tools that were actually built.  Kuaternity gutted
# kdoctools (meinproc4) and never built kauth-policy-gen, so the unconditional
# get_target_property() queries in FindKDE4Internal.cmake abort the configure of
# every out-of-tree consumer with "called with non-existent target".  Guard each
# lookup with if(TARGET ...); consumers that need the missing tool simply get an
# empty variable, exactly as if the optional subdirectory had never existed.
edit("cmake/modules/FindKDE4Internal.cmake",
     "   get_target_property(_importedConfigurations  ${KDE4_TARGET_PREFIX}kconfig_compiler IMPORTED_CONFIGURATIONS )\n"
     "   list(GET _importedConfigurations 0 _firstConfig)\n"
     "\n"
     "   if(NOT WINCE)\n"
     "   get_target_property(KDE4_KCFGC_EXECUTABLE             ${KDE4_TARGET_PREFIX}kconfig_compiler    LOCATION_${_firstConfig})\n"
     "   get_target_property(KDE4_MEINPROC_EXECUTABLE          ${KDE4_TARGET_PREFIX}meinproc4           LOCATION_${_firstConfig})\n"
     "   else(NOT WINCE)\n"
     "    set(KDE4_KCFGC_EXECUTABLE             ${HOST_BINDIR}/${CMAKE_CFG_INTDIR}/kconfig_compiler )\n"
     "    set(KDE4_MEINPROC_EXECUTABLE          ${HOST_BINDIR}/${CMAKE_CFG_INTDIR}/meinproc4 )\n"
     "   endif(NOT WINCE)\n"
     "   get_target_property(KDE4_KAUTH_POLICY_GEN_EXECUTABLE  ${KDE4_TARGET_PREFIX}kauth-policy-gen    LOCATION_${_firstConfig})\n"
     "   get_target_property(KDE4_MAKEKDEWIDGETS_EXECUTABLE    ${KDE4_TARGET_PREFIX}makekdewidgets      LOCATION_${_firstConfig})\n",
     "   if(TARGET ${KDE4_TARGET_PREFIX}kconfig_compiler)\n"
     "   get_target_property(_importedConfigurations  ${KDE4_TARGET_PREFIX}kconfig_compiler IMPORTED_CONFIGURATIONS )\n"
     "   list(GET _importedConfigurations 0 _firstConfig)\n"
     "\n"
     "   if(NOT WINCE)\n"
     "   get_target_property(KDE4_KCFGC_EXECUTABLE             ${KDE4_TARGET_PREFIX}kconfig_compiler    LOCATION_${_firstConfig})\n"
     "   else(NOT WINCE)\n"
     "    set(KDE4_KCFGC_EXECUTABLE             ${HOST_BINDIR}/${CMAKE_CFG_INTDIR}/kconfig_compiler )\n"
     "   endif(NOT WINCE)\n"
     "   endif(TARGET ${KDE4_TARGET_PREFIX}kconfig_compiler)\n"
     "\n"
     "   if(TARGET ${KDE4_TARGET_PREFIX}meinproc4 AND NOT WINCE)\n"
     "   get_target_property(KDE4_MEINPROC_EXECUTABLE          ${KDE4_TARGET_PREFIX}meinproc4           LOCATION_${_firstConfig})\n"
     "   endif(TARGET ${KDE4_TARGET_PREFIX}meinproc4 AND NOT WINCE)\n"
     "\n"
     "   if(TARGET ${KDE4_TARGET_PREFIX}kauth-policy-gen)\n"
     "   get_target_property(KDE4_KAUTH_POLICY_GEN_EXECUTABLE  ${KDE4_TARGET_PREFIX}kauth-policy-gen    LOCATION_${_firstConfig})\n"
     "   endif(TARGET ${KDE4_TARGET_PREFIX}kauth-policy-gen)\n"
     "\n"
     "   if(TARGET ${KDE4_TARGET_PREFIX}makekdewidgets)\n"
     "   get_target_property(KDE4_MAKEKDEWIDGETS_EXECUTABLE    ${KDE4_TARGET_PREFIX}makekdewidgets      LOCATION_${_firstConfig})\n"
     "   endif(TARGET ${KDE4_TARGET_PREFIX}makekdewidgets)\n")

# ---- I: persist window/dock layout across restarts -----------------------
# KMainWindow::closeEvent only flushed auto-saved layout conditionally
# (when the 500 ms settingsTimer happened to be armed), so a dock/panel
# toggle made shortly before closing was lost: on next restart
# applyMainWindowSettings()/restoreState() found no usable "State" entry and
# the docks (Dolphin F4 terminal, F7 Folders panel) came back visible.  Flush
# unconditionally whenever autosave is enabled so saveMainWindowSettings() +
# sync() always reaches dolphinrc["MainWindow"] on close.
edit("kdeui/widgets/kmainwindow.cpp",
     "    if (d->settingsTimer && d->settingsTimer->isActive()) {\n"
     "        d->settingsTimer->stop();\n"
     "        saveAutoSaveSettings();\n"
     "    }\n",
     "    if (d->autoSaveSettings) {\n"
     "        saveAutoSaveSettings();\n"
     "    }\n")

print("scratch modifications applied")
