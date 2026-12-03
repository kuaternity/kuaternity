#!/usr/bin/env python3
"""Deterministic scratch-tree modifications for the kde-runtime Phase 3C build.

Run INSIDE the kuaternity-dev container.  Baseline is a pristine tarball
extract + scripts/rename_kqt.py; this script adds only the Kuaternity
compatibility/rebrand changes that become packages/kde-runtime/patches/*.patch.
"""
from pathlib import Path
import re

ROOT = Path("/tmp/krt-work/kde-runtime-17.08.3")


def edit(rel, old, new, count=1):
    p = ROOT / rel
    s = p.read_text()
    n = s.count(old)
    if n < count:
        raise SystemExit(f"MISSING in {rel}: {old[:90]!r} (found {n}, want {count})")
    p.write_text(s.replace(old, new, count if count else -1))


# ---- 0001: CMake 4.x minimum-version hygiene --------------------------------
# CMake 4.5 rejects cmake_minimum_required(VERSION 2.8.9); only the top-level
# CMakeLists.txt carries a minimum version in this tree.
edit("CMakeLists.txt", "cmake_minimum_required(VERSION 2.8.9)",
     "cmake_minimum_required(VERSION 3.10)")
for q in list(ROOT.rglob("CMakeLists.txt")) + list(ROOT.rglob("*.cmake")):
    s = q.read_text()
    s2 = re.sub(r"cmake_minimum_required\(VERSION (?:2\.[0-9]+(?:\.[0-9]+)?)(?: FATAL_ERROR)?\)",
                "cmake_minimum_required(VERSION 3.10)", s)
    if s2 != s:
        q.write_text(s2)

# KDE 4 has many plain test executables that do not honour KDE4_BUILD_TESTS.
# Guard every test subdirectory with the option we pass as OFF.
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

# ---- 0001: optional dependencies that the build environment lacks ----------
# KDeclarative comes from kdelibs (libkdeclarative) and IS installed by
# kuaternity-kdelibs, but keeping the feature OPTIONAL means a configure without
# it still succeeds.  The declarativeimports add_subdirectory is guarded by
# if(KDeclarative_FOUND) below.
edit("CMakeLists.txt",
     'set_package_properties(KDeclarative PROPERTIES DESCRIPTION "KDE Declarative (KQML) support from kdelibs"\n'
     '                       URL "http://www.kde.org"\n'
     '                       TYPE REQUIRED\n'
     '                       PURPOSE "Required by corebindingsplugin (org.kde.plasma.core)"\n'
     '                      )',
     'set_package_properties(KDeclarative PROPERTIES DESCRIPTION "KDE Declarative (KQML) support from kdelibs"\n'
     '                       URL "http://www.kde.org"\n'
     '                       TYPE OPTIONAL\n'
     '                       PURPOSE "Required by corebindingsplugin (org.kde.plasma.core)"\n'
     '                      )')
# No Qt4 libattica is available for Kuaternity; the attica subdirectory is
# already guarded by if(LIBATTICA_FOUND).
edit("CMakeLists.txt",
     'set_package_properties(LibAttica PROPERTIES DESCRIPTION "A library to access Open Collaboration Service providers"\n'
     '                       URL "https://projects.kde.org/attica"\n'
     '                       TYPE REQUIRED\n'
     '                       PURPOSE "Attica is needed for the Get Hot New Stuff support"\n'
     '                      )',
     'set_package_properties(LibAttica PROPERTIES DESCRIPTION "A library to access Open Collaboration Service providers"\n'
     '                       URL "https://projects.kde.org/attica"\n'
     '                       TYPE OPTIONAL\n'
     '                       PURPOSE "Attica is needed for the Get Hot New Stuff support"\n'
     '                      )')

# ---- 0001: gutted subdirectories --------------------------------------------
# drkonqi's reportassistantpages_bugzilla.cpp renders its bugzilla form with
# KWebView (kdewebkit), which was gutted from Kqt/kdelibs.  Skip the whole
# crash reporter rather than porting the web form; the desktop does not need
# it and it is only added through macro_optional_add_subdirectory().
edit("CMakeLists.txt", "macro_optional_add_subdirectory(drkonqi)",
     'message(STATUS "Kuaternity: drkonqi disabled (needs gutted kdewebkit KWebView)")')
# doc/ is the handbook tree: it needs the DocBook XSL toolchain and meinproc4,
# both gutted from Kuaternity (kdelibs kdoctools).  Gate it on WITH_KDOCTOOLS.
edit("CMakeLists.txt", "macro_optional_add_subdirectory(doc)",
     "if(WITH_KDOCTOOLS)\n"
     "  macro_optional_add_subdirectory(doc)\n"
     "else(WITH_KDOCTOOLS)\n"
     '  message(STATUS "Kuaternity: DocBook toolchain gutted; skipping doc")\n'
     "endif(WITH_KDOCTOOLS)")
edit("CMakeLists.txt", 'find_package(KDE4 4.9.95 REQUIRED)\n',
     'find_package(KDE4 4.9.95 REQUIRED)\n'
     'option(WITH_KDOCTOOLS "Build the DocBook toolchain (needs DocBook DTD/XSL)" OFF)\n')

# The plasma/ subtree is built in two halves:
#   * declarativeimports  -> the QML1 import plugins the Plasma 4 panel applets
#     load at runtime: org.kde.plasma.core, org.kde.plasma.components,
#     org.kde.plasma.graphicswidgets, org.kde.plasma.graphicslayouts,
#     org.kde.qtextracomponents, org.kde.draganddrop, org.kde.dirmodel,
#     org.kde.runnermodel, org.kde.locale, org.kde.plasma.extras.
#     kqt 4.8.7-4 re-enabled KQtScript + KQtDeclarative and kuaternity-kdelibs
#     installs libplasma.so.3 + libkdeclarative, so this half builds again and
#     is REQUIRED: without it plasma-desktop reports
#     `module "org.kde.plasma.core" is not installed` for the panel
#     pager / tasks / systemtray QML (red "X" placeholder icons).
#   * scriptengines       -> the Plasma applet script engines.  The kernel
#     javascript engine is the Python 2/PyKDE4 leftover, but the *declarative*
#     engine (plasma_appletscript_declarative.so) is what loads every QML1
#     `X-Plasma-API=declarativeappletscript` applet.  Without it the systemtray
#     shows red "X" for org.kde.notifications and notifier (Device Notifier),
#     and showActivityManager cannot instantiate either.  It needs only
#     KQtScript + KQtDeclarative + libplasma, all of which are available.
#   * containments, kpart, tools, remotewidgetshelper -> gutted: the
#     panel/desktop containments live in kde-workspace (26 installed
#     containment files), kpart/tools need the gutted kdewebkit stack, and
#     remotewidgetshelper needs KQCA2 (not built).
edit("CMakeLists.txt", "add_subdirectory(plasma)",
     "# Kuaternity: keep plasma/ but build only declarativeimports +\n"
     "# scriptengines (see the plasma/CMakeLists.txt edit below).\n"
     "add_subdirectory(plasma)\n")

# Keep declarativeimports and scriptengines from the plasma/ subtree.
edit("plasma/CMakeLists.txt",
     "add_subdirectory(containments)\n"
     "add_subdirectory(declarativeimports)\n"
     "add_subdirectory(kpart)\n"
     "add_subdirectory(remotewidgetshelper)\n"
     "add_subdirectory(scriptengines)\n"
     "add_subdirectory(tools)",
     "# Kuaternity: build declarativeimports + scriptengines only.  The\n"
     "# panel/desktop containments live in kde-workspace (kde-workspace ships 26\n"
     "# containment files), kpart/tools need the gutted kdewebkit stack, and\n"
     "# remotewidgetshelper needs KQCA2.\n"
     "# declarativeimports provides the QML1 import plugins the Plasma 4 panel\n"
     "# applets load at runtime:\n"
     "#   org.kde.plasma.core, org.kde.plasma.components,\n"
     "#   org.kde.plasma.graphicswidgets, org.kde.plasma.graphicslayouts,\n"
     "#   org.kde.qtextracomponents, org.kde.draganddrop, org.kde.dirmodel,\n"
     "#   org.kde.runnermodel, org.kde.locale, org.kde.plasma.extras.\n"
     "# scriptengines provides plasma_appletscript_declarative.so, the engine\n"
     "# that instantiates the QML1 notifications/notifier/showActivityManager\n"
     "# applets (their packages are QML, not per-applet .so plugins).\n"
     "if(KDeclarative_FOUND)\n"
     "  add_subdirectory(declarativeimports)\n"
     "  if(KQT_QTDECLARATIVE_LIBRARY AND KQT_QTSCRIPT_LIBRARY)\n"
     "    add_subdirectory(scriptengines)\n"
     "  else(KQT_QTDECLARATIVE_LIBRARY AND KQT_QTSCRIPT_LIBRARY)\n"
     '    message(STATUS "Kuaternity: scriptengines skipped (KQtScript/KQtDeclarative missing)")\n'
     "  endif(KQT_QTDECLARATIVE_LIBRARY AND KQT_QTSCRIPT_LIBRARY)\n"
     "else(KDeclarative_FOUND)\n"
     '  message(STATUS "Kuaternity: declarativeimports/scriptengines skipped (no KDeclarative from kdelibs)")\n'
     "endif(KDeclarative_FOUND)\n")

# KQt installs the QtUiTools header as <KQtUiTools/KQUiLoader>; the rename
# script turned the upstream bare <QUiLoader> into <KQUiLoader>, which is not
# on the default include path.  The script engine's loadui() helper is the
# only consumer.
for _f in ("plasma/scriptengines/javascript/plasmoid/declarativeappletscript.cpp",
           "plasma/scriptengines/javascript/plasmoid/simplejavascriptapplet.cpp"):
    edit(_f, "#include <KQUiLoader>", "#include <KQtUiTools/KQUiLoader>")

# libplasma is deliberately built without Plasma::WebView (kdelibs drops
# plasma/widgets/webview.cpp because KQtWebKit is gutted), but the simple
# javascript UI loader still instantiates it.  Remove the WebView ctor and
# use the plain GraphicsWidget ctor for the (upstream-typoed) mapping.
edit("plasma/scriptengines/javascript/simplebindings/uiloader.cpp",
     "#include <Plasma/WebView>\n",
     "")
edit("plasma/scriptengines/javascript/simplebindings/uiloader.cpp",
     "KQGraphicsWidget *createWebView(KQGraphicsWidget *parent) { return new Plasma::WebView(parent); }\n",
     "")
edit("plasma/scriptengines/javascript/simplebindings/uiloader.cpp",
     '    m_widgetCtors.insert("WebView", createWebView);\n'
     '    m_widgetCtors.insert("GraphicsWidget", createWebView);\n',
     '    // Kuaternity: Plasma::WebView is not built (no KQtWebKit).\n'
     '    m_widgetCtors.insert("GraphicsWidget", createGraphicsWidget);\n')

# ---- 0001: legacy qt4_automoc()/add_library() QML import plugin targets -----
# Upstream kde-runtime 17.08.3 builds the QML1 import plugins (and plasmaextra-
# components) with the plain Qt 4 pattern:
#     qt4_automoc(${foo_SRCS})
#     add_library(fooplugin SHARED ${foo_SRCS})
# Stock Qt 4.8's QT4_AUTOMOC macro creates moc rules for `#include "foo.moc"`
# includes, but Kuaternity maps qt4_automoc to kdelibs' KQT4_AUTOMOC, which only
# recognises the renamed `.kmoc` spelling (scripts/rename_kqt.py rewrites
# #include <foo.moc> to <foo.kmoc> but leaves the quoted
# #include "foo_p.moc" spelling alone).  Every source that still includes
# "foo_p.moc" therefore failed with
#     fatal error: foo_p.moc: No such file or directory
# kde4_add_library() instead registers an automoc4 target which is handed the
# matching <name>.h / <name>_p.h headers and generates those .moc files, so
# switch the six affected plugin targets over.
_AUTOMOC_TARGETS = (
    ("plasma/declarativeimports/core/CMakeLists.txt",
     "corebindingsplugin", "corebindings_SRCS"),
    ("plasma/declarativeimports/graphicslayouts/CMakeLists.txt",
     "graphicslayoutsbindingsplugin", "graphicslayoutsbindings_SRCS"),
    ("plasma/declarativeimports/graphicswidgets/CMakeLists.txt",
     "graphicswidgetsbindingsplugin", "graphicswidgetsbindings_SRCS"),
    ("plasma/declarativeimports/qtextracomponents/CMakeLists.txt",
     "qtextracomponentsplugin", "qtextracomponents_SRCS"),
    ("plasma/declarativeimports/plasmacomponents/CMakeLists.txt",
     "plasmacomponentsplugin", "plasmacomponents_SRCS"),
    ("plasma/declarativeimports/plasmaextracomponents/CMakeLists.txt",
     "plasmaextracomponentsplugin", "plasmaextracomponents_SRCS"),
)
for _cm, _target, _srcs in _AUTOMOC_TARGETS:
    _var = "${" + _srcs + "}"
    edit(_cm, "qt4_automoc(" + _var + ")\n", "")
    edit(_cm, "add_library(" + _target + " SHARED " + _var + ")",
         "kde4_add_library(" + _target + " MODULE " + _var + ")")

# ---- 0001: graphicswidgets needs Plasma::WebView (gutted with kdewebkit) ------
# org.kde.plasma.graphicswidgets is required by the Plasma 4 systemtray and the
# showActivityManager applet, but its plugin also registers Plasma::WebView -
# and kdelibs does not build plasma/widgets/webview.cpp at all (it needs the
# gutted KQtWebKit).  Register only the widget types libplasma really exports
# and drop the WebView lines instead of pulling kdewebkit back in.
edit("plasma/declarativeimports/graphicswidgets/graphicswidgetsbindingsplugin.cpp",
     "#include <Plasma/WebView>\n",
     "#include <Plasma/WebView>  // Kuaternity: kept - kdelibs still installs the\n"
     "                                // header, but plasma/widgets/webview.cpp is not\n"
     "                                // compiled (needs the gutted KQtWebKit), so the\n"
     "                                // WebView type is NOT registered below.\n")
edit("plasma/declarativeimports/graphicswidgets/graphicswidgetsbindingsplugin.cpp",
     "    qmlRegisterType<Plasma::WebView>(uri, 0, 1, \"WebView\");\n",
     "    // Kuaternity: Plasma::WebView is not available (kdelibs gutted kdewebkit),\n"
     "    // so the WebView type is not registered.\n")

print("scratch modifications applied")

# ---- 0002: restore QUIET keyword collateral from rename_kqt.py -------------
for q in list(ROOT.rglob("*.cmake")) + list(ROOT.rglob("CMakeLists.txt")):
    s = q.read_text()
    s2 = re.sub(r"\bKQUIETLY\b", "QUIETLY", s)
    s2 = re.sub(r"\bKQUIET\b", "QUIET", s2)
    if s2 != s:
        q.write_text(s2)

print("quiet restoration applied")

# ---- 0003: D-Bus QtTypeName annotation names ---------------------------------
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

# ---- 0003: repair root-level forwarding includes ------------------------------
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
    "KQtConcurrentMap": "KQtCore/KQtConcurrentMap",
    "KQtConcurrentFilter": "KQtCore/KQtConcurrentFilter",
}
for p in ROOT.rglob("*"):
    if p.suffix not in (".h", ".cpp"):
        continue
    s = p.read_text(encoding="utf-8", errors="surrogateescape")
    out = s
    for old, new in include_map.items():
        out = out.replace(f"#include <{old}>", f"#include <{new}>")
    if out != s:
        p.write_text(out, encoding="utf-8", errors="surrogateescape")

# ---- knewstuff3 (libattica) callers -----------------------------------------
# kdelibs skips knewstuff3 because no Qt4 libattica exists, so
# <knewstuff3/downloaddialog.h> is not installed and KDE4_KNEWSTUFF3_LIBS is
# empty.  The upload helper is already guarded by LIBATTICA_FOUND; guard the
# khotnewstuff4 download-dialog tool the same way (it has no other purpose).
edit("knewstuff/CMakeLists.txt",
     "set(khotnewstuff_SRCS khotnewstuff.cpp )\n"
     "kde4_add_executable(khotnewstuff4 ${khotnewstuff_SRCS})\n"
     "target_link_libraries(khotnewstuff4 ${KDE4_KNEWSTUFF3_LIBS} ${KDE4_KDECORE_LIBS} \n"
     "                                    ${KDE4_KDEUI_LIBS} ${KQT4_QTCORE_LIBRARY})\n"
     "install(TARGETS khotnewstuff4 ${INSTALL_TARGETS_DEFAULT_ARGS} )\n"
     "install( FILES khotnewstuff.knsrc DESTINATION  ${CONFIG_INSTALL_DIR} )\n",
     "if(LIBATTICA_FOUND)\n"
     "  set(khotnewstuff_SRCS khotnewstuff.cpp )\n"
     "  kde4_add_executable(khotnewstuff4 ${khotnewstuff_SRCS})\n"
     "  target_link_libraries(khotnewstuff4 ${KDE4_KNEWSTUFF3_LIBS} ${KDE4_KDECORE_LIBS} \n"
     "                                      ${KDE4_KDEUI_LIBS} ${KQT4_QTCORE_LIBRARY})\n"
     "  install(TARGETS khotnewstuff4 ${INSTALL_TARGETS_DEFAULT_ARGS} )\n"
     "  install( FILES khotnewstuff.knsrc DESTINATION  ${CONFIG_INSTALL_DIR} )\n"
     "endif(LIBATTICA_FOUND)\n"
     "# Kuaternity: libattica unavailable; khotnewstuff4 (knewstuff3 download\n"
     "# dialog) is disabled.\n")

# The icon-theme and emoticons KCMs open a KNS3::DownloadDialog from a button.
# Stub the two slot bodies out instead of pulling knewstuff3 back in.
def _stub_function(rel, signature, note):
    p = ROOT / rel
    lines = p.read_text().splitlines(keepends=True)
    idx = next((k for k, ln in enumerate(lines) if signature in ln), None)
    if idx is None:
        raise SystemExit(f"MISSING function {signature!r} in {rel}")
    j = idx + 1
    while "{" not in lines[j]:
        j += 1
    depth, k = 0, j
    while True:
        depth += lines[k].count("{") - lines[k].count("}")
        if depth == 0:
            break
        k += 1
    body = "    // Kuaternity: " + note + "\n"
    lines[idx + 1:k + 1] = ["{\n", body, "}\n"]
    p.write_text("".join(lines))

edit("kcontrol/icons/iconthemes.cpp",
     "#include <knewstuff3/downloaddialog.h>\n", "")
edit("kcontrol/icons/CMakeLists.txt",
     "target_link_libraries(kcm_icons ${KDE4_KIO_LIBS} ${KDE4_KNEWSTUFF3_LIBS})",
     "target_link_libraries(kcm_icons ${KDE4_KIO_LIBS})")
_stub_function("kcontrol/icons/iconthemes.cpp",
               "void IconThemesConfig::getNewTheme()",
               "knewstuff3 (libattica) unavailable; the Get New Themes dialog is disabled.")

edit("kcontrol/emoticons/emoticonslist.cpp",
     "#include <KNS3/DownloadDialog>\n", "")
edit("kcontrol/emoticons/CMakeLists.txt",
     "target_link_libraries(kcm_emoticons ${KDE4_KDEUI_LIBS} ${KDE4_KPARTS_LIBS} ${KDE4_KNEWSTUFF3_LIBS} ${KDE4_KEMOTICONS_LIBRARY})",
     "target_link_libraries(kcm_emoticons ${KDE4_KDEUI_LIBS} ${KDE4_KPARTS_LIBS} ${KDE4_KEMOTICONS_LIBRARY})")
_stub_function("kcontrol/emoticons/emoticonslist.cpp",
               "void EmoticonList::getNewStuff()",
               "knewstuff3 (libattica) unavailable; the Get New Emoticons dialog is disabled.")

# ---- htmlthumbnail needs gutted kdewebkit ------------------------------------
# htmlcreator.cpp renders with KQWebFrame from KQtWebKit.  Kdelibs skips
# kdewebkit, so KDE4_KDEWEBKIT_LIBS is empty; guard the plugin the same way.
edit("kioslave/thumbnail/CMakeLists.txt",
     "if(NOT WINCE)\n"
     "set(htmlthumbnail_PART_SRCS htmlcreator.cpp)",
     "if(NOT WINCE AND KQT_QTWEBKIT_FOUND)\n"
     "set(htmlthumbnail_PART_SRCS htmlcreator.cpp)")
edit("kioslave/thumbnail/CMakeLists.txt",
     "install(TARGETS htmlthumbnail DESTINATION ${PLUGIN_INSTALL_DIR})\n"
     "endif(NOT WINCE)",
     "install(TARGETS htmlthumbnail DESTINATION ${PLUGIN_INSTALL_DIR})\n"
     "endif(NOT WINCE AND KQT_QTWEBKIT_FOUND)")

# ---- phonon kmediaplayer bare link name --------------------------------------
# renamedlgplugins/audio links the bare name "kmediaplayer", which worked on
# distro systems where /usr/lib was an implicit search dir.  Kuaternity installs
# libkmediaplayer.so into /opt/kuaternity/lib, which is only on the link line
# via the full paths FindKDE4Internal exports.  Link the absolute path.
edit("renamedlgplugins/audio/CMakeLists.txt",
     "target_link_libraries(renaudioplugin  ${KDE4_KIO_LIBS} kmediaplayer )",
     "target_link_libraries(renaudioplugin  ${KDE4_KIO_LIBS} ${KDE4_LIB_INSTALL_DIR}/libkmediaplayer.so )")

print("dbus annotation and root-include repairs applied")