#!/usr/bin/env python3
"""Deterministic scratch-tree modifications for the kde-workspace Phase 4A build.

Run INSIDE the kuaternity-dev container.  Baseline is a pristine tarball
extract + scripts/rename_kqt.py; this script adds only the Kuaternity
compatibility/gutting changes that become
packages/kde-workspace/patches/*.patch.

kdelibs 4.14.38-7 now builds libplasma, libkdeclarative and kross again
(kqt 4.8.7-2 re-enabled KQtScript + KQtDeclarative), so kde-workspace keeps
plasma-desktop, its panel/taskbar/kickoff/systemtray applets and kwin
scripting.  What still has to be gutted explicitly:
  * kdm (a display manager is XEPHYR/XDM agnostic in v1.0)
  * doc/, freespacenotifier
  * knewstuff3 "Get New ..." dialogs (kdelibs cannot build knewstuff3
    without a Qt4 libattica)
  * appmenu (its kdbusimporter.h unconditionally includes DBusMenuQt)
  * KWin's Aurorae QML decoration engine and the OpenGL 1.x compositor path
"""
import re
from pathlib import Path

ROOT = Path("/tmp/kws-work/kde-workspace-4.11.22")


def _read(p):
    # Some kde-workspace files (translations, docs) are latin-1, not UTF-8.
    return p.read_text(encoding="utf-8", errors="surrogateescape")


def _write(p, s):
    p.write_text(s, encoding="utf-8", errors="surrogateescape")


def edit(rel, old, new, count=1):
    p = ROOT / rel
    s = _read(p)
    n = s.count(old)
    if n < count:
        raise SystemExit(f"MISSING in {rel}: {old[:90]!r} (found {n}, want {count})")
    _write(p, s.replace(old, new, count if count else -1))


def rewrite(rel, fn):
    p = ROOT / rel
    s = _read(p)
    s2 = fn(s)
    if s2 != s:
        _write(p, s2)


# ---- A: CMake 4.x minimum-version hygiene ---------------------------------
for p in sorted(ROOT.rglob("CMakeLists.txt")) + sorted(ROOT.rglob("*.cmake")):
    rewrite(str(p.relative_to(ROOT)),
            lambda s: re.sub(r"cmake_minimum_required\(VERSION (?:2\.[0-9]+(?:\.[0-9]+)?)(?: FATAL_ERROR)?\)",
                             "cmake_minimum_required(VERSION 3.10)", s))

# KDE 4 has many plain test executables that do not honour KDE4_BUILD_TESTS.
# FIXME/CRITICAL: kwin/opengltest is NOT a test - it installs the
# kwin_opengl_test helper that CompositingPrefs::detect() execs on *every* kwin
# startup.  When it is missing, findExe() returns "", KQProcess::execute("")
# fails, mEnableDirectRendering becomes false and KWin exports
# LIBGL_ALWAYS_INDIRECT=1 - which makes every glXCreateContextAttribsARB() call
# request an indirect context.  Modern Mesa (24+) rejects that with
# GLX_BAD_VALUE, so GlxBackend::initRenderingContext() fails and compositing is
# disabled on real hardware ("Could not initialize rendering context").
for p in sorted(ROOT.rglob("CMakeLists.txt")):
    rewrite(str(p.relative_to(ROOT)), lambda s: re.sub(
        r"^([ \t]*)(add_subdirectory\s*\(\s*[^)]*test[^)]*\s*\)[ \t]*)$",
        lambda m: m.group(0) if "opengltest" in m.group(2) else (
            f"{m.group(1)}if(KDE4_BUILD_TESTS)\n{m.group(1)}{m.group(2)}\n"
            f"{m.group(1)}endif(KDE4_BUILD_TESTS)"),
        s, flags=re.M))

# ---- A0: CMake 4 no longer pulls in the Check modules transitively ----------
# KDE 4 configured fine when CMake injected these from other modules; CMake 4
# requires explicit includes.  Including them in the top-level directory makes
# them available to every subdirectory.
for p in sorted(ROOT.rglob("CMakeLists.txt")):
    s = _read(p)
    if "check_function_exists" in s or "check_symbol_exists" in s \
            or "check_struct_member" in s or "check_library_exists" in s \
            or "check_include_files" in s or "check_c_source_runs" in s \
            or "check_type_size" in s or "check_cxx_source_compiles" in s:
        includes = [
            "include(CheckFunctionExists)", "include(CheckSymbolExists)",
            "include(CheckStructMember)", "include(CheckLibraryExists)",
            "include(CheckIncludeFiles)", "include(CheckCSourceRuns)",
            "include(CheckTypeSize)", "include(CheckCXXSourceCompiles)",
        ]
        missing = [i for i in includes if i not in s]
        if missing:
            _write(p, s.rstrip("\n") + "\n\n"
                  + "# Kuaternity: CMake 4 needs explicit Check module includes.\n"
                  + "\n".join(missing) + "\n")

# ---- B: restore QUIET keyword collateral from rename_kqt.py ---------------
def restore_quiet(s):
    s = re.sub(r"\bKQUIETLY\b", "QUIETLY", s)
    return re.sub(r"\bKQUIET\b", "QUIET", s)


for p in sorted(ROOT.rglob("*.cmake")) + sorted(ROOT.rglob("CMakeLists.txt")):
    rewrite(str(p.relative_to(ROOT)), restore_quiet)

# ---- C: top level CMakeLists: optional deps, gutting, Kuaternity defines ---
edit("CMakeLists.txt",
     'set_package_properties(Strigi PROPERTIES DESCRIPTION "Desktop indexing and search support"\n'
     '                       URL "http://strigi.sourceforge.net"\n'
     '                       TYPE REQUIRED\n'
     '                      )',
     'set_package_properties(Strigi PROPERTIES DESCRIPTION "Desktop indexing and search support"\n'
     '                       URL "http://strigi.sourceforge.net"\n'
     '                       TYPE OPTIONAL\n'
     '                      )')
edit("CMakeLists.txt",
     'set_package_properties(DBusMenuQt PROPERTIES DESCRIPTION "Support for notification area menus via the DBusMenu protocol"\n'
     '                       URL "https://launchpad.net/libdbusmenu-qt"\n'
     '                       TYPE REQUIRED\n'
     '                      )',
     'set_package_properties(DBusMenuQt PROPERTIES DESCRIPTION "Support for notification area menus via the DBusMenu protocol"\n'
     '                       URL "https://launchpad.net/libdbusmenu-qt"\n'
     '                       TYPE OPTIONAL\n'
     '                      )')
edit("CMakeLists.txt",
     'set_package_properties(KQImageBlitz PROPERTIES DESCRIPTION "An image effects library"\n'
     '                       URL "http://sourceforge.net/projects/qimageblitz"\n'
     '                       TYPE REQUIRED\n'
     '                      )',
     'set_package_properties(KQImageBlitz PROPERTIES DESCRIPTION "An image effects library"\n'
     '                       URL "http://sourceforge.net/projects/qimageblitz"\n'
     '                       TYPE OPTIONAL\n'
     '                      )')

# Disk space warnings and DocBook documentation are not part of v1.0.
edit("CMakeLists.txt",
     "   macro_optional_add_subdirectory(solid-actions-kcm)\n"
     "   macro_optional_add_subdirectory(kstartupconfig)\n"
     "   macro_optional_add_subdirectory(freespacenotifier)\n",
     "   macro_optional_add_subdirectory(solid-actions-kcm)\n"
     "   macro_optional_add_subdirectory(kstartupconfig)\n")
edit("CMakeLists.txt",
     "   # data\n   macro_optional_add_subdirectory(doc)\n",
     "   # data: kdoctools/DocBook is gutted in Kuaternity\n"
     '   message(STATUS "Kuaternity: DocBook toolchain gutted; skipping doc/")\n')

# kdm is a display manager; the v1.0 session is started by startkde (or any
# XEPHYR/XDM/Xinit session) and ksmserver's own screenlocker.
edit("CMakeLists.txt",
     "   if(X11_Xau_FOUND AND X11_Xdmcp_FOUND)\n"
     "      macro_optional_add_subdirectory( kdm )\n"
     "   else(X11_Xau_FOUND AND X11_Xdmcp_FOUND)\n"
     '      message(STATUS "Xau lib or Xdmcp lib was missing. kdm will not compile")\n'
     "   endif(X11_Xau_FOUND AND X11_Xdmcp_FOUND)\n",
     '   message(STATUS "Kuaternity: kdm gutted; the X11 session is display-manager agnostic")\n')

# appmenu cannot be built without DBusMenuQt (kdbusimporter.h derives from
# DBusMenuImporter unconditionally).
edit("CMakeLists.txt",
     "      macro_optional_add_subdirectory(appmenu)\n",
     "")

edit("CMakeLists.txt",
     "add_definitions(-DDISABLE_NEPOMUK_LEGACY)\n",
     "add_definitions(-DDISABLE_NEPOMUK_LEGACY)\n"
     "# kdelibs cannot build knewstuff3 (no Qt4 libattica), so every\n"
     "# \"Get New ...\" download dialog becomes a no-op.\n"
     "add_definitions(-DKUATERNITY_NO_KNEWSTUFF3=1)\n")

# ---- D: KWin: OpenGL 1.x off by default, Aurorae off by default -----------
# CMake 4 rejects *-NOTFOUND variables used in include/link lines, so guard the
# optional DBusMenuQt / QtWebKit variables the same way kdelibs does.
edit("plasma/generic/dataengines/statusnotifieritem/CMakeLists.txt",
     "include_directories(${DBUSMENUQT_INCLUDE_DIR})\n",
     "if(DBUSMENUQT_INCLUDE_DIR)\n  include_directories(${DBUSMENUQT_INCLUDE_DIR})\n"
     "endif(DBUSMENUQT_INCLUDE_DIR)\n")
edit("plasma/generic/dataengines/statusnotifieritem/CMakeLists.txt",
     "target_link_libraries(plasma_engine_statusnotifieritem ${KDE4_KDEUI_LIBS} ${KDE4_PLASMA_LIBS} ${DBUSMENUQT_LIBRARIES})",
     "target_link_libraries(plasma_engine_statusnotifieritem ${KDE4_KDEUI_LIBS} ${KDE4_PLASMA_LIBS})\n"
     "if(DBUSMENUQT_LIBRARIES)\n"
     "  target_link_libraries(plasma_engine_statusnotifieritem ${DBUSMENUQT_LIBRARIES})\n"
     "endif(DBUSMENUQT_LIBRARIES)")
edit("libs/ksysguard/processui/CMakeLists.txt",
     "target_link_libraries(processui ${KDE4_KDEUI_LIBS} ${KQT_QTSCRIPT_LIBRARY} ${KQT_QTWEBKIT_LIBRARY} processcore)",
     "target_link_libraries(processui ${KDE4_KDEUI_LIBS} ${KQT_QTSCRIPT_LIBRARY} processcore)\n"
     "if(KQT_QTWEBKIT_LIBRARY)\n"
     "  target_link_libraries(processui ${KQT_QTWEBKIT_LIBRARY})\n"
     "endif(KQT_QTWEBKIT_LIBRARY)")
# Strigi is not part of Kuaternity, so the font-installer analyzer plugin goes.
edit("kcontrol/kfontinst/CMakeLists.txt", "    add_subdirectory( strigi-analyzer )\n",
     '    message(STATUS "Kuaternity: Strigi gutted; skipping kfontinst strigi-analyzer")\n')
edit("kwin/CMakeLists.txt",
     'OPTION(KWIN_BUILD_OXYGEN "Enable building of default decoration Oxygen" ON)\n',
     'OPTION(KWIN_BUILD_OXYGEN "Enable building of default decoration Oxygen" ON)\n'
     'OPTION(KWIN_BUILD_AURORAE "Enable building of the Aurorae QML decoration engine" OFF)\n'
     '# Kuaternity: keep fixed-function OpenGL 1.x (desktop GL compatibility\n'
     '# profile) compiled in as a runtime fallback alongside the GLSL 2.0/3.1\n'
     '# scene (SceneOpenGL2).  Wayland and OpenGL ES 2.0 stay disabled.\n'
     'OPTION(KWIN_BUILD_OPENGL_1_COMPOSITING "Enable support for OpenGL 1.x" ON)\n')
edit("kwin/clients/CMakeLists.txt",
     "add_subdirectory( aurorae )\n",
     "if(KWIN_BUILD_AURORAE)\nadd_subdirectory( aurorae )\n"
     'else(KWIN_BUILD_AURORAE)\nmessage(STATUS "Kuaternity: Aurorae QML decoration gutted; using Oxygen")\n'
     "endif(KWIN_BUILD_AURORAE)\n")

# ---- ShowActivityManager: remove it from every shipped entry point ---------
# org.kde.showActivityManager is a QML1 declarativeappletscript plasmoid that
# is not usable on this stack (its main.qml fails to instantiate), so a fresh
# session renders a red "X" broken-widget icon on the panel.  Do not only drop
# it from the default panel layout: plasma-desktop's config update script
# `addShowActivitiesManagerPlasmoid.js` re-adds it to every panel that has a
# launcher, and an existing ~/.kde/share/config/plasma-desktop-appletsrc keeps
# its old Applets entry.  Stop shipping the applet package, its .desktop
# service and the update script entirely.
edit("plasma/desktop/shell/data/layouts/org.kde.plasma-desktop.defaultPanel/contents/layout.js",
     'panel.addWidget("org.kde.showActivityManager")\n',
     '')
edit("plasma/desktop/applets/CMakeLists.txt",
     "add_subdirectory(showActivityManager)\n",
     "")
edit("plasma/desktop/shell/configupdates/CMakeLists.txt",
     "install(FILES systray-to-notifications-widget.js\n"
     "              addShowActivitiesManagerPlasmoid.js\n"
     "              set-hidden-single-vd-pager.js\n"
     "        DESTINATION ${DATA_INSTALL_DIR}/plasma-desktop/updates/ )",
     "install(FILES systray-to-notifications-widget.js\n"
     "              set-hidden-single-vd-pager.js\n"
     "        DESTINATION ${DATA_INSTALL_DIR}/plasma-desktop/updates/ )")

# ---- Keep the Notifications + Device Notifier applets enabled --------------
# Both are QML1 declarativeappletscript packages (plasma/generic/applets/
# notifications and plasma/generic/applets/devicenotifier); the systemtray
# adds them as `org.kde.notifications` and `notifier`.  They do NOT produce a
# plasma_applet_*.so of their own: they are loaded by the Plasma declarative
# script engine (plasma_appletscript_declarative.so, built by kde-runtime).
# Keep both add_subdirectory lines in the generic applets CMakeLists.
_applets_cmake = "plasma/generic/applets/CMakeLists.txt"
_s = _read(ROOT / _applets_cmake)
for _applet in ("devicenotifier", "notifications"):
    _s = re.sub(rf"^[ \t]*#[ \t]*add_subdirectory\(\s*{_applet}\s*\)[ \t]*$",
                f"add_subdirectory({_applet})", _s, flags=re.M)
    if f"add_subdirectory({_applet})" not in _s:
        _s = _s.replace("add_subdirectory(quicklaunch)\n",
                        f"add_subdirectory(quicklaunch)\nadd_subdirectory({_applet})\n", 1)
_write(ROOT / _applets_cmake, _s)

# ---- D1: explicit qt4_generate_moc() output names --------------------------
# The rename turned the ".moc" suffix of these explicit macro calls into ".kmoc",
# while the matching quoted #include "foo.moc" in the source stayed untouched;
# restore the ".moc" spelling so the generated file name matches.
for p in sorted(ROOT.rglob("CMakeLists.txt")):
    s = _read(p)
    s2 = re.sub(r"(qt4_generate_moc\(\s*\S+\s+\$\{[A-Za-z_]+\}/\S+)\.kmoc\)",
                r"\1.moc)", s)
    if s2 != s:
        _write(p, s2)

# ---- D3: oxygenhelper null-pointer comparison ------------------------------
# X11's None is 0L; comparing it against an uchar* is invalid C++ in this
# toolchain (KDE 4 relied on the compiler accepting it).
edit("libs/oxygen/oxygenhelper.cpp", "if( data == None || n != 1 )",
     "if( data == NULL || n != 1 )")

# ---- D3b: knewstuff3 imported target links ---------------------------------
# kdelibs did not build knewstuff3 (no Qt4 libattica), so the imported target
# KDE4__knewstuff3 does not exist.  Blank the variables FindKDE4Internal
# derives from it; every "Get New ..." code path is already neutered by
# KUATERNITY_NO_KNEWSTUFF3.
edit("CMakeLists.txt", "add_subdirectory(libs)",
     "set(KDE4_KNEWSTUFF3_LIBS \"\")\n"
     "set(KDE4_KNEWSTUFF3_LIBRARY \"\")\n"
     "add_subdirectory(libs)")

# ---- D3: D-Bus QtTypeName annotation keys mangled by the rename ------------
# qdbusxml2cpp only recognises the original annotation names.  The generated
# value types keep their KQ spelling.
for p in sorted(ROOT.rglob("*.xml")):
    s = _read(p)
    s2 = s.replace("com.trolltech.KQtDBus.KQtTypeName", "com.trolltech.QtDBus.QtTypeName")
    if s2 != s:
        _write(p, s2)

# ---- D2: qguiplatformplugin_kde class/base-class name collision ------------
# rename_kqt.py renames both the derived class and Qt's own
# QGuiPlatformPlugin base to KQGuiPlatformPlugin, which makes the declaration
# inherit from itself.  Give the plugin's own class a distinct name.
edit("qguiplatformplugin_kde/qguiplatformplugin_kde.cpp",
     "class KQGuiPlatformPlugin : public KQGuiPlatformPlugin",
     "class KQKdeGuiPlatformPlugin : public KQGuiPlatformPlugin")
edit("qguiplatformplugin_kde/qguiplatformplugin_kde.cpp",
     "    KQGuiPlatformPlugin()\n",
     "    KQKdeGuiPlatformPlugin()\n")
edit("qguiplatformplugin_kde/qguiplatformplugin_kde.cpp",
     "        return KQGuiPlatformPlugin::platformHint(hint);",
     "        return KQGuiPlatformPlugin::platformHint(hint);")
edit("qguiplatformplugin_kde/qguiplatformplugin_kde.cpp",
     "KQ_EXPORT_PLUGIN2(KQGuiPlatformPlugin, KQGuiPlatformPlugin)",
     "KQ_EXPORT_PLUGIN2(KQKdeGuiPlatformPlugin, KQGuiPlatformPlugin)")

# ---- E: knewstuff3 "Get New ..." dialogs ----------------------------------
# kwin/kcmkwin/kwintabbox: the remaining caller body.
edit("kwin/kcmkwin/kwintabbox/main.cpp",
     "void KWinTabBoxConfig::slotGHNS()\n{\n"
     '    KQPointer<KNS3::DownloadDialog> downloadDialog = new KNS3::DownloadDialog("kwinswitcher.knsrc", this);\n'
     "    if (downloadDialog->exec() == KDialog::Accepted) {\n"
     "        if (!downloadDialog->changedEntries().isEmpty()) {\n"
     "            initLayoutLists();\n"
     "        }\n"
     "    }\n"
     "    delete downloadDialog;\n"
     "}\n",
     "void KWinTabBoxConfig::slotGHNS()\n{\n"
     "    // Kuaternity: knewstuff3/libattica unavailable; nothing to download.\n"
     "}\n")

# kcontrol/randr is gutted together with kephal's XRandR 1.2 backend (see the
# PKGBUILD note about XRANDR_1_2_FOUND=FALSE).  startkde still sources the
# standalone krandrstartup helper, so install that script even though the KCM
# and tray application stay disabled.
edit("kcontrol/CMakeLists.txt", "add_subdirectory( randr )\n",
     'message(STATUS "Kuaternity: kcontrol/randr gutted (XRandr 1.2 backend)")\n'
     "if( X11_Xrandr_FOUND )\n"
     "   install(PROGRAMS ${CMAKE_CURRENT_SOURCE_DIR}/randr/krandrstartup DESTINATION ${BIN_INSTALL_DIR})\n"
     "endif( X11_Xrandr_FOUND )\n")
# A missing krandrstartup must not abort the whole session: dash exits a
# non-interactive shell when a '.' source target cannot be found.
edit("startkde.cmake", ". krandrstartup\n",
     "if command -v krandrstartup >/dev/null 2>&1; then\n"
     "    . krandrstartup\n"
     "fi\n")

# kde4-config --path qtplugins only knows the KDE4 plugin directory.  KQt's
# own plugins (notably the KQSQLITE driver used by kactivitymanagerd) live in
# kqmake's KQT_INSTALL_PLUGINS directory, so add it to the Qt plugin search
# path that KQt consumers actually read.
edit("startkde.cmake",
     "KQT_PLUGIN_PATH=${KQT_PLUGIN_PATH+$KQT_PLUGIN_PATH:}`kde4-config --path qtplugins`\n"
     "export KQT_PLUGIN_PATH\n",
     "KQT_PLUGIN_PATH=${KQT_PLUGIN_PATH+$KQT_PLUGIN_PATH:}`kde4-config --path qtplugins`\n"
     "_kqt_qt_plugins=`kqmake -query KQT_INSTALL_PLUGINS 2>/dev/null`\n"
     "if [ -n \"$_kqt_qt_plugins\" ]; then\n"
     "    KQT_PLUGIN_PATH=${KQT_PLUGIN_PATH+$KQT_PLUGIN_PATH:}$_kqt_qt_plugins\n"
     "fi\n"
     "unset _kqt_qt_plugins\n"
     "export KQT_PLUGIN_PATH\n")
# kdelibs 4.14.38 skips knewstuff3 because there is no Qt4 libattica in the
# Kuaternity repository, so guard every use behind KUATERNITY_NO_KNEWSTUFF3.
# KWin's "Get New Effects/Scripts" buttons (same libattica story).
edit("kwin/kcmkwin/kwincompositing/main.cpp", "#include <KNS3/DownloadDialog>",
     "#ifndef KUATERNITY_NO_KNEWSTUFF3\n#include <KNS3/DownloadDialog>\n#endif")
edit("kwin/kcmkwin/kwincompositing/main.cpp",
     "void KWinCompositingConfig::slotGHNS()\n{\n"
     '    KQPointer<KNS3::DownloadDialog> downloadDialog = new KNS3::DownloadDialog("kwineffect.knsrc", this);\n'
     "    if (downloadDialog->exec() == KDialog::Accepted) {\n"
     "        if (!downloadDialog->changedEntries().isEmpty()) {\n"
     "            initEffectSelector();\n"
     "        }\n"
     "    }\n"
     "    delete downloadDialog;\n"
     "}\n",
     "void KWinCompositingConfig::slotGHNS()\n{\n"
     "    // Kuaternity: knewstuff3/libattica unavailable; nothing to download.\n"
     "}\n")
edit("kwin/kcmkwin/kwinscripts/module.cpp", "#include <KNS3/DownloadDialog>",
     "#ifndef KUATERNITY_NO_KNEWSTUFF3\n#include <KNS3/DownloadDialog>\n#endif")
edit("kwin/kcmkwin/kwinscripts/module.cpp",
     "void Module::slotGHNSClicked()\n{\n"
     '    KQPointer<KNS3::DownloadDialog> downloadDialog = new KNS3::DownloadDialog("kwinscripts.knsrc", this);\n'
     "    if (downloadDialog->exec() == KDialog::Accepted) {\n"
     "        if (!downloadDialog->changedEntries().isEmpty()) {\n"
     "            updateListViewContents();\n"
     "        }\n"
     "    }\n"
     "    delete downloadDialog;\n"
     "}\n",
     "void Module::slotGHNSClicked()\n{\n"
     "    // Kuaternity: knewstuff3/libattica unavailable; nothing to download.\n"
     "}\n")

# ---- D4: leftover missing-header repairs and API/compat fixes --------------
# Kqt no longer ships qplatformdefs.h.
edit("kcontrol/fonts/fonts.cpp", "#include <qplatformdefs.h>\n", "")
edit("ksplash/ksplashx/qcolor_p.cpp", "#include \"qplatformdefs.h\"\n", "")

# <linux/joystick.h> must be included directly.  The historic
# "#undef __STRICT_ANSI__ ... #define __STRICT_ANSI__" dance pushes the kernel
# headers through their __EXPORTED_HEADERS__ path and then makes a later
# <type_traits> emit "redefinition of std::__is_integral_helper<__int128>".
edit("kcontrol/hardware/joystick/joydevice.h",
     "#undef __STRICT_ANSI__\n#include <linux/joystick.h>\n#define __STRICT_ANSI__\n",
     "#include <linux/joystick.h>\n")

# fontconfig moved its FreeType helpers into <fcfreetype.h>.
edit("kcontrol/kfontinst/lib/Fc.h", "#include <fontconfig/fontconfig.h>",
     "#include <fontconfig/fontconfig.h>\n#include <fontconfig/fcfreetype.h>")

# KQBool comparison: contains() now returns KQBool, not an int.
s = ROOT / "khotkeys/libkhotkeysprivate/windows_helper/window_selection_rules.cpp"
if s.exists():
    t = _read(s)
    t2 = t.replace("return str1_P.contains( str2_P ) > 0;", "return str1_P.contains( str2_P );")
    if t2 != t:
        _write(s, t2)

# ---- D4: leftover missing-header repairs -----------------------------------
# <KNS3/...> (libattica) and the capitalized <KQUiLoader> forwarding header,
# neither of which Kqt/kdelibs provides.
for p in sorted(ROOT.rglob("*.cpp")) + sorted(ROOT.rglob("*.h")):
    s = _read(p)
    s2 = s.replace("#include <KQUiLoader>", "#include <KQtUiTools/KQUiLoader>")
    s2 = re.sub(r'^#include <KNS3/(\w+?)(?:\.h)?>$',
                lambda m: f"#ifndef KUATERNITY_NO_KNEWSTUFF3\n"
                          f"#include <KNS3/{m.group(1)}.h>\n#endif",
                s2, flags=re.M)
    if s2 != s:
        _write(p, s2)

KNS_INCLUDES = [
    ("kcontrol/input/xcursor/themepage.cpp", "knewstuff3/downloaddialog.h"),
    ("kcontrol/colors/colorscm.cpp", "knewstuff3/downloaddialog.h"),
    ("kcontrol/colors/colorscm.cpp", "knewstuff3/uploaddialog.h"),
    ("kcontrol/desktoptheme/kcmdesktoptheme.cpp", "knewstuff3/downloaddialog.h"),
    ("kcontrol/style/kcmstyle.cpp", "knewstuff3/downloaddialog.h"),
    ("ksysguard/gui/Workspace.cpp", "knewstuff3/downloaddialog.h"),
    ("plasma/desktop/shell/activitymanager/activitymanager.cpp", "knewstuff3/downloaddialog.h"),
    ("plasma/generic/wallpapers/image/image.cpp", "knewstuff3/downloaddialog.h"),
    ("ksplash/kcm/installer.cpp", "knewstuff3/downloaddialog.h"),
]
for rel, hdr in KNS_INCLUDES:
    edit(rel, f"#include <{hdr}>",
         f"#ifndef KUATERNITY_NO_KNEWSTUFF3\n#include <{hdr}>\n#endif")

# image.cpp's wallpaper configuration declares a KQWeakPointer<KNS3::DownloadDialog>.
edit("plasma/generic/wallpapers/image/image.h",
     "namespace KNS3 {\n    class DownloadDialog;\n}\n",
     "#ifndef KUATERNITY_NO_KNEWSTUFF3\nnamespace KNS3 {\n    class DownloadDialog;\n}\n#endif\n")
edit("plasma/generic/wallpapers/image/image.h",
     "        KQWeakPointer<KNS3::DownloadDialog> m_newStuffDialog;\n",
     "#ifndef KUATERNITY_NO_KNEWSTUFF3\n        KQWeakPointer<KNS3::DownloadDialog> m_newStuffDialog;\n#endif\n")

# Turn the remaining KNS3 call sites into no-ops.
edit("kcontrol/input/xcursor/themepage.cpp",
     "void ThemePage::getNewClicked()\n{\n"
     '    KNS3::DownloadDialog dialog("xcursor.knsrc", this);\n'
     "    if (dialog.exec()) {\n"
     "        KNS3::Entry::List list = dialog.changedEntries();\n"
     "        if (list.count() > 0)\n"
     "            model->refreshList();\n"
     "    }\n"
     "}\n",
     "void ThemePage::getNewClicked()\n{\n"
     "    // Kuaternity: knewstuff3/libattica unavailable; nothing to download.\n"
     "}\n")
edit("kcontrol/colors/colorscm.cpp",
     "void KColorCm::on_schemeKnsButton_clicked()\n{\n"
     '    KNS3::DownloadDialog dialog("colorschemes.knsrc", this);\n'
     "    dialog.exec();\n"
     "    if ( ! dialog.changedEntries().isEmpty() )\n"
     "    {\n"
     "        populateSchemeList();\n"
     "    }\n"
     "}\n",
     "void KColorCm::on_schemeKnsButton_clicked()\n{\n"
     "    // Kuaternity: knewstuff3/libattica unavailable; nothing to download.\n"
     "}\n")
edit("kcontrol/colors/colorscm.cpp",
     "void KColorCm::on_schemeKnsUploadButton_clicked()\n{\n"
     "    if (schemeList->currentItem() != NULL)\n"
     "    {\n",
     "void KColorCm::on_schemeKnsUploadButton_clicked()\n{\n"
     "    // Kuaternity: knewstuff3/libattica unavailable; nothing to upload.\n"
     "#ifndef KUATERNITY_NO_KNEWSTUFF3\n"
     "    if (schemeList->currentItem() != NULL)\n"
     "    {\n")
edit("kcontrol/colors/colorscm.cpp",
     "        // upload\n"
     '        KNS3::UploadDialog dialog("colorschemes.knsrc", this);\n'
     "        dialog.setUploadFile(KUrl(path) );\n"
     "        dialog.exec();\n"
     "    }\n"
     "}\n",
     "        // upload\n"
     '        KNS3::UploadDialog dialog("colorschemes.knsrc", this);\n'
     "        dialog.setUploadFile(KUrl(path) );\n"
     "        dialog.exec();\n"
     "    }\n"
     "#endif\n"
     "}\n")
edit("kcontrol/desktoptheme/kcmdesktoptheme.cpp",
     "void KCMDesktopTheme::getNewThemes()\n{\n"
     '    KNS3::DownloadDialog dialog("plasma-themes.knsrc", this);\n'
     "    dialog.exec();\n"
     "    KNS3::Entry::List entries = dialog.changedEntries();\n"
     "\n"
     "    if (entries.size() > 0) {\n"
     "        loadDesktopTheme();\n"
     "    }\n"
     "}\n",
     "void KCMDesktopTheme::getNewThemes()\n{\n"
     "    // Kuaternity: knewstuff3/libattica unavailable; nothing to download.\n"
     "}\n")
edit("ksysguard/gui/Workspace.cpp",
     "void Workspace::getHotNewWorksheet()\n{\n"
     '    KNS3::DownloadDialog dialog("ksysguard.knsrc");\n'
     "    if( dialog.exec() == KQDialog::Rejected )\n"
     "        return;\n"
     "\n"
     "    KNS3::Entry::List entries = dialog.installedEntries();\n"
     "    foreach(KNS3::Entry entry, entries) {\n"
     "        if(!entry.installedFiles().isEmpty()) {\n"
     "            KQString filename = entry.installedFiles().first();\n"
     "            restoreWorkSheet(filename, true);\n"
     "        }\n"
     "    }\n"
     "}\n",
     "void Workspace::getHotNewWorksheet()\n{\n"
     "    // Kuaternity: knewstuff3/libattica unavailable; nothing to download.\n"
     "}\n")
edit("plasma/desktop/shell/activitymanager/activitymanager.cpp",
     'void ActivityManager::downloadActivityScripts()\n{\n'
     '    KNS3::DownloadDialog *dialog = new KNS3::DownloadDialog( "activities.knsrc", 0 );\n'
     '    connect(dialog, SIGNAL(accepted()), this, SIGNAL(activityTypeActionsChanged()));\n'
     '    connect(dialog, SIGNAL(accepted()), dialog, SLOT(deleteLater()));\n'
     "    dialog->show();\n"
     "}\n",
     "void ActivityManager::downloadActivityScripts()\n{\n"
     "    // Kuaternity: knewstuff3/libattica unavailable; nothing to download.\n"
     "}\n")
edit("plasma/generic/wallpapers/image/image.cpp",
     "void Image::getNewWallpaper()\n{\n"
     "    if (!m_newStuffDialog) {\n"
     '        m_newStuffDialog = new KNS3::DownloadDialog( "wallpaper.knsrc", m_configWidget );\n'
     '        connect(m_newStuffDialog.data(), SIGNAL(accepted()), SLOT(newStuffFinished()));\n'
     "    }\n"
     "    m_newStuffDialog.data()->show();\n"
     "}\n",
     "void Image::getNewWallpaper()\n{\n"
     "    // Kuaternity: knewstuff3/libattica unavailable; nothing to download.\n"
     "}\n")
edit("ksplash/kcm/installer.cpp",
     "void SplashInstaller::slotNew()\n{\n"
     '  KNS3::DownloadDialog dialog("ksplash.knsrc", this);\n'
     "  dialog.exec();\n"
     "  if (!dialog.changedEntries().isEmpty())\n"
     "    readThemesList();\n"
     "}\n",
     "void SplashInstaller::slotNew()\n{\n"
     "  // Kuaternity: knewstuff3/libattica unavailable; nothing to download.\n"
     "}\n")

# ---- F: root-level KQt forwarding include repair (kdelibs 0007 pattern) ---
ROOT_FORWARDS = {
    "KQtDBus": "KQtDBus/KQtDBus",
    "KQtDebug": "KQtCore/qdebug.h",
    "KQtAlgorithms": "KQtCore/qalgorithms.h",
    "KQtCore": "KQtCore/KQtCore",
    "KQtTest": "KQtTest/KQtTest",
    "KQtConcurrentRun": "KQtCore/KQtConcurrentRun",
}
for p in sorted(ROOT.rglob("*.cpp")) + sorted(ROOT.rglob("*.h")):
    rewrite(str(p.relative_to(ROOT)), lambda s, p=p: re.sub(
        r"^#include <(KQt[A-Za-z0-9_]*)>",
        lambda m: (f"#include <{ROOT_FORWARDS[m.group(1)]}>"
                   if m.group(1) in ROOT_FORWARDS else m.group(0)),
        s, flags=re.M))

# ---- G: post-90% build fixes (GCC 16 / gutted deps / rename collateral) -----

# G1: systemtray linked ${KQT_LIBRARIES}, a variable only the stock FindQt4.cmake
# defines (the rename turned ${QT_LIBRARIES} into ${KQT_LIBRARIES}).  Link the
# individual modules explicitly.  The applet derives from KQDeclarativeItem, so
# KQtDeclarative (and KQtScript, which it builds on) must be on the link line.
edit("plasma/generic/applets/systemtray/CMakeLists.txt",
     "target_link_libraries(plasma_applet_systemtray\n"
     "    ${KQT_LIBRARIES}\n",
     "target_link_libraries(plasma_applet_systemtray\n"
     "    ${KQT_QTCORE_LIBRARY}\n"
     "    ${KQT_QTGUI_LIBRARY}\n"
     "    ${KQT_QTDBUS_LIBRARY}\n"
     "    ${KQT_QTNETWORK_LIBRARY}\n"
     "    ${KQT_QTSVG_LIBRARY}\n"
     "    ${KQT_QTSCRIPT_LIBRARY}\n"
     "    ${KQT_QTDECLARATIVE_LIBRARY}\n")

# G2: statusnotifieritem: DBusMenuQt is optional.  Without it DBusMenuImporter
# is an incomplete type, so every importer use has to disappear instead of
# merely losing the library from the link line.
edit("plasma/generic/dataengines/statusnotifieritem/CMakeLists.txt",
     "if(DBUSMENUQT_LIBRARIES)\n"
     "  target_link_libraries(plasma_engine_statusnotifieritem ${DBUSMENUQT_LIBRARIES})\n"
     "endif(DBUSMENUQT_LIBRARIES)\n",
     "if(DBUSMENUQT_LIBRARIES)\n"
     "  add_definitions(-DHAVE_DBUSMENUQT)\n"
     "  target_link_libraries(plasma_engine_statusnotifieritem ${DBUSMENUQT_LIBRARIES})\n"
     "endif(DBUSMENUQT_LIBRARIES)\n")

edit("plasma/generic/dataengines/statusnotifieritem/statusnotifieritemsource.h",
     "class KIconLoader;\n\nclass DBusMenuImporter;",
     "class KIconLoader;\nclass KQMenu;\n\nclass DBusMenuImporter;")

edit("plasma/generic/dataengines/statusnotifieritem/statusnotifieritemsource.cpp",
     "#include <dbusmenuimporter.h>\n"
     "#ifndef DBUSMENUQT_VERSION\n"
     "// DBUSMENUQT_VERSION was introduced in DBusMenuQt 0.4.0\n"
     "#define DBUSMENUQT_VERSION 0x000305\n"
     "#endif\n"
     "\n"
     "class PlasmaDBusMenuImporter : public DBusMenuImporter\n"
     "{\n",
     "#ifdef HAVE_DBUSMENUQT\n"
     "#include <dbusmenuimporter.h>\n"
     "#ifndef DBUSMENUQT_VERSION\n"
     "// DBUSMENUQT_VERSION was introduced in DBusMenuQt 0.4.0\n"
     "#define DBUSMENUQT_VERSION 0x000305\n"
     "#endif\n"
     "\n"
     "class PlasmaDBusMenuImporter : public DBusMenuImporter\n"
     "{\n")
edit("plasma/generic/dataengines/statusnotifieritem/statusnotifieritemsource.cpp",
     "private:\n"
     "    KIconLoader *m_iconLoader;\n"
     "};\n"
     "\n"
     "StatusNotifierItemSource::StatusNotifierItemSource",
     "private:\n"
     "    KIconLoader *m_iconLoader;\n"
     "};\n"
     "#endif // HAVE_DBUSMENUQT\n"
     "\n"
     "StatusNotifierItemSource::StatusNotifierItemSource")
edit("plasma/generic/dataengines/statusnotifieritem/statusnotifieritemsource.cpp",
     "        //Menu\n"
     "        if (!m_menuImporter) {\n",
     "        //Menu\n"
     "#ifdef HAVE_DBUSMENUQT\n"
     "        if (!m_menuImporter) {\n")
edit("plasma/generic/dataengines/statusnotifieritem/statusnotifieritemsource.cpp",
     "                }\n"
     "            }\n"
     "        }\n"
     "    }\n"
     "\n"
     "    checkForUpdate();",
     "                }\n"
     "            }\n"
     "        }\n"
     "#endif // HAVE_DBUSMENUQT\n"
     "    }\n"
     "\n"
     "    checkForUpdate();")
edit("plasma/generic/dataengines/statusnotifieritem/statusnotifieritemsource.cpp",
     "void StatusNotifierItemSource::contextMenuReady()\n"
     "{\n"
     "#if DBUSMENUQT_VERSION < 0x000400\n",
     "void StatusNotifierItemSource::contextMenuReady()\n"
     "{\n"
     "#ifdef HAVE_DBUSMENUQT\n"
     "#if DBUSMENUQT_VERSION < 0x000400\n")
edit("plasma/generic/dataengines/statusnotifieritem/statusnotifieritemsource.cpp",
     "    disconnect(m_menuImporter, SIGNAL(menuReadyToBeShown()), this, SLOT(contextMenuReady()));\n"
     "#endif\n"
     "    emit contextMenuReady(m_menuImporter->menu());\n"
     "}\n",
     "    disconnect(m_menuImporter, SIGNAL(menuReadyToBeShown()), this, SLOT(contextMenuReady()));\n"
     "#endif\n"
     "    emit contextMenuReady(m_menuImporter->menu());\n"
     "#else\n"
     "    emit contextMenuReady(0);\n"
     "#endif // HAVE_DBUSMENUQT\n"
     "}\n")
edit("plasma/generic/dataengines/statusnotifieritem/statusnotifieritemsource.cpp",
     "    if (m_menuImporter) {\n"
     "    #if DBUSMENUQT_VERSION >= 0x000400\n",
     "#ifdef HAVE_DBUSMENUQT\n"
     "    if (m_menuImporter) {\n"
     "    #if DBUSMENUQT_VERSION >= 0x000400\n")
edit("plasma/generic/dataengines/statusnotifieritem/statusnotifieritemsource.cpp",
     "        KQMetaObject::invokeMethod(menu, \"aboutToShow\");\n"
     "    #endif\n"
     "    } else {\n",
     "        KQMetaObject::invokeMethod(menu, \"aboutToShow\");\n"
     "    #endif\n"
     "    } else\n"
     "#endif // HAVE_DBUSMENUQT\n"
     "    {\n")

# G3: KWin GLX context: GLXContext is a pointer, and GCC 16 rejects the
# integer literals that X11's None/0 used to stand in for.
edit("kwin/glxbackend.cpp", "    , ctx(None)\n", "    , ctx(NULL)\n")
edit("kwin/glxbackend.cpp", "        ctx = 0;\n", "        ctx = NULL;\n")

# G4: GCC 16 bool/pointer strictness: KQString::contains() returns KQBool and
# KQRegExp::indexIn() returns -1 on no match.
edit("libs/taskmanager/task.cpp",
     "    if (id1.contains(id2) > 0)\n"
     "        return true;\n"
     "\n"
     "    if (id2.contains(id1) > 0)\n",
     "    if (id1.contains(id2))\n"
     "        return true;\n"
     "\n"
     "    if (id2.contains(id1))\n")
edit("plasma/generic/dataengines/weather/ions/bbcukmet/ion_bbcukmet.cpp",
     '       if (line.contains("<p class=\\"response\\">") > 0) {',
     '       if (line.contains("<p class=\\"response\\">")) {')
edit("plasma/generic/dataengines/weather/ions/bbcukmet/ion_bbcukmet.cpp",
     '       if (line.contains("There are no forecasts matching") > 0) {',
     '       if (line.contains("There are no forecasts matching")) {')
edit("plasma/generic/dataengines/weather/ions/bbcukmet/ion_bbcukmet.cpp",
     '            if (grabURL.indexIn(line.trimmed()) > 0) {',
     '            if (grabURL.indexIn(line.trimmed()) != -1) {')
edit("plasma/generic/dataengines/weather/ions/bbcukmet/ion_bbcukmet.cpp",
     '       if (line.contains("<div class=\\"line\\">") > 0) {',
     '       if (line.contains("<div class=\\"line\\">")) {')

# G5: qimageblitz is not part of Kuaternity (it is a Qt4-era add-on that would
# drag an un-isolated Qt4 back in); the logout curtain keeps its fade without
# the two optional Blitz filters.
edit("ksmserver/curtaineffect.cpp", "\n#include <qimageblitz.h>\n", "\n")
edit("ksmserver/curtaineffect.cpp",
     "    Blitz::intensity(image, -0.4);\n    Blitz::grayscale(image);\n", "")

# G6: KQtWebKit is gutted.  The ksysguard scripting helper only used the web
# view to render the generated HTML and to inject the script object; rewrite it
# on top of KQTextBrowser so the ProcessObject -> desktop-file action plumbing
# (which does not need WebKit) stays available.
edit("libs/ksysguard/processui/scripting.cpp",
     "#include <KQWebView>\n#include <KQWebFrame>\n",
     "#include <KQTextBrowser>\n")
edit("libs/ksysguard/processui/scripting.cpp",
     "        ScriptingHtmlDialog(KQWidget *parent) : KDialog(parent) {\n"
     "            setButtons( KDialog::Close );\n"
     "            setButtonGuiItem( KDialog::Close, KStandardGuiItem::close() );\n"
     "            setDefaultButton( KDialog::Close );\n"
     "            setEscapeButton( KDialog::Close );\n"
     "            setMainWidget(&m_webView);\n"
     "            (void)minimumSizeHint(); //Force the dialog to be laid out now\n"
     "            layout()->setContentsMargins(0,0,0,0);\n"
     "            m_webView.settings()->setOfflineStoragePath(KQString());\n"
     "            m_webView.settings()->setOfflineWebApplicationCachePath(KQString());\n"
     "            m_webView.settings()->setObjectCacheCapacities(0,0,0);\n"
     "            m_webView.settings()->setAttribute(KQWebSettings::PluginsEnabled, false);\n"
     "            m_webView.settings()->setAttribute(KQWebSettings::DeveloperExtrasEnabled, false);\n"
     "            m_webView.page()->setNetworkAccessManager(NULL); //Disable talking to remote servers\n"
     "            m_webView.page()->mainFrame()->setScrollBarPolicy(KQt::Horizontal, KQt::ScrollBarAsNeeded);\n"
     "            m_webView.page()->mainFrame()->setScrollBarPolicy(KQt::Vertical, KQt::ScrollBarAsNeeded);\n"
     "        }\n"
     "        KQWebView *webView() {\n"
     "            return &m_webView;\n"
     "        }\n"
     "    protected:\n"
     "        KQWebView m_webView;\n"
     "};\n",
     "        ScriptingHtmlDialog(KQWidget *parent) : KDialog(parent) {\n"
     "            setButtons( KDialog::Close );\n"
     "            setButtonGuiItem( KDialog::Close, KStandardGuiItem::close() );\n"
     "            setDefaultButton( KDialog::Close );\n"
     "            setEscapeButton( KDialog::Close );\n"
     "            setMainWidget(&m_browser);\n"
     "            (void)minimumSizeHint(); //Force the dialog to be laid out now\n"
     "            layout()->setContentsMargins(0,0,0,0);\n"
     "            m_browser.setOpenExternalLinks(false);\n"
     "        }\n"
     "        KQTextBrowser *browser() {\n"
     "            return &m_browser;\n"
     "        }\n"
     "    protected:\n"
     "        KQTextBrowser m_browser;\n"
     "};\n")
edit("libs/ksysguard/processui/scripting.cpp",
     "Scripting::Scripting(KSysGuardProcessList * parent) : KQWidget(parent), mProcessList(parent) {\n"
     "    mScriptingHtmlDialog = NULL;\n"
     "    loadContextMenu();\n",
     "Scripting::Scripting(KSysGuardProcessList * parent) : KQWidget(parent), mProcessList(parent) {\n"
     "    mScriptingHtmlDialog = NULL;\n"
     "    mProcessObject = NULL;\n"
     "    mPid = 0;\n"
     "    loadContextMenu();\n")
edit("libs/ksysguard/processui/scripting.cpp",
     "    //Make the process information available to the script\n"
     "    mScriptingHtmlDialog->webView()->load(fileName);\n"
     "    mScriptingHtmlDialog->show();\n"
     "    connect(mScriptingHtmlDialog->webView()->page()->mainFrame(), SIGNAL(javaScriptWindowObjectCleared()), SLOT(setupJavascriptObjects()));\n"
     "    setupJavascriptObjects();\n",
     "    // Kuaternity: KQtWebKit is gutted, so the script bundle is rendered as\n"
     "    // plain HTML in a text browser instead of a live WebKit frame.\n"
     "    mScriptingHtmlDialog->browser()->setSource(fileName);\n"
     "    mScriptingHtmlDialog->show();\n")
edit("libs/ksysguard/processui/scripting.cpp",
     "void Scripting::zoomIn() {\n"
     "    KQWebView *webView = mScriptingHtmlDialog->webView();\n"
     "    webView->setZoomFactor( webView->zoomFactor() * 1.1 );\n"
     "}\n"
     "void Scripting::zoomOut() {\n"
     "    KQWebView *webView = mScriptingHtmlDialog->webView();\n"
     "    if(webView->zoomFactor() > 0.1) //Prevent it getting too small\n"
     "        webView->setZoomFactor( webView->zoomFactor() / 1.1 );\n"
     "}\n"
     "\n"
     "void Scripting::refreshScript() {\n"
     "    //Call any refresh function, if it exists\n"
     "    mProcessList->processModel()->update(0, KSysGuard::Processes::XMemory);\n"
     "    if(mScriptingHtmlDialog && mScriptingHtmlDialog->webView() && mScriptingHtmlDialog->webView()->page() && mScriptingHtmlDialog->webView()->page()->mainFrame()) {\n"
     "        mScriptingHtmlDialog->webView()->page()->mainFrame()->evaluateJavaScript(\"refresh();\");\n"
     "    }\n"
     "}\n"
     "void Scripting::setupJavascriptObjects() {\n"
     "    mProcessList->processModel()->update(0, KSysGuard::Processes::XMemory);\n"
     "    mProcessObject = new ProcessObject(mProcessList->processModel(), mPid);\n"
     "    mScriptingHtmlDialog->webView()->page()->mainFrame()->addToJavaScriptWindowObject(\"process\", mProcessObject, KQScriptEngine::ScriptOwnership);\n"
     "}\n",
     "void Scripting::zoomIn() {\n"
     "    if (mScriptingHtmlDialog)\n"
     "        mScriptingHtmlDialog->browser()->zoomIn();\n"
     "}\n"
     "void Scripting::zoomOut() {\n"
     "    if (mScriptingHtmlDialog)\n"
     "        mScriptingHtmlDialog->browser()->zoomOut();\n"
     "}\n"
     "\n"
     "void Scripting::refreshScript() {\n"
     "    // Kuaternity: no WebKit JavaScript frame to evaluate in.\n"
     "    mProcessList->processModel()->update(0, KSysGuard::Processes::XMemory);\n"
     "}\n"
     "void Scripting::setupJavascriptObjects() {\n"
     "    // Kuaternity: no WebKit JavaScript frame to inject the process object into.\n"
     "    mProcessList->processModel()->update(0, KSysGuard::Processes::XMemory);\n"
     "}\n"
     "\n"
     "void Scripting::displayHtml(const KQString &html) {\n"
     "    if (!mScriptingHtmlDialog)\n"
     "        mScriptingHtmlDialog = new ScriptingHtmlDialog(this);\n"
     "    mScriptingHtmlDialog->browser()->setHtml(html);\n"
     "    mScriptingHtmlDialog->show();\n"
     "}\n")

# G7: the wallpaper's knewstuff3 "Get New Wallpaper" dialog is guarded out of
# the header, so the completion slot must not touch m_newStuffDialog either.
edit("plasma/generic/wallpapers/image/image.cpp",
     "void Image::newStuffFinished()\n"
     "{\n"
     "    if (m_model && (!m_newStuffDialog || m_newStuffDialog.data()->changedEntries().size() > 0)) {\n"
     "        m_model->reload();\n"
     "    }\n"
     "}\n",
     "void Image::newStuffFinished()\n"
     "{\n"
     "#ifndef KUATERNITY_NO_KNEWSTUFF3\n"
     "    if (m_model && (!m_newStuffDialog || m_newStuffDialog.data()->changedEntries().size() > 0)) {\n"
     "        m_model->reload();\n"
     "    }\n"
     "#else\n"
     "    if (m_model) {\n"
     "        m_model->reload();\n"
     "    }\n"
     "#endif\n"
     "}\n")

# G8: two KNS3 users dev-mod did not cover yet: the KWin decoration KCM and the
# KFontInst font downloader.
rewrite("kwin/kcmkwin/kwindecoration/kwindecoration.cpp", lambda s: re.sub(
    r"void KWinDecorationModule::slotGHNSClicked\(\)\n\{.*?\n\}\n",
    "void KWinDecorationModule::slotGHNSClicked()\n{\n"
    "    // Kuaternity: knewstuff3/libattica unavailable; nothing to download.\n"
    "}\n", s, count=1, flags=re.S))
edit("kcontrol/kfontinst/kcmfontinst/KCmFontInst.cpp",
     "#include <KDE/KNS3/DownloadDialog>\n", "")
rewrite("kcontrol/kfontinst/kcmfontinst/KCmFontInst.cpp", lambda s: re.sub(
    r"void CKCmFontInst::downloadFonts\(\)\n\{.*?\n\}\n",
    "void CKCmFontInst::downloadFonts()\n{\n"
    "    // Kuaternity: knewstuff3/libattica unavailable; nothing to download.\n"
    "}\n", s, count=1, flags=re.S))

# G9: kde4_add_widget_files() is unusable: makekdewidgets emits a Qt Designer
# plugin wrapper with un-renamed <QIcon>/<QDesignerCustomWidgetInterface>
# includes, and KQtDesigner is not part of the Kuaternity module set.  Keep the
# ksysguard libraries and drop only the designer plugins.
edit("libs/ksysguard/lsofui/CMakeLists.txt",
     "set(ksysguardlsofwidgets_PART_SRCS\n"
     "   ${CMAKE_CURRENT_BINARY_DIR}/ksysguardlsofwidgets.cpp\n"
     ")\n"
     "\n"
     "kde4_add_widget_files(ksysguardlsofwidgets_PART_SRCS ksysguardlsof.widgets)\n"
     "\n"
     "kde4_add_plugin(ksysguardlsofwidgets ${ksysguardlsofwidgets_PART_SRCS})\n"
     "\n"
     "target_link_libraries(ksysguardlsofwidgets ${KDE4_KDECORE_LIBS}  ${KQT_QTGUI_LIBRARY} lsofui)\n"
     "\n"
     "install(TARGETS ksysguardlsofwidgets DESTINATION ${PLUGIN_INSTALL_DIR}/plugins/designer )\n",
     'message(STATUS "Kuaternity: KQtDesigner gutted; skipping ksysguardlsofwidgets designer plugin")\n')
edit("libs/ksysguard/signalplotter/CMakeLists.txt",
     "#----------------------\n"
     "\n"
     "kde4_add_widget_files(ksignalplotterwidgets_PART_SRCS ${ksignalplotter_WIDGETS})\n"
     "\n"
     "kde4_add_plugin(ksignalplotterwidgets ${ksignalplotterwidgets_PART_SRCS})\n"
     "\n"
     "target_link_libraries(ksignalplotterwidgets ${KDE4_KDEUI_LIBS} ksignalplotter)\n"
     "\n"
     "install(TARGETS ksignalplotterwidgets DESTINATION ${PLUGIN_INSTALL_DIR}/plugins/designer)\n",
     'message(STATUS "Kuaternity: KQtDesigner gutted; skipping ksignalplotterwidgets designer plugin")\n')
edit("libs/ksysguard/processui/CMakeLists.txt",
     "#----------------------\n"
     "\n"
     "kde4_add_widget_files(ksysguardwidgets_PART_SRCS ${ksysguard_WIDGETS})\n"
     "\n"
     "kde4_add_plugin(ksysguardwidgets ${ksysguardwidgets_PART_SRCS})\n"
     "\n"
     "target_link_libraries(ksysguardwidgets ${KDE4_KDEUI_LIBS} processui)\n"
     "\n"
     "install(TARGETS ksysguardwidgets DESTINATION ${PLUGIN_INSTALL_DIR}/plugins/designer )\n",
     'message(STATUS "Kuaternity: KQtDesigner gutted; skipping ksysguardwidgets designer plugin")\n')

# G10: the Plasma Python script engine is Python 2 + PyKDE4 only.  Arch's
# Python is 3.14, whose byte-compiler rejects its "exec code in ..." syntax, so
# python_install() ends up with an install rule for a .pyc that can never be
# produced.  Drop the engine instead of failing package().
edit("plasma/generic/scriptengines/CMakeLists.txt",
     "if (PYTHONLIBRARY_FOUND AND NOT WIN32)\n"
     "    macro_optional_add_subdirectory(python)\n"
     "endif (PYTHONLIBRARY_FOUND AND NOT WIN32)\n",
     "# Kuaternity: the Plasma Python script engine is Python 2/PyKDE4 only and\n"
     "# cannot run (or even byte-compile) under Arch's Python 3.\n"
     'message(STATUS "Kuaternity: Python 2/PyKDE4 script engine gutted; skipping plasma_scriptengine_python")\n')

# ---- H: session isolation from a host Plasma 6 install ----------------------
# Kuaternity shares the machine with Arch's Plasma 6.  startkde only exported
# XDG_DATA_DIRS, so $XDG_CONFIG_DIRS silently fell back to /etc/xdg, and
# klauncher's AutoStart::loadAutoStartList() (kdelibs kinit/autostart.cpp)
# enumerated every $XDG_CONFIG_DIRS/autostart/*.desktop.  Host Plasma 6 ships
# plasmashell / powerdevil / xembedsniproxy with OnlyShowIn=KDE, which KDE 4
# cannot tell apart from its own "KDE" environment, so a Kuaternity session
# started a second (Qt6) shell besides Plasma 4's plasma-desktop.
#
# Two deterministic layers fix it:
#   1. startkde exports XDG_CONFIG_DIRS with /opt/kuaternity/etc/xdg first
#      (kdelibs installs etc/xdg/menus there, so the prefix already exists).
#   2. ksmserver installs Hidden=true shadow .desktop files into
#      /opt/kuaternity/etc/xdg/autostart.  KStandardDirs::findAllResources()
#      is called with NoDuplicates and scans resource dirs in priority order,
#      so the Kuaternity file wins by *file name* and the host entry is never
#      even seen.  Hidden=true is the standard XDG "do not run this" flag, so
#      the host files stay untouched and unconfigured.
_AUTOSTART_SHIM_DIR = ROOT / "ksmserver" / "autostart-shims"
_AUTOSTART_SHIMS = (
    # Host Plasma 6 shell: X-KDE-autostart-phase=0, OnlyShowIn=KDE and
    # X-KDE-Wayland-Interfaces=... - would run next to Plasma 4's
    # plasma-desktop and fight over the root window.
    ("org.kde.plasmashell.desktop", "org.kde.plasmashell"),
    # Host Plasma 6 power daemon (/usr/lib/org_kde_powerdevil, Qt6).
    ("powerdevil.desktop", "org_kde_powerdevil"),
    # Arch also ships the same daemon under the org.kde.powerdevil.desktop
    # name (OnlyShowIn=KDE); shadow it too so host Plasma 6 PowerDevil never
    # launches inside Kuaternity.
    ("org.kde.powerdevil.desktop", "Host Plasma 6 org.kde.powerdevil"),
    # Host Plasma 6 xembedsni tray proxy (Qt6); Plasma 4 handles SNI itself.
    ("xembedsniproxy.desktop", "Host Plasma 6 xembedsniproxy"),
    # Host Plasma 6 fallback session restore hook.
    ("org.kde.plasma-fallback-session-restore.desktop",
     "Host Plasma 6 fallback session restore"),
    # Host Plasma 6 Baloo indexer; kdelibs is built WITH_NepomukCore=OFF and
    # nothing in this session can read a Baloo database.
    ("baloo_file.desktop", "Host Plasma 6 Baloo file indexer"),
    # ---- additional host entries (checked /etc/xdg/autostart on the host) ----
    # Arch's global menu proxy (Plasma 6 / Qt6 based in practice).
    ("gmenudbusmenuproxy.desktop", "Host gmenudbusmenuproxy"),
    # Arch's kaccess is shipped by Plasma 6 (Qt6).
    ("kaccess.desktop", "Host Plasma 6 kaccess"),
    # Arch's Discover update notifier (Qt6).
    ("org.kde.discover.notifier.desktop", "Host Plasma 6 Discover notifier"),
    # Arch's polkit authentication agent is Plasma 6's (Qt6); KDE 4 ships its
    # own polkit agent inside powerdevil, so hiding the host one is safe.
    ("polkit-kde-authentication-agent-1.desktop",
     "Host Plasma 6 polkit authentication agent"),
    # No OnlyShowIn at all, so XDG launches it in every desktop; the KDE 4
    # session has no use for the GNOME user-dirs updater.
    ("xdg-user-dirs.desktop", "Host xdg-user-dirs update"),
)
_AUTOSTART_SHIM_DIR.mkdir(parents=True, exist_ok=True)
for _shim, _comment in _AUTOSTART_SHIMS:
    (_AUTOSTART_SHIM_DIR / _shim).write_text(
        "# Kuaternity / kde-workspace: shadow entry for the host Plasma 6\n"
        "# autostart file of the same name in /etc/xdg/autostart.\n"
        "#\n"
        "# startkde exports XDG_CONFIG_DIRS with /opt/kuaternity/etc/xdg in\n"
        "# front, and KStandardDirs::findAllResources(..., NoDuplicates) keeps\n"
        "# the first file name it finds, so this entry wins and the host entry is\n"
        "# never enumerated by klauncher's autostart phase.  Hidden=true is the\n"
        '# XDG "do not run this" flag, so nothing is executed, and the host file\n'
        "# is left completely alone.\n"
        "[Desktop Entry]\n"
        "Type=Application\n"
        f"Name=Disabled by Kuaternity ({_comment})\n"
        "NoDisplay=true\n"
        "Hidden=true\n",
        encoding="utf-8")

edit("ksmserver/CMakeLists.txt",
      "install( FILES ksmserver_shortcuts.upd DESTINATION  ${KCONF_UPDATE_INSTALL_DIR} )\n",
      "install( FILES ksmserver_shortcuts.upd DESTINATION  ${KCONF_UPDATE_INSTALL_DIR} )\n"
      "\n"
      "# Kuaternity: Plasma 6 autostart shadow entries (see ksmserver/autostart-shims).\n"
      "# SYSCONF_INSTALL_DIR/xdg is ahead of the host's /etc/xdg in startkde's\n"
      "# XDG_CONFIG_DIRS, and findAllResources(NoDuplicates) resolves the name clash.\n"
      "install( FILES autostart-shims/org.kde.plasmashell.desktop\n"
      "               autostart-shims/powerdevil.desktop\n"
      "               autostart-shims/org.kde.powerdevil.desktop\n"
      "               autostart-shims/xembedsniproxy.desktop\n"
      "               autostart-shims/org.kde.plasma-fallback-session-restore.desktop\n"
      "               autostart-shims/baloo_file.desktop\n"
      "               autostart-shims/gmenudbusmenuproxy.desktop\n"
      "               autostart-shims/kaccess.desktop\n"
      "               autostart-shims/org.kde.discover.notifier.desktop\n"
      "               autostart-shims/polkit-kde-authentication-agent-1.desktop\n"
      "               autostart-shims/xdg-user-dirs.desktop\n"
      "        DESTINATION  ${SYSCONF_INSTALL_DIR}/xdg/autostart )\n")

# FindKDE4Internal defines SYSCONF_INSTALL_DIR but not the
# SHARE_INSTALL_PREFIX-style absolute variable that startkde.cmake needs for
# its @VAR@ substitution, so define it right next to the configure_file call.
edit("CMakeLists.txt",
      "  configure_file(startkde.cmake ${CMAKE_CURRENT_BINARY_DIR}/startkde  @ONLY)\n",
      "  # Kuaternity: startkde exports XDG_CONFIG_DIRS with our sysconf prefix\n"
      "  # first (see the H section of this file); FindKDE4Internal only provides\n"
      "  # the relative SYSCONF_INSTALL_DIR.\n"
      "  if(NOT DEFINED SYSCONF_INSTALL_PREFIX)\n"
      "    set(SYSCONF_INSTALL_PREFIX \"${CMAKE_INSTALL_PREFIX}/etc\")\n"
      "  endif(NOT DEFINED SYSCONF_INSTALL_PREFIX)\n"
      "  configure_file(startkde.cmake ${CMAKE_CURRENT_BINARY_DIR}/startkde  @ONLY)\n")

# startkde must put the Kuaternity sysconf prefix in front of the host
# /etc/xdg, otherwise KDE's xdgconf-autostart resource (and every other
# $XDG_CONFIG_DIRS lookup) reads the host Plasma 6 configuration.
edit("startkde.cmake",
      "# Make sure that the KDE prefix is first in XDG_DATA_DIRS and that it's set at all.\n"
      "# The spec allows XDG_DATA_DIRS to be not set, but X session startup scripts tend\n"
      "# to set it to a list of paths *not* including the KDE prefix if it's not /usr or\n"
      "# /usr/local.\n"
      "if test -z \"$XDG_DATA_DIRS\"; then\n"
      "    XDG_DATA_DIRS=\"@SHARE_INSTALL_PREFIX@:/usr/share:/usr/local/share\"\n"
      "else\n"
      "    XDG_DATA_DIRS=\"@SHARE_INSTALL_PREFIX@:$XDG_DATA_DIRS\"\n"
      "fi\n"
      "export XDG_DATA_DIRS\n",
      "# Make sure that the KDE prefix is first in XDG_DATA_DIRS and that it's set at all.\n"
      "# The spec allows XDG_DATA_DIRS to be not set, but X session startup scripts tend\n"
      "# to set it to a list of paths *not* including the KDE prefix if it's not /usr or\n"
      "# /usr/local.\n"
      "if test -z \"$XDG_DATA_DIRS\"; then\n"
      "    XDG_DATA_DIRS=\"@SHARE_INSTALL_PREFIX@:/usr/share:/usr/local/share\"\n"
      "else\n"
      "    XDG_DATA_DIRS=\"@SHARE_INSTALL_PREFIX@:$XDG_DATA_DIRS\"\n"
      "fi\n"
      "export XDG_DATA_DIRS\n"
      "\n"
      "# Kuaternity: same treatment for XDG_CONFIG_DIRS.  Upstream startkde never\n"
      "# exported it, so KStandardDirs fell back to its /etc/xdg default and the\n"
      "# host Plasma 6 /etc/xdg/autostart entries (plasmashell, powerdevil,\n"
      "# xembedsniproxy - all OnlyShowIn=KDE) were picked up by klauncher's\n"
      "# autostart phase on a shared machine.  @SYSCONF_INSTALL_PREFIX@/xdg holds our own\n"
      "# menus plus the autostart shadow entries installed by ksmserver, so it has\n"
      "# to come first.\n"
      "if test -z \"$XDG_CONFIG_DIRS\"; then\n"
      "    XDG_CONFIG_DIRS=\"@SYSCONF_INSTALL_PREFIX@/xdg:/etc/xdg:/usr/etc/xdg\"\n"
      "else\n"
      "    XDG_CONFIG_DIRS=\"@SYSCONF_INSTALL_PREFIX@/xdg:$XDG_CONFIG_DIRS\"\n"
      "fi\n"
      "export XDG_CONFIG_DIRS\n")
# ---- I: QML1 import path for the Plasma declarative plugins ------------------
# kde-runtime's plasma/declarativeimports installs the QML1 import plugins
# (org.kde.plasma.core, .components, .graphicswidgets, .graphicslayouts,
# org.kde.qtextracomponents, org.kde.draganddrop, org.kde.dirmodel, ...) into
# @CMAKE_INSTALL_PREFIX@/lib/kde4/imports; KQt's own labs imports live in
# @CMAKE_INSTALL_PREFIX@/imports.  Without an import path in the environment
# every panel applet that loads QML reports
#   Error loading QML file. 19: module "org.kde.plasma.core" is not installed
# and shows a red "X" placeholder.
#
# The env var name is the tricky part: rename_kqt.py rewrote the string literal
# in KQt's qdeclarativeimport.cpp from "QML_IMPORT_PATH" to "KQML_IMPORT_PATH"
# (it looks like a Qt type name), so the *fork* reads KQML_IMPORT_PATH while a
# stock Qt 4/5 build reads QML_IMPORT_PATH.  Export both, with the Kuaternity
# paths first.
edit("startkde.cmake",
     "if test -z \"$XDG_CONFIG_DIRS\"; then\n"
     "    XDG_CONFIG_DIRS=\"@SYSCONF_INSTALL_PREFIX@/xdg:/etc/xdg:/usr/etc/xdg\"\n"
     "else\n"
     "    XDG_CONFIG_DIRS=\"@SYSCONF_INSTALL_PREFIX@/xdg:$XDG_CONFIG_DIRS\"\n"
     "fi\n"
     "export XDG_CONFIG_DIRS\n",
     "if test -z \"$XDG_CONFIG_DIRS\"; then\n"
     "    XDG_CONFIG_DIRS=\"@SYSCONF_INSTALL_PREFIX@/xdg:/etc/xdg:/usr/etc/xdg\"\n"
     "else\n"
     "    XDG_CONFIG_DIRS=\"@SYSCONF_INSTALL_PREFIX@/xdg:$XDG_CONFIG_DIRS\"\n"
     "fi\n"
     "export XDG_CONFIG_DIRS\n"
     "\n"
     "# Kuaternity: the QML1 import plugins (kde-runtime plasma/declarativeimports).\n"
     "# KQt's renamed qdeclarativeimport.cpp reads KQML_IMPORT_PATH (rename\n"
     "# collateral: the literal \"QML_IMPORT_PATH\" was renamed like a Qt type\n"
     "# name), anything built against unmodified Qt reads QML_IMPORT_PATH -\n"
     "# export both so every declarative engine finds the plugins.\n"
     "for qmlvar in KQML_IMPORT_PATH QML_IMPORT_PATH; do\n"
     "    eval qmlcurrent=\\$$qmlvar\n"
     "    if test -z \"$qmlcurrent\"; then\n"
     "        eval $qmlvar=\"@CMAKE_INSTALL_PREFIX@/lib/kde4/imports:@CMAKE_INSTALL_PREFIX@/lib/kqt4/imports:@CMAKE_INSTALL_PREFIX@/imports\"\n"
     "    else\n"
     "        eval $qmlvar=\"@CMAKE_INSTALL_PREFIX@/lib/kde4/imports:@CMAKE_INSTALL_PREFIX@/lib/kqt4/imports:@CMAKE_INSTALL_PREFIX@/imports:$qmlcurrent\"\n"
     "    fi\n"
     "    eval export $qmlvar\n"
     "done\n")


# ---- J: startkde PATH isolation ----------------------------------------------
# Upstream startkde only prepends its own directory to PATH when it is not
# already present *anywhere*:
#
#     case $PATH in
#       $bindir|$bindir:*|*:$bindir|*:$bindir:*) ;;      # already there -> skip
#       *) PATH=$bindir:$PATH; export PATH;;
#     esac
#
# A host that exports /opt/kuaternity/bin *after* /usr/bin (from ~/.xprofile,
# /etc/profile.d/..., a display manager's environment) therefore keeps launching
# the host Plasma 6 binaries: "dolphin" runs /usr/bin/dolphin (Qt6) instead of
# Kuaternity's KDE 4 dolphin4.  Strip every occurrence and re-prepend.
edit("startkde.cmake",
     "  case $PATH in\n"
     "    $bindir|$bindir:*|*:$bindir|*:$bindir:*) ;;\n"
     "    *) PATH=$bindir:$PATH; export PATH;;\n"
     "  esac\n",
     "  # Kuaternity: /opt/kuaternity/bin must be FIRST, not merely present.\n"
     "  # Upstream skips the prepend when $bindir already appears anywhere in\n"
     "  # PATH, so a host that exports it after /usr/bin keeps launching host\n"
     "  # Plasma 6 binaries (dolphin, konsole, gwenview).  Strip all occurrences\n"
     "  # and re-prepend unconditionally.\n"
     "  _knewpath=\n"
     "  _ksaveifs=$IFS\n"
     "  IFS=:\n"
     "  for _kp in $PATH\n"
     "  do\n"
     '    if test -n "$_kp" && test "$_kp" != "$bindir"; then\n'
     '      if test -z "$_knewpath"; then\n'
     '        _knewpath=$_kp\n'
     "      else\n"
     '        _knewpath=$_knewpath:$_kp\n'
     "      fi\n"
     "    fi\n"
     "  done\n"
     "  IFS=$_ksaveifs\n"
     "  PATH=$bindir:$_knewpath\n"
     "  export PATH\n"
     "  unset _knewpath _ksaveifs _kp\n")

# startkde must also guarantee the GTK applets/engines pick the Oxygen theme,
# so nm-applet / Firefox / Steam / GIMP follow the KDE 4 colour scheme instead
# of the host Adwaita/Breeze.  Exported by kuaternity-oxygen-gtk2 and -gtk3.
edit("startkde.cmake",
     "export XDG_DATA_DIRS\n"
     "\n"
     "# Kuaternity: same treatment for XDG_CONFIG_DIRS.",
     "export XDG_DATA_DIRS\n"
     "\n"
     "# Kuaternity: GTK2/GTK3 theme defaults so native GTK applications\n"
     "# (nm-applet, Firefox, Steam, GIMP, ...) follow the Oxygen widget theme\n"
     "# installed by kuaternity-oxygen-gtk2 / kuaternity-oxygen-gtk3.\n"
     "if test -z \"$GTK2_RC_FILES\"; then\n"
     "    GTK2_RC_FILES=\"@CMAKE_INSTALL_PREFIX@/share/themes/oxygen-gtk/gtk-2.0/gtkrc:@CMAKE_INSTALL_PREFIX@/etc/gtk-2.0/gtkrc:/etc/gtk-2.0/gtkrc:$HOME/.gtkrc-2.0\"\n"
     "else\n"
     "    GTK2_RC_FILES=\"@CMAKE_INSTALL_PREFIX@/share/themes/oxygen-gtk/gtk-2.0/gtkrc:$GTK2_RC_FILES\"\n"
     "fi\n"
     "export GTK2_RC_FILES\n"
     "\n"
     "if test -z \"$GTK_RC_FILES\"; then\n"
     "    GTK_RC_FILES=\"$GTK2_RC_FILES\"\n"
     "else\n"
     "    GTK_RC_FILES=\"@CMAKE_INSTALL_PREFIX@/share/themes/oxygen-gtk/gtk-2.0/gtkrc:$GTK_RC_FILES\"\n"
     "fi\n"
     "export GTK_RC_FILES\n"
     "\n"
     "# GTK3 modules are auto-loaded, but the theme and the icon theme still\n"
     "# need an explicit hint; GTK_A11Y/GTK_CSD stay off for a Oxygen look.\n"

     "# GTK3/GTK4 honor $GTK_THEME, which overrides the user's\n"

     "# ~/.config/gtk-3.0/4.0/settings.ini written by the External Toolkits KCM.\n"

     "# Only fall back to Oxygen when the user has not configured a theme yet.\n"

     "if test -z \"$GTK_THEME\" && test ! -f \"$HOME/.config/gtk-3.0/settings.ini\"; then\n"

     "    export GTK_THEME=oxygen-gtk\n"

     "fi\n"

     "# GTK2 reads $HOME/.gtkrc-2.0 (already appended last to GTK2_RC_FILES\n"

     "# above), so the KCM-written theme wins there too; keep the Oxygen default\n"

     "# only when no user rc exists.\n"

     "if test -z \"$GTK2_THEME\" && test ! -f \"$HOME/.gtkrc-2.0\"; then\n"

     "    export GTK2_THEME=oxygen-gtk\n"

     "fi\n"
     "\n"
     "# Kuaternity: THE critical bit for the engines.  GTK2 and GTK3 resolve a\n"
     "# theming engine from <GTK_EXE_PREFIX>/lib/gtk-<major>/<binver>/{engines,\n"
     "# theming-engines} - that path is compiled in as /usr/lib on Arch, so a\n"
     "# module installed under /opt/kuaternity is invisible to a stock GTK app\n"
     "# (GTK_PATH does NOT cover engines).  Pointing the exe prefix at the\n"
     "# Kuaternity tree is what makes\n"
     "#   /opt/kuaternity/lib/gtk-2.0/2.10.0/engines/liboxygen-gtk.so\n"
     "#   /opt/kuaternity/lib/gtk-3.0/3.0.0/theming-engines/liboxygen-gtk.so\n"
     "# load for nm-applet, Firefox, Steam and GIMP.  Verified with\n"
     "# tests/verify-gtk2.sh (Oxygen colours only appear with this exported).\n"
     "export GTK_EXE_PREFIX=@CMAKE_INSTALL_PREFIX@\n"
     "\n"
     "# Kuaternity: same treatment for XDG_CONFIG_DIRS.")

# ---- K: modern Mesa / GLVND OpenGL fixes ------------------------------------
# Root cause of "Could not initialize rendering context" on real hardware and
# in the container: glue defects plus 2013-era feature detection.  See AGENTS.md
# Phase 9 for the full diagnosis (tests/glxprobe.c, tests/glxtrace.c,
# tests/resolveprobe.c, tests/run-kwin-trace.sh).

# K1. compositingprefs.cpp: a missing kwin_opengl_test helper must not disable
# direct rendering.  findExe() returns "", KQProcess::execute("") fails, and
# detect() then exported LIBGL_ALWAYS_INDIRECT=1 - which makes every
# glXCreateContextAttribsARB() call request an *indirect* context.  Modern Mesa
# (24+) rejects that with GLX_BAD_VALUE, so GlxBackend::initRenderingContext()
# failed and compositing was disabled.  Be optimistic when the helper is absent.
edit("kwin/compositingprefs.cpp",
     "        const KQString opengl_test = KStandardDirs::findExe(\"kwin_opengl_test\");\n"
     "        if (KQProcess::execute(opengl_test) != 0) {\n",
     "        const KQString opengl_test = KStandardDirs::findExe(\"kwin_opengl_test\");\n"
     "        if (opengl_test.isEmpty()) {\n"
     "            // Kuaternity: the helper (kwin/opengltest) is a runtime probe,\n"
     "            // not a unit test; if it is missing we must NOT fall back to\n"
     "            // indirect rendering - modern Mesa rejects indirect context\n"
     "            // creation with GLX_BAD_VALUE and compositing would die.\n"
     "            mEnableDirectRendering = true;\n"
     "        } else if (KQProcess::execute(opengl_test) != 0) {\n")

# K2. glxbackend.cpp: request an explicit *compatibility* profile for the 3.1
# context.  GLX_ARB_create_context defaults the profile mask to compatibility,
# but spelling it out is required for the GLSL 1.10/1.40 KDE 4 shaders
# (texture2D()/gl_FragColor) that a core profile would reject.  Also retry the
# legacy fallback with direct rendering when an indirect attempt fails, and stop
# trusting the legacy "1.2" version pair (a GL 1.2 request denies the shader
# path on drivers whose reporting is quirky).
edit("kwin/glxbackend.cpp",
     "        const int attribs_31_core[] = {\n"
     "            GLX_CONTEXT_MAJOR_VERSION_ARB, 3,\n"
     "            GLX_CONTEXT_MINOR_VERSION_ARB, 1,\n"
     "            0\n"
     "        };\n",
     "        const int attribs_31_core[] = {\n"
     "            GLX_CONTEXT_MAJOR_VERSION_ARB, 3,\n"
     "            GLX_CONTEXT_MINOR_VERSION_ARB, 1,\n"
     "            // Kuaternity: spell out COMPATIBILITY.  KWin's own GLSL\n"
     "            // 1.10/1.40 shaders use texture2D()/gl_FragColor, which a\n"
     "            // core profile would refuse to compile.\n"
     "            GLX_CONTEXT_PROFILE_MASK_ARB, GLX_CONTEXT_COMPATIBILITY_PROFILE_BIT_ARB,\n"
     "            0\n"
     "        };\n")

edit("kwin/glxbackend.cpp",
     "        if (!ctx)\n"
     "            ctx = glXCreateContextAttribsARB(display(), fbconfig, 0, direct, attribs_legacy);\n"
     "    }\n"
     "\n"
     "    if (!ctx)\n"
     "        ctx = glXCreateNewContext(display(), fbconfig, GLX_RGBA_TYPE, NULL, direct);\n",
     "        if (!ctx)\n"
     "            ctx = glXCreateContextAttribsARB(display(), fbconfig, 0, direct, attribs_legacy);\n"
     "\n"
     "        // Kuaternity: some stacks (Mesa 24+ with GLVND) reject an\n"
     "        // *indirect* context outright with GLX_BAD_VALUE, which is what\n"
     "        // happens when Options::isGlDirect() is false.  Always retry the\n"
     "        // fallback with a direct context before giving up.\n"
     "        if (!ctx && !direct)\n"
     "            ctx = glXCreateContextAttribsARB(display(), fbconfig, 0, GL_TRUE, attribs_legacy);\n"
     "    }\n"
     "\n"
     "    if (!ctx)\n"
     "        ctx = glXCreateNewContext(display(), fbconfig, GLX_RGBA_TYPE, NULL, direct);\n"
     "\n"
     "    // Kuaternity: same retry for the pre-ARB fallback.\n"
     "    if (!ctx && !direct)\n"
     "        ctx = glXCreateNewContext(display(), fbconfig, GLX_RGBA_TYPE, NULL, GL_TRUE);\n")

# K3. glxbackend.cpp: initDrawableConfigs() hard-fails when depth 15/16/30 has no
# bindable fbconfig.  Those depths legitimately have no config on modern Mesa,
# and KWin only needs the default screen depth plus 32-bit ARGB for the TFP
# path.  Demote the two mandatory depths to the ones that must exist.
edit("kwin/glxbackend.cpp",
     "    if (fbcdrawableinfo[DefaultDepth(display(), DefaultScreen(display()))].fbconfig == NULL) {\n"
     "        kError(1212) << \"Could not find a framebuffer configuration for the default depth.\";\n"
     "        return false;\n"
     "    }\n"
     "\n"
     "    if (fbcdrawableinfo[32].fbconfig == NULL) {\n"
     "        kError(1212) << \"Could not find a framebuffer configuration for depth 32.\";\n"
     "        return false;\n"
     "    }\n",
     "    // Kuaternity: only the *default* screen depth is mandatory.  Depth 32 is\n"
     "    // what the ARGB32 / texture-from-pixmap path wants, but a 32-bit RGBA\n"
     "    // config is simply not offered on every stack, and 15/16/30 are not\n"
     "    // offered at all by modern Mesa - failing the whole backend over a\n"
     "    // visual we never asked for is what disabled compositing.\n"
     "    if (fbcdrawableinfo[DefaultDepth(display(), DefaultScreen(display()))].fbconfig == NULL) {\n"
     "        kError(1212) << \"Could not find a framebuffer configuration for the default depth.\";\n"
     "        return false;\n"
     "    }\n"
     "\n"
     "    if (fbcdrawableinfo[32].fbconfig == NULL) {\n"
     "        kDebug(1212) << \"No framebuffer configuration for depth 32; the ARGB32/TFP path stays disabled\";\n"
     "    }\n")

# K4. kwinglplatform.cpp: GLSL/NPOT feature detection must be GL-version aware.
# KWin 4.11 asks for the 2010-era ARB extension names; every one of them was
# promoted to core GL 2.0/3.0 and modern drivers (including KWin's own requested
# 3.1 context) do not advertise them any more, so m_supportsGLSL and
# m_textureNPOT came out false and GLShader::load() bailed with
# "Shaders are not supported".
edit("kwin/libkwineffects/kwinglplatform.cpp",
     "        m_supportsGLSL = m_extensions.contains(\"GL_ARB_shader_objects\") &&\n"
     "                         m_extensions.contains(\"GL_ARB_fragment_shader\") &&\n"
     "                         m_extensions.contains(\"GL_ARB_vertex_shader\");\n",
     "        // Kuaternity: GLSL 1.20 is *core* in OpenGL 2.0, and the\n"
     "        // GL_ARB_shader_objects / _fragment_shader / _vertex_shader\n"
     "        // extension names were promoted and are no longer advertised\n"
     "        // (least of all in a 3.x context, which is what KWin itself asks\n"
     "        // for).  Fall back to the GL version before declaring GLSL dead.\n"
     "        m_supportsGLSL = (m_glVersion >= kVersionNumber(2, 0)) ||\n"
     "                         (m_extensions.contains(\"GL_ARB_shader_objects\") &&\n"
     "                          m_extensions.contains(\"GL_ARB_fragment_shader\") &&\n"
     "                          m_extensions.contains(\"GL_ARB_vertex_shader\"));\n")

edit("kwin/libkwineffects/kwinglplatform.cpp",
     "        m_supportsGLSL = m_directRendering &&\n"
     "                         m_extensions.contains(\"GL_ARB_shader_objects\") &&\n"
     "                         m_extensions.contains(\"GL_ARB_fragment_shader\") &&\n"
     "                         m_extensions.contains(\"GL_ARB_vertex_shader\");\n"
     "\n"
     "        m_textureNPOT = m_extensions.contains(\"GL_ARB_texture_non_power_of_two\");\n",
     "        m_supportsGLSL = m_directRendering &&\n"
     "                         ((m_glVersion >= kVersionNumber(2, 0)) ||\n"
     "                          (m_extensions.contains(\"GL_ARB_shader_objects\") &&\n"
     "                           m_extensions.contains(\"GL_ARB_fragment_shader\") &&\n"
     "                           m_extensions.contains(\"GL_ARB_vertex_shader\")));\n"
     "\n"
     "        // Kuaternity: NPOT textures are core since GL 2.0 as well.\n"
     "        m_textureNPOT = (m_glVersion >= kVersionNumber(2, 0)) ||\n"
     "                        m_extensions.contains(\"GL_ARB_texture_non_power_of_two\");\n")

# K5. kwinglplatform.cpp: unknown-modern-GPU fallback.  A 2026 GPU reports a
# GL_RENDERER string the 2013 chipset tables cannot classify, which leaves
# m_driver/m_chipClass unknown and skips every recommendedCompositor() branch.
# Derive the recommendation from the advertised GL version instead.
edit("kwin/libkwineffects/kwinglplatform.cpp",
     "    if (isVirtualBox()) {\n"
     "        m_virtualMachine = true;\n"
     "    }\n",
     "    if (isVirtualBox()) {\n"
     "        m_virtualMachine = true;\n"
     "    }\n"
     "\n"
     "    // Kuaternity: modern GPUs (Mesa 20+, GL 3.3+/4.x) advertise renderer\n"
     "    // strings the 2013 chipset tables below cannot classify - e.g.\n"
     "    // \"Mesa Intel(R) UHD Graphics 620\", \"AMD Radeon Graphics (renoir)\",\n"
     "    // \"NV124\", \"llvmpipe (LLVM 19)\".  Without this fallback the driver\n"
     "    // and chip-class branches above never run and the recommended\n"
     "    // compositor stays XRender even though the driver can do GL 3+.\n"
     "    if (m_driver == Driver_Unknown || m_chipClass == UnknownChipClass ||\n"
     "        m_chipClass == UnknownIntel || m_chipClass == UnknownRadeon ||\n"
     "        m_chipClass == UnknownNVidia) {\n"
     "        if (m_glVersion >= kVersionNumber(2, 0)) {\n"
     "            m_recommendedCompositor = OpenGL2Compositing;\n"
     "            m_supportsGLSL = true;\n"
     "        } else if (m_glVersion >= kVersionNumber(1, 4)) {\n"
     "            m_recommendedCompositor = OpenGL1Compositing;\n"
     "        }\n"
     "    }\n")

# K6. kwingltexture.cpp: FBOs are core since GL 3.0 and NPOT since GL 2.0.
# hasGLVersion() consults the global glVersion, which is only populated by
# initGL() - and initGL() calls GLTexturePrivate::initStatic() *after* setting
# it, so the version test is valid here.
edit("kwin/libkwineffects/kwingltexture.cpp",
     "    sNPOTTextureSupported = hasGLExtension(\"GL_ARB_texture_non_power_of_two\");\n"
     "    sFramebufferObjectSupported = hasGLExtension(\"GL_EXT_framebuffer_object\");\n",
     "    // Kuaternity: NPOT textures are core in GL 2.0 and FBOs in GL 3.0; the\n"
     "    // extension names are not advertised any more, so without the version\n"
     "    // fallback both came out false and every GLRenderTarget path failed.\n"
     "    sNPOTTextureSupported = hasGLVersion(2, 0) ||\n"
     "                            hasGLExtension(\"GL_ARB_texture_non_power_of_two\");\n"
     "    sFramebufferObjectSupported = hasGLVersion(3, 0) ||\n"
     "                                   hasGLExtension(\"GL_ARB_framebuffer_object\") ||\n"
     "                                   hasGLExtension(\"GL_EXT_framebuffer_object\");\n")

# ---- L: XRender fallback + 32-bit ARGB compositing surface ------------------
# Two related user-visible problems, both diagnosed in this session with
# tests/verify-xrender.sh (KWIN_COMPOSE=X) and tests/glxfbdump.c:
#
# L1. "XRender compositing fails to initialise / compositing ends up disabled".
#     Composite::start() takes the OpenGL branch and, when the GL scene cannot
#     be created, breaks out with *no* fallback - so the user gets no
#     compositing at all ("Failed to initialize compositing, compositing
#     disabled").  Upstream's comment says the XRender fallback "causes
#     problems when selfcheck fails during startup", but that hang is long
#     gone (the 2 s release timer in the Compositor ctor replaced it), and a
#     working XRender scene beats a dead one.  Restore the fallback.
edit("kwin/composite.cpp",
     "            if (m_scene && !m_scene->initFailed())\n"
     "                break; // -->\n"
     "            delete m_scene;\n"
     "            m_scene = NULL;\n"
     "        }\n"
     "\n"
     "        // Do not Fall back to XRender - it causes problems when selfcheck fails during startup, but works later on\n"
     "        break;\n",
     "            if (m_scene && !m_scene->initFailed())\n"
     "                break; // -->\n"
     "            delete m_scene;\n"
     "            m_scene = NULL;\n"
     "        }\n"
     "\n"
     "        // Kuaternity: 4.11 deliberately does NOT fall back to XRender\n"
     "        // (\"it causes problems when selfcheck fails during startup\"), so\n"
     "        // any stack where the GL scene cannot be created - Mesa without\n"
     "        // GLX, a hybrid-GPU laptop, llvmpipe refusing the profile - ended\n"
     "        // with *no* compositing at all instead of XRender.  The selfcheck\n"
     "        // hang that motivated the comment is gone (the 2 second\n"
     "        // m_releaseSelectionTimer replaced it), so use XRender instead of\n"
     "        // showing the user a dead, non-composited desktop.\n"
     "#ifdef KWIN_HAVE_XRENDER_COMPOSITING\n"
     "        kDebug(1212) << \"OpenGL compositing failed, falling back to XRender\";\n"
     "        m_scene = new SceneXrender(Workspace::self());\n"
     "#endif\n"
     "        break;\n")

# L2. scene_xrender.cpp: findFormatForVisual() only ever indexed screen 0 and
# then refused to answer for any other visual.  On a multi-screen setup (or
# whenever the caller asks for the composite overlay window's visual after a
# first call already filled the cache) it returned 0 and SceneXrender aborted
# with "Failed to find XRender format for overlay window".
edit("kwin/scene_xrender.cpp",
     "    if (xcb_render_pictformat_t format = s_cache.value(visual, 0)) {\n"
     "        return format;\n"
     "    }\n"
     "    if (!s_cache.isEmpty()) {\n"
     "        return 0;\n"
     "    }\n"
     "\n"
     "    ScopedCPointer<xcb_render_query_pict_formats_reply_t> formats(xcb_render_query_pict_formats_reply(\n"
     "        connection(), xcb_render_query_pict_formats_unchecked(connection()), NULL));\n"
     "    if (!formats) {\n"
     "        return 0;\n"
     "    }\n"
     "    int screen = KQX11Info::appScreen();\n"
     "    for (xcb_render_pictscreen_iterator_t sit = xcb_render_query_pict_formats_screens_iterator(formats.data());\n"
     "            sit.rem;\n"
     "            --screen, xcb_render_pictscreen_next(&sit)) {\n"
     "        if (screen != 0) {\n"
     "            continue;\n"
     "        }\n"
     "        for (xcb_render_pictdepth_iterator_t dit = xcb_render_pictscreen_depths_iterator(sit.data);\n"
     "                dit.rem;\n"
     "                xcb_render_pictdepth_next(&dit)) {\n"
     "            for (xcb_render_pictvisual_iterator_t vit = xcb_render_pictdepth_visuals_iterator(dit.data);\n"
     "                    vit.rem;\n"
     "                    xcb_render_pictvisual_next(&vit)) {\n"
     "                s_cache.insert(vit.data->visual, vit.data->format);\n"
     "            }\n"
     "        }\n"
     "    }\n"
     "    return s_cache.value(visual, 0);\n",
     "    if (xcb_render_pictformat_t format = s_cache.value(visual, 0)) {\n"
     "        return format;\n"
     "    }\n"
     "    // Kuaternity: upstream bailed out here with a plain \"return 0\" as\n"
     "    // soon as the cache was non-empty, and only ever indexed screen 0\n"
     "    // below.  Two consequences, both fatal for XRender:\n"
     "    //   * any *second* lookup (different visual) in the same process got\n"
     "    //     0 without the server ever being asked;\n"
     "    //   * on a multi-screen (Zaphod) setup the overlay window lives on\n"
     "    //     screen > 0, which was never indexed at all.\n"
     "    // The result was kError() \"Failed to find XRender format for overlay\n"
     "    // window\" / \"... for root window\" and SceneXrender never came up.\n"
     "    // Index every screen exactly once, then answer from the cache.\n"
     "    static bool s_queried = false;\n"
     "    if (!s_queried) {\n"
     "        s_queried = true;\n"
     "        ScopedCPointer<xcb_render_query_pict_formats_reply_t> formats(xcb_render_query_pict_formats_reply(\n"
     "            connection(), xcb_render_query_pict_formats_unchecked(connection()), NULL));\n"
     "        if (!formats) {\n"
     "            return 0;\n"
     "        }\n"
     "        for (xcb_render_pictscreen_iterator_t sit = xcb_render_query_pict_formats_screens_iterator(formats.data());\n"
     "                sit.rem;\n"
     "                xcb_render_pictscreen_next(&sit)) {\n"
     "            for (xcb_render_pictdepth_iterator_t dit = xcb_render_pictscreen_depths_iterator(sit.data);\n"
     "                    dit.rem;\n"
     "                    xcb_render_pictdepth_next(&dit)) {\n"
     "                for (xcb_render_pictvisual_iterator_t vit = xcb_render_pictdepth_visuals_iterator(dit.data);\n"
     "                        vit.rem;\n"
     "                        xcb_render_pictvisual_next(&vit)) {\n"
     "                    s_cache.insert(vit.data->visual, vit.data->format);\n"
     "                }\n"
     "            }\n"
     "        }\n"
     "    }\n"
     "    return s_cache.value(visual, 0);\n")

# L3. glxbackend.cpp: initFbConfig() takes configs[0], i.e. the config closest
# to the requested *minimums* - and GLX_ALPHA_SIZE 0 is a minimum, so every
# stock stack hands back a 24-bit RGB config with alphaSize 0 (verified with
# tests/glxfbdump.c: indices 0..15 are 24/0, the ARGB32 ones are 16+).  KWin's
# compositing surface therefore has no alpha channel at all, which is what
# makes the per-window alpha fades and the translucent XRender shadow pictures
# blended into it look wrong.  Prefer a 32-bit ARGB config when the server
# offers one (Mesa does: 4 of them on a plain Xvfb screen).
edit("kwin/glxbackend.cpp",
     "    // Try to find a double buffered configuration\n"
     "    int count = 0;\n"
     "    GLXFBConfig *configs = glXChooseFBConfig(display(), DefaultScreen(display()), attribs, &count);\n"
     "\n"
     "    if (count > 0) {\n"
     "        fbconfig = configs[0];\n"
     "        XFree(configs);\n"
     "    }\n",
     "    // Try to find a double buffered configuration\n"
     "    int count = 0;\n"
     "    GLXFBConfig *configs = glXChooseFBConfig(display(), DefaultScreen(display()), attribs, &count);\n"
     "\n"
     "    if (count > 0) {\n"
     "        fbconfig = configs[0];\n"
     "        // Kuaternity: prefer a 32-bit ARGB config if the server offers\n"
     "        // one.  glXChooseFBConfig() sorts by closeness to the requested\n"
     "        // *minimums*, and GLX_ALPHA_SIZE 0 means \"at least zero alpha\n"
     "        // bits\", so configs[0] is a 24-bit RGB config with alphaSize 0 on\n"
     "        // every driver.  The compositing window is then created from a\n"
     "        // visual that has no alpha channel, and both the per-window alpha\n"
     "        // fades and the translucent XRender shadow pictures that the GL\n"
     "        // scene blends into that surface lose their alpha.  Mesa exposes\n"
     "        // 32-bit ARGB double-buffered renderable configs (see\n"
     "        // tests/glxfbdump.c), so take the first one.\n"
     "        for (int i = 0; i < count; ++i) {\n"
     "            int bufferSize = 0;\n"
     "            int alphaSize = 0;\n"
     "            glXGetFBConfigAttrib(display(), configs[i], GLX_BUFFER_SIZE, &bufferSize);\n"
     "            glXGetFBConfigAttrib(display(), configs[i], GLX_ALPHA_SIZE, &alphaSize);\n"
     "            if (bufferSize == 32 && alphaSize >= 8) {\n"
     "                fbconfig = configs[i];\n"
     "                kDebug(1212) << \"Using 32-bit ARGB framebuffer config #\" << i\n"
     "                             << \"- per-window alpha fades and translucent shadows keep their alpha\";\n"
     "                break;\n"
     "            }\n"
     "        }\n"
     "        XFree(configs);\n"
     "    }\n")

# ---- M: Qt graphics system defaults to Raster; Native is deprecated --------
# Two user-visible problems in the compositing KCM (kwin/kcmkwin/kwincompositing):
#
# M1. The "Qt graphics system" combobox labels the native (X11) paint engine
#     plainly as "Native".  Qt 4.8 deprecated it (QApplication::setGraphicsSystem
#     is a no-op for "native" unless Qt was built with it, and it disappears in
#     Qt 5), so the label has to say so.
edit("kwin/kcmkwin/kwincompositing/main.ui",
     "           <item>\n"
     "            <property name=\"text\">\n"
     "             <string>Native</string>\n"
     "            </property>\n"
     "           </item>\n"
     "           <item>\n"
     "            <property name=\"text\">\n"
     "             <string>Raster</string>\n"
     "            </property>\n"
     "           </item>\n"
     "          </widget>\n"
     "         </item>\n"
     "        </layout>\n",
     "           <item>\n"
     "            <property name=\"text\">\n"
     "             <string>Native (Deprecated)</string>\n"
     "            </property>\n"
     "           </item>\n"
     "           <item>\n"
     "            <property name=\"text\">\n"
     "             <string>Raster</string>\n"
     "            </property>\n"
     "           </item>\n"
     "          </widget>\n"
     "         </item>\n"
     "        </layout>\n")

# M2. load() derived the default from a one-pixel probe ("does this Qt build
#     still ship the X11 paint engine?") and thereby *always* chose native on
#     X11, and suggestGraphicsSystem() forced index 0 (native) whenever the
#     user touched the compositing-type combobox with compositing disabled or
#     the XRender backend selected - i.e. switching backends silently reset
#     the graphics system away from what the user picked.  Raster is the
#     default now, and an explicit choice is never overwritten.
edit("kwin/kcmkwin/kwincompositing/main.cpp",
     "    originalGraphicsSystem = config.readEntry(\"GraphicsSystem\", KQString());\n"
     "    if (originalGraphicsSystem.isEmpty()) { // detect system default\n"
     "        KQPixmap pix(1,1);\n"
     "        KQPainter p(&pix);\n"
     "        originalGraphicsSystem = (p.paintEngine()->type() == KQPaintEngine::X11) ? \"native\" : \"raster\";\n"
     "        p.end();\n"
     "    }\n"
     "    ui.graphicsSystem->setCurrentIndex((originalGraphicsSystem == \"native\") ? 0 : 1);\n",
     "    originalGraphicsSystem = config.readEntry(\"GraphicsSystem\", KQString());\n"
     "    if (originalGraphicsSystem.isEmpty()) { // Kuaternity: default to raster\n"
     "        // Upstream probed the paint engine of a 1x1 pixmap (\"native\" if\n"
     "        // this Qt build still ships the X11 engine) and therefore always\n"
     "        // started on native on X11.  The native engine is deprecated, so\n"
     "        // raster is the default; an explicit choice in kwinrc still wins.\n"
     "        originalGraphicsSystem = \"raster\";\n"
     "    }\n"
     "    // combobox: 0 = Native (Deprecated), 1 = Raster\n"
     "    ui.graphicsSystem->setCurrentIndex((originalGraphicsSystem == \"native\") ? 0 : 1);\n")

edit("kwin/kcmkwin/kwincompositing/main.cpp",
     "void KWinCompositingConfig::suggestGraphicsSystem()\n"
     "{\n"
     "    if (!ui.useCompositing->isChecked() || ui.compositingType->currentIndex() == XRENDER_INDEX)\n"
     "        ui.graphicsSystem->setCurrentIndex(0);\n"
     "}\n",
     "void KWinCompositingConfig::suggestGraphicsSystem()\n"
     "{\n"
     "    // Kuaternity: raster (index 1) is the default for every backend, and\n"
     "    // selecting a compositing mode must never reset an explicit native\n"
     "    // choice back to native - nor force native when the user never\n"
     "    // chose anything.  Only an untouched kwinrc gets the default.\n"
     "    if (originalGraphicsSystem.isEmpty())\n"
     "        ui.graphicsSystem->setCurrentIndex(1);\n"
     "}\n")

# ---- O: KRunner dialog background - always opaque, never transparent/black --
# KRunnerDialog sets WA_TranslucentBackground and a transparent palette, then
# paintEvent() uses CompositionMode_Source to paint ONLY the Plasma FrameSvg.
# When theming fails (e.g. the configured theme lacks dialogs/krunner.svgz, or
# the air theme directory is absent altogether) paintFrame() paints nothing,
# leaving the dialog transparent or solid black.  Fill an opaque theme color
# first so the dialog always has a visible background; SourceOver lets the
# themed frame paint over it when available.
edit("krunner/krunnerdialog.cpp",
     "void KRunnerDialog::paintEvent(KQPaintEvent *e)\n"
     "{\n"
     "    KQPainter p(this);\n"
     "    p.setCompositionMode(KQPainter::CompositionMode_Source);\n"
     "    p.setClipRect(e->rect());\n"
     "    //kDebug() << \"clip rect set to: \" << e->rect();\n"
     "\n"
     "    m_background->paintFrame(&p);\n"
     "}\n",
     "void KRunnerDialog::paintEvent(KQPaintEvent *e)\n"
     "{\n"
     "    KQPainter p(this);\n"
     "    p.setClipRect(e->rect());\n"
     "    // Always paint an opaque background so the dialog is never transparent\n"
     "    // or solid black when the Plasma theme frame is unavailable (e.g. a\n"
     "    // missing dialogs/krunner.svgz).  SourceOver lets the themed frame\n"
     "    // paint over the opaque base instead of overwriting it.\n"
     "    p.fillRect(e->rect(), Plasma::Theme::defaultTheme()->color(Plasma::Theme::BackgroundColor));\n"
     "    p.setCompositionMode(KQPainter::CompositionMode_SourceOver);\n"
     "    m_background->paintFrame(&p);\n"
     "}\n")

# ---- N: source the external-toolkits Qt 5 / Qt 6 env snippet --------------
# kuaternity-external-toolkits ships the System Settings KCM that configures
# the themes of host GTK 3/GTK 4 and Qt 5/Qt 6 applications, plus a small
# shell snippet that exports QT_QPA_PLATFORMTHEME for qt5ct/qt6ct.  startkde
# sources that snippet when the package is installed, so a host without
# qt5ct/qt6ct keeps the plain platform theme.
edit("startkde.cmake",
     "export GTK_EXE_PREFIX=@CMAKE_INSTALL_PREFIX@\n",
     "export GTK_EXE_PREFIX=@CMAKE_INSTALL_PREFIX@\n"
     "\n"
     "# Kuaternity: Qt 5 / Qt 6 theming for host applications\n"
     "# (kuaternity-external-toolkits).  The snippet decides on its own whether\n"
     "# qt5ct/qt6ct is really installed, so nothing is exported on a host that\n"
     "# has neither.\n"
     'if test -f "@CMAKE_INSTALL_PREFIX@/share/externaltoolkits/qt-env.sh"; then\n'
     '    . "@CMAKE_INSTALL_PREFIX@/share/externaltoolkits/qt-env.sh"\n'
     "fi\n")

print("startkde PATH/GTK defaults, modern-GL fixes, XRender fallback and 32-bit ARGB fixes applied")
print("compositing KCM: Native (Deprecated) label, Raster default, no backend-switch reset")
print("startkde sources the external-toolkits qt-env.sh snippet")
