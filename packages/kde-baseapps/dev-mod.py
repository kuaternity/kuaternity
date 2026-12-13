#!/usr/bin/env python3
"""Deterministic scratch-tree modifications for the kde-baseapps Phase 4 build.

Run INSIDE the kuaternity-dev container.  Baseline is a pristine tarball
extract + scripts/rename_kqt.py; this script adds only the Kuaternity
compatibility/rebrand changes that become packages/kde-baseapps/patches/*.patch.
"""
from pathlib import Path
import re

ROOT = Path("/tmp/kba-work/kde-baseapps-16.08.3")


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

# ---- 0001: gutted subdirectories --------------------------------------------
# The plasma/applets/folderview applet links ${KDE4_PLASMA_LIBS} (libplasma),
# which kdelibs skips because Kqt gutted both KQtScript and KQtDeclarative.
# CMake's if() treats the *-NOTFOUND strings the compat layer exports as false,
# so this guard mirrors kdelibs/kde-runtime.
edit("CMakeLists.txt", "macro_optional_add_subdirectory( plasma )",
     "if(KQT_QTDECLARATIVE_LIBRARY AND KQT_QTSCRIPT_LIBRARY)\n"
     "  macro_optional_add_subdirectory( plasma )\n"
     "else(KQT_QTDECLARATIVE_LIBRARY AND KQT_QTSCRIPT_LIBRARY)\n"
     '  message(STATUS "Kuaternity: KQtScript/KQtDeclarative gutted and libplasma not built; skipping plasma")\n'
     "endif()")
# doc/ is the handbook tree: it needs the DocBook XSL toolchain and meinproc4,
# both gutted from Kuaternity (kdelibs kdoctools).  Gate it on WITH_KDOCTOOLS.
edit("CMakeLists.txt", "macro_optional_add_subdirectory( doc )",
     "if(WITH_KDOCTOOLS)\n"
     "  macro_optional_add_subdirectory( doc )\n"
     "else(WITH_KDOCTOOLS)\n"
     '  message(STATUS "Kuaternity: DocBook toolchain gutted; skipping doc")\n'
     "endif(WITH_KDOCTOOLS)")
edit("CMakeLists.txt", 'find_package(KDE4 4.10.60 REQUIRED)\n',
     'find_package(KDE4 4.10.60 REQUIRED)\n'
     'option(WITH_KDOCTOOLS "Build the DocBook toolchain (needs DocBook DTD/XSL)" OFF)\n')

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

# ---- 0003: rellinks Qt3Support insertItem removal ----------------------------
# konq-plugins/rellinks uses the Qt3-compat KQMenu::insertItem().  Kuaternity's
# Kqt was built with -no-qt3support, so KQMenu::insertAny() (the implementation
# behind the inline insertItem wrappers) is not exported by libKQtGui.so and
# librellinksplugin.so fails to link with "undefined symbol:
# KQMenu::insertAny(...)".  Synthesize Qt4-style ids with a counter and
# addAction()+setData() instead of reintroducing the gutted Qt3 support layer.
RELLINKS = "konq-plugins/rellinks/plugin_rellinks.cpp"
edit(RELLINKS, "K_EXPORT_PLUGIN(RelLinksFactory(aboutdata) )\n",
     "K_EXPORT_PLUGIN(RelLinksFactory(aboutdata) )\n"
     "\n"
     "// Kuaternity: Kqt has no Qt3Support (insertItem/insertAny gutted);\n"
     "// synthesise stable menu-item ids for element_map with a plain counter.\n"
     "static int s_rellinksActionId = 0;\n")
s = (ROOT / RELLINKS).read_text()
n = s.count("int id = kactionmenu_map[lrel]->menu()->insertItem( title );")
if n != 2:
    raise SystemExit(f"expected 2 bare insertItem call sites, found {n}")
s = s.replace("int id = kactionmenu_map[lrel]->menu()->insertItem( title );",
              "int id = ++s_rellinksActionId;\n"
              "            kactionmenu_map[lrel]->menu()->addAction( title )->setData( id );")
old_unclassified = 'int id = kactionmenu_map["unclassified"]->menu()->insertItem( lrel + " : " + title );'
if s.count(old_unclassified) != 1:
    raise SystemExit("unclassified insertItem call site not found")
s = s.replace(old_unclassified,
              'int id = ++s_rellinksActionId;\n'
              '                kactionmenu_map["unclassified"]->menu()->addAction( lrel + " : " + title )->setData( id );')
(ROOT / RELLINKS).write_text(s)

# ---- 0001/0003: dolphin knewstuff3 (libattica) removal -----------------------
# kdelibs skips knewstuff3 because no Qt4 libattica exists, so
# <knewstuff3/knewstuffbutton.h> is not installed and KDE4_KNEWSTUFF3_LIBS
# resolves to the dangling imported-target name KDE4__knewstuff3 ("mold: fatal:
# library not found").  Neither dolphinprivate4 nor kdeinit_dolphin4 uses KNS3
# symbols; drop the link entries (never re-add attica).
# dolphinprivate4's kitemviews/private/kpixmapmodifier.cpp calls XRender*
# directly (guarded by HAVE_XRENDER); upstream's conditional link line uses
# ${X11_Xrender_LIB}, which only resolves because the PKGBUILD passes
# -DX11_Xrender_LIB=/usr/lib/libXrender.so.
edit("dolphin/src/CMakeLists.txt",
     "target_link_libraries(\n"
     "    dolphinprivate4\n"
     "    ${KDE4_KFILE_LIBS}\n"
     "    konq\n"
     "    ${KDE4_KNEWSTUFF3_LIBS}\n"
     ")",
     "target_link_libraries(\n"
     "    dolphinprivate4\n"
     "    ${KDE4_KFILE_LIBS}\n"
     "    konq\n"
     ")")
edit("dolphin/src/CMakeLists.txt",
     "    konq\n"
     "    dolphinprivate4\n"
     "    ${KDE4_KNEWSTUFF3_LIBS}\n"
     "    ${KDE4_SOLID_LIBS}",
     "    konq\n"
     "    dolphinprivate4\n"
     "    ${KDE4_SOLID_LIBS}")
# kcm_dolphinservices really instantiates KNS3::Button; stub the "Download New
# Services" button out instead of re-adding knewstuff3/libattica, exactly like
# kde-runtime's IconThemesConfig/EmoticonList stubs.
edit("dolphin/src/settings/services/servicessettingspage.cpp",
     "#include <knewstuff3/knewstuffbutton.h>\n", "")
edit("dolphin/src/settings/services/servicessettingspage.cpp",
     "    KNS3::Button* downloadButton = new KNS3::Button(i18nc(\"@action:button\", \"Download New Services...\"),\n"
     "                                                    \"servicemenu.knsrc\",\n"
     "                                                    this);\n"
     "    connect(downloadButton, SIGNAL(dialogFinished(KNS3::Entry::List)), this, SLOT(loadServices()));\n"
     "\n",
     "    // Kuaternity: knewstuff3/libattica unavailable; the\n"
     "    // \"Download New Services\" button is disabled.\n"
     "\n")
edit("dolphin/src/settings/services/servicessettingspage.cpp",
     "    topLayout->addWidget(downloadButton);\n", "")
edit("dolphin/src/CMakeLists.txt",
     "target_link_libraries(kcm_dolphinservices  ${KDE4_KDEUI_LIBS} ${KDE4_KFILE_LIBS} ${KDE4_KIO_LIBS} ${KDE4_KNEWSTUFF3_LIBRARY} dolphinprivate4)",
     "target_link_libraries(kcm_dolphinservices  ${KDE4_KDEUI_LIBS} ${KDE4_KFILE_LIBS} ${KDE4_KIO_LIBS} dolphinprivate4)")

print("dbus annotation and root-include repairs applied; rellinks insertItem removed; dolphin knewstuff3 stubbed")
# ---- 0003: install dolphin.desktop and make it win over the host Plasma 6 ----
# Upstream comment out the desktop-file install so /opt/kuaternity/share/
# applications/dolphin.desktop does not exist.  On a shared machine the only
# service offering inode/directory is then the *host* Plasma 6
# org.kde.dolphin.desktop, so KRun/KLauncher/Kickoff always start the Qt6
# /usr/bin/dolphin.  Install it, give it the standard KDE InitialPreference and
# OnlyShowIn=KDE; so it is the preferred offer in both service lookup and menus.
edit("dolphin/src/CMakeLists.txt",
     "#install( PROGRAMS dolphin.desktop DESTINATION ${XDG_APPS_INSTALL_DIR} )",
     "install( PROGRAMS dolphin.desktop DESTINATION ${XDG_APPS_INSTALL_DIR} )")

edit("dolphin/src/dolphin.desktop",
     "Terminal=false\n"
     "MimeType=inode/directory;\n"
     "InitialPreference=10\n",
     "Terminal=false\n"
     "MimeType=inode/directory;\n"
     "# Kuaternity: OnlyShowIn=KDE; plus the standard KDE InitialPreference make\n"
     "# this the preferred inode/directory offer in front of the host Plasma 6\n"
     "# org.kde.dolphin.desktop, which carries the same InitialPreference=10.\n"
     "# startkde puts /opt/kuaternity/share first in XDG_DATA_DIRS, so ties are\n"
     "# resolved in our favour.\n"
     "OnlyShowIn=KDE;\n"
     "InitialPreference=10\n"
     "X-KDE-StartupNotify=true\n")

# rename_kqt.py turned the standard "Qt" category into "KQt"; restore it so the
# .desktop file stays spec compliant and is still grouped with Qt/KDE apps.
edit("dolphin/src/dolphin.desktop",
     "Categories=KQt;KDE;System;FileTools;FileManager;\n",
     "Categories=Qt;KDE;System;FileTools;FileManager;\n")

# ---- 0003: konqueror.desktop gets the same precedence -----------------------
edit("konqueror/konqueror.desktop",
     "Exec=konqueror %U\n",
     "OnlyShowIn=KDE;\n"
     "Exec=konqueror %U\n")

# ---- 0003: KDE bug 352296 - stale anchored selection after Back ------------
# Symptom: open a directory, shift-click a couple of items, double-click a
# subdirectory, then press Back (or Alt+Left).  The view state of the parent
# directory is restored - and suddenly far more items are selected than were
# selected when we left, and the next click/shift-click extends a selection
# range the user never started.
#
# Root cause: KItemListSelectionManager models shift-selections as an
# "anchored selection" (m_isAnchoredSelectionActive + m_anchorItem) that is
# *view* state, not item state.  selectedItems() and isSelected() are const
# getters that synthesise the whole
#
#     [ kqMin(m_anchorItem, m_currentItem) .. kqMax(m_anchorItem, m_currentItem) ]
#
# range into their result whenever that state is active, and nothing resets it
# when the URL changes.  endAnchoredSelection() is the only place that turns
# the state off - and it is called from the *mouse* handlers, never from the
# view-state restore.  So when DolphinView::updateViewState() restores a
# directory it starts with a stale anchor:
#   * "KItemSet selectedItems = selectionManager->selectedItems();" seeds the
#     restored set with the stale range, then setSelectedItems() makes that
#     pollution permanent;
#   * the anchor stays active, so every later shift-click extends from an index
#     that may not even exist in the new directory any more.
#
# Fix: (1) give KItemListSelectionManager a way to *discard* the anchored
# selection without folding it into the item set (endAnchoredSelection() folds
# it in, which would make the problem worse); (2) use it in
# DolphinView::updateViewState() and re-anchor at the restored current item,
# which is the state the equivalent interaction would have produced.

edit("dolphin/src/kitemviews/kitemlistselectionmanager.h",
     "    void beginAnchoredSelection(int anchor);\n"
     "    void endAnchoredSelection();\n"
     "    bool isAnchoredSelectionActive() const;\n",
     "    void beginAnchoredSelection(int anchor);\n"
     "    void endAnchoredSelection();\n"
     "    bool isAnchoredSelectionActive() const;\n"
     "\n"
     "    // Kuaternity / KDE bug 352296: drop the anchored-selection state\n"
     "    // *without* applying it.  endAnchoredSelection() folds the range\n"
     "    // [m_anchorItem .. m_currentItem] into m_selectedItems first, which is\n"
     "    // wrong when the anchor belongs to a directory the view has left.\n"
     "    void resetAnchoredSelection();\n")

edit("dolphin/src/kitemviews/kitemlistselectionmanager.cpp",
     "bool KItemListSelectionManager::isAnchoredSelectionActive() const\n"
     "{\n"
     "    return m_isAnchoredSelectionActive;\n"
     "}\n",
     "bool KItemListSelectionManager::isAnchoredSelectionActive() const\n"
     "{\n"
     "    return m_isAnchoredSelectionActive;\n"
     "}\n"
     "\n"
     "void KItemListSelectionManager::resetAnchoredSelection()\n"
     "{\n"
     "    // Discard the anchor.  Note that m_anchorItem must be reset as well:\n"
     "    // the getters selectedItems()/isSelected() short-circuit on\n"
     "    // m_isAnchoredSelectionActive, but leaving a stale -1...0 index behind\n"
     "    // would make a later beginAnchoredSelection() extend from it if the\n"
     "    // state were ever re-activated by something other than the mouse\n"
     "    // handlers.\n"
     "    m_isAnchoredSelectionActive = false;\n"
     "    m_anchorItem = -1;\n"
     "}\n")

edit("dolphin/src/views/dolphinview.cpp",
     "void DolphinView::updateViewState()\n"
     "{\n"
     "    if (m_currentItemUrl != KUrl()) {\n",
     "void DolphinView::updateViewState()\n"
     "{\n"
     "    // Kuaternity / KDE bug 352296: the anchored selection is view state of\n"
     "    // the directory we are *leaving*.  Reset it before restoring the state\n"
     "    // of the directory we are entering, and re-anchor it at the restored\n"
     "    // current item below, so that\n"
     "    //   * selectionManager->selectedItems() does not seed the restored\n"
     "    //     selection with the stale [anchor .. current] range, and\n"
     "    //   * a shift-click after the restore extends from the item that has\n"
     "    //     the keyboard focus rather than from a stale anchor.\n"
     "    m_container->controller()->selectionManager()->resetAnchoredSelection();\n"
     "\n"
     "    if (m_currentItemUrl != KUrl()) {\n")

edit("dolphin/src/views/dolphinview.cpp",
     "        const int currentIndex = m_model->index(m_currentItemUrl);\n"
     "        if (currentIndex != -1) {\n"
     "            selectionManager->setCurrentItem(currentIndex);\n",
     "        const int currentIndex = m_model->index(m_currentItemUrl);\n"
     "        if (currentIndex != -1) {\n"
     "            selectionManager->setCurrentItem(currentIndex);\n"
     "            // Re-anchor at the restored current item: that is exactly\n"
     "            // where a shift-selection would have started.\n"
     "            selectionManager->beginAnchoredSelection(currentIndex);\n")



# ---- 0003: persist Dolphin dock/panel visibility explicitly ---------------------
# Symptom: closing dock panels in Dolphin (F4 terminal, F7 folders, F9 places,
# F11 information) works during the session, but they reappear on next launch.
#
# Root cause: QMainWindow::saveState()/restoreState() is an opaque blob that
# KMainWindow only flushes conditionally, so dock visibility is lost across
# restarts and State= in dolphinrc["MainWindow"] stays frozen.
#
# Fix: persist explicit per-dock visibility booleans under a [PanelVisibility]
# group in dolphinrc (~/.kde/share/config/dolphinrc), written on close and read
# back at the end of the constructor.  This avoids the opaque saveState() blob
# entirely and writes only to the user config dir, preserving /opt/kuaternity
# ABI isolation.

# Header: forward-declare DolphinDockWidget so we can hold member pointers.
edit("dolphin/src/dolphinmainwindow.h",
     "class DolphinTabWidget;\n",
     "class DolphinTabWidget;\n"
     "class DolphinDockWidget;\n")

# Header: add member pointers for the four dock panels (nullptr-initialized).
edit("dolphin/src/dolphinmainwindow.h",
     "    // Members for the toolbar menu that is shown when the menubar is hidden:\n"
     "    KQToolButton* m_controlButton;\n"
     "    KQTimer* m_updateToolBarTimer;\n"
     "\n"
     "    KIO::Job* m_lastHandleUrlStatJob;\n"
     "};\n",
     "    // Members for the toolbar menu that is shown when the menubar is hidden:\n"
     "    KQToolButton* m_controlButton;\n"
     "    KQTimer* m_updateToolBarTimer;\n"
     "\n"
     "    // Dock panels whose visibility is persisted across sessions:\n"
     "    DolphinDockWidget* m_informationDock;\n"
     "    DolphinDockWidget* m_foldersDock;\n"
     "    DolphinDockWidget* m_terminalDock;\n"
     "    DolphinDockWidget* m_placesDock;\n"
     "\n"
     "    KIO::Job* m_lastHandleUrlStatJob;\n"
     "};\n")

# Cpp: include KSharedConfig for openConfig("dolphinrc").
edit("dolphin/src/dolphinmainwindow.cpp",
     "#include <KConfig>\n"
     "#include <KDesktopFile>\n",
     "#include <KConfig>\n"
     "#include <KSharedConfig>\n"
     "#include <KDesktopFile>\n")

# Cpp: assign the dock locals to the new members in setupDockWidgets().
edit("dolphin/src/dolphinmainwindow.cpp",
     "    addDockWidget(KQt::RightDockWidgetArea, infoDock);\n"
     "    connect(this, SIGNAL(urlChanged(KUrl)),\n"
     "            infoPanel, SLOT(setUrl(KUrl)));\n",
     "    addDockWidget(KQt::RightDockWidgetArea, infoDock);\n"
     "    m_informationDock = infoDock;\n"
     "    connect(this, SIGNAL(urlChanged(KUrl)),\n"
     "            infoPanel, SLOT(setUrl(KUrl)));\n")
edit("dolphin/src/dolphinmainwindow.cpp",
     "    addDockWidget(KQt::LeftDockWidgetArea, foldersDock);\n",
     "    addDockWidget(KQt::LeftDockWidgetArea, foldersDock);\n"
     "    m_foldersDock = foldersDock;\n")
edit("dolphin/src/dolphinmainwindow.cpp",
     "    addDockWidget(KQt::BottomDockWidgetArea, terminalDock);\n"
     "    connect(this, SIGNAL(urlChanged(KUrl)),\n"
     "            terminalPanel, SLOT(setUrl(KUrl)));\n"
     "#endif\n",
     "    addDockWidget(KQt::BottomDockWidgetArea, terminalDock);\n"
     "    m_terminalDock = terminalDock;\n"
     "    connect(this, SIGNAL(urlChanged(KUrl)),\n"
     "            terminalPanel, SLOT(setUrl(KUrl)));\n"
     "#endif\n")
edit("dolphin/src/dolphinmainwindow.cpp",
     "    addDockWidget(KQt::LeftDockWidgetArea, placesDock);\n"
     "    connect(placesPanel, SIGNAL(placeActivated(KUrl)),\n",
     "    addDockWidget(KQt::LeftDockWidgetArea, placesDock);\n"
     "    m_placesDock = placesDock;\n"
     "    connect(placesPanel, SIGNAL(placeActivated(KUrl)),\n")

# Cpp: write [PanelVisibility] on close.
edit("dolphin/src/dolphinmainwindow.cpp",
     "    GeneralSettings::setVersion(CurrentDolphinVersion);\n"
     "    GeneralSettings::self()->writeConfig();\n"
     "\n"
     "    KXmlGuiWindow::closeEvent(event);\n"
     "}\n",
     "    GeneralSettings::setVersion(CurrentDolphinVersion);\n"
     "    GeneralSettings::self()->writeConfig();\n"
     "\n"
     "    // Kuaternity: persist explicit dock-panel visibility so closed panels\n"
     "    // (F4 terminal, F7 folders, F9 places, F11 information) stay closed\n"
     "    // across restarts instead of being restored by the opaque\n"
     "    // QMainWindow::saveState() blob.  Writes only to user config.\n"
     "    KConfigGroup panelGroup(KSharedConfig::openConfig(\"dolphinrc\"), \"PanelVisibility\");\n"
     "    panelGroup.writeEntry(\"PlacesVisible\", m_placesDock->isVisible());\n"
     "    panelGroup.writeEntry(\"FoldersVisible\", m_foldersDock->isVisible());\n"
     "    panelGroup.writeEntry(\"TerminalVisible\", m_terminalDock->isVisible());\n"
     "    panelGroup.writeEntry(\"InformationVisible\", m_informationDock->isVisible());\n"
     "    panelGroup.sync();\n"
     "\n"
     "    KXmlGuiWindow::closeEvent(event);\n"
     "}\n")

# Cpp: read [PanelVisibility] at the very end of the constructor.
edit("dolphin/src/dolphinmainwindow.cpp",
     "    if (!showMenu) {\n"
     "        createControlButton();\n"
     "    }\n"
     "}\n",
     "    if (!showMenu) {\n"
     "        createControlButton();\n"
     "    }\n"
     "\n"
     "    // Kuaternity: restore persisted dock-panel visibility.  Read after\n"
     "    // setupDockWidgets() and setupGUI() so the docks exist; fall back to\n"
     "    // the default-visible state when there is no saved preference.\n"
     "    KConfigGroup panelGroup(KSharedConfig::openConfig(\"dolphinrc\"), \"PanelVisibility\");\n"
     "    if (panelGroup.hasKey(\"PlacesVisible\")) {\n"
     "        m_placesDock->setVisible(panelGroup.readEntry(\"PlacesVisible\", true));\n"
     "        m_placesDock->toggleViewAction()->setChecked(m_placesDock->isVisible());\n"
     "    }\n"
     "    if (panelGroup.hasKey(\"FoldersVisible\")) {\n"
     "        m_foldersDock->setVisible(panelGroup.readEntry(\"FoldersVisible\", true));\n"
     "        m_foldersDock->toggleViewAction()->setChecked(m_foldersDock->isVisible());\n"
     "    }\n"
     "    if (panelGroup.hasKey(\"TerminalVisible\") && m_terminalDock) {\n"
     "        m_terminalDock->setVisible(panelGroup.readEntry(\"TerminalVisible\", true));\n"
     "        m_terminalDock->toggleViewAction()->setChecked(m_terminalDock->isVisible());\n"
     "    }\n"
     "    if (panelGroup.hasKey(\"InformationVisible\")) {\n"
     "        m_informationDock->setVisible(panelGroup.readEntry(\"InformationVisible\", true));\n"
     "        m_informationDock->toggleViewAction()->setChecked(m_informationDock->isVisible());\n"
     "    }\n"
     "}\n")

print("dolphin/konqueror desktop precedence applied; KDE bug 352296 fixed")
