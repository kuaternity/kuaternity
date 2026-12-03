#!/usr/bin/env python3
"""Deterministic scratch-tree modifications for the kdeplasma-addons 4.14.3 build.

Run INSIDE the kuaternity-dev container.  Baseline is a pristine tarball
extract + scripts/rename_kqt.py; this script adds only the Kuaternity
compatibility/gutting changes that become packages/kdeplasma-addons/patches/*.patch.
"""
from pathlib import Path
import re

ROOT = Path("/tmp/kdeplasma-addons-work/kdeplasma-addons-4.14.3")


def edit(rel, old, new, count=1):
    p = ROOT / rel
    s = p.read_text()
    n = s.count(old)
    if n < count:
        raise SystemExit(f"MISSING in {rel}: {old[:90]!r} (found {n}, want {count})")
    p.write_text(s.replace(old, new, count if count else -1))


def rewrite(rel, fn):
    p = ROOT / rel
    s = p.read_text()
    s2 = fn(s)
    if s2 != s:
        p.write_text(s2)


# ---- CMake 4.x minimum-version hygiene --------------------------------
for p in sorted(ROOT.rglob("CMakeLists.txt")) + sorted(ROOT.rglob("*.cmake")):
    rewrite(str(p.relative_to(ROOT)),
            lambda s: re.sub(r"cmake_minimum_required\s*\(\s*VERSION\s+(?:2\.[0-9]+(?:\.[0-9]+)?)(?:\s+FATAL_ERROR)?\s*\)",
                             "cmake_minimum_required(VERSION 3.10)", s))

# Some KDE 4 trees have no cmake_minimum_required at all (e.g. konsole, whose
# top-level file starts straight at project()); CMake 4 refuses to configure
# those.  Prepend the call to the top-level CMakeLists.txt only.
def ensure_minimum(rel):
    p = ROOT / rel
    if not p.is_file():
        return
    txt = p.read_text()
    if "cmake_minimum_required" in txt:
        return
    p.write_text("cmake_minimum_required(VERSION 3.10)\n\n" + txt)
    print("  added cmake_minimum_required(VERSION 3.10) to " + rel)

ensure_minimum("CMakeLists.txt")

# Belt and braces: any subdirectory CMakeLists.txt whose minimum is still below
# 3.5 (spaces inside the parentheses defeat a naive rewrite) is also fixed, and
# any that has none gets one, because CMake 4 rejects every one of them.
for p in sorted(ROOT.rglob("CMakeLists.txt")):
    txt = p.read_text()
    if "cmake_minimum_required" not in txt:
        p.write_text("cmake_minimum_required(VERSION 3.10)\n\n" + txt)
        print("  added cmake_minimum_required to " + str(p.relative_to(ROOT)))
    else:
        p.write_text(re.sub(r"cmake_minimum_required\s*\(\s*VERSION\s+(?:2\.[0-9]+(?:\.[0-9]+)?)(?:\s+FATAL_ERROR)?\s*\)",
                            "cmake_minimum_required(VERSION 3.10)", txt))

# ============================================================================
# kdeplasma-addons 4.14.3 - Kuaternity scratch edits (see the scaffold)
#
# Single, idempotent pass over the freshly-renamed BASE tree.
# ============================================================================


def _kill_subdir(cmakelists, lines):
    """Comment out the given add_subdirectory() lines in a CMakeLists.txt."""
    p = ROOT / cmakelists
    if not p.is_file():
        return
    t = p.read_text()
    for ln in lines:
        t = t.replace(ln, "# Kuaternity: gutted dependency\n")
    p.write_text(t)


def _strip_includes(rel, names):
    p = ROOT / rel
    if not p.is_file():
        return
    t = p.read_text()
    for n in names:
        t = t.replace("#include <%s>\n" % n, "")
    p.write_text(t)


def _drop_function(rel, signature):
    """Replace the whole definition starting with *signature* by an empty body."""
    p = ROOT / rel
    if not p.is_file():
        return
    lines = p.read_text().splitlines(keepends=True)
    out, i, n, dropped = [], 0, len(lines), 0
    while i < n:
        if lines[i].startswith(signature):
            # skip to the closing brace at column 0
            j = i + 1
            while j < n and not lines[j].startswith("}"):
                j += 1
            out.append(signature + "\n{\n    // Kuaternity: gutted\n}\n")
            i = j + 1
            dropped += 1
            continue
        out.append(lines[i])
        i += 1
    p.write_text("".join(out))
    return dropped


KNS3_INCLUDES = ("KNS3/Entry", "knewstuff3/entry.h",
                 "KNS3/DownloadDialog", "knewstuff3/downloaddialog.h",
                 "knewstuff3/downloadmanager.h",
                 "knewstuff3/knewstuffbutton.h")

# ---- dependencies that do not exist in Kuaternity -----------------------
edit("CMakeLists.txt", "macro_optional_find_package(KdepimLibs)\n",
     "set(KdepimLibs_FOUND FALSE CACHE BOOL \"\" FORCE)\n")
edit("CMakeLists.txt", "macro_optional_find_package(LibAttica)\n",
     "set(LibAttica_FOUND FALSE CACHE BOOL \"\" FORCE)\n")
edit("CMakeLists.txt", "macro_optional_find_package(Marble)\n",
     "set(Marble_FOUND FALSE CACHE BOOL \"\" FORCE)\n")

# ---- doc/ ---------------------------------------------------------------
_p = ROOT / "doc/CMakeLists.txt"
if _p.is_file():
    _t = _p.read_text()
    _p.write_text("if(WITH_KDOCTOOLS)\n" + _t + "\nendif(WITH_KDOCTOOLS)\n")
    print("  gated doc/CMakeLists.txt")

# ---- subdirectories that need gutted stacks -----------------------------
_kill_subdir("applets/CMakeLists.txt", (
    "  add_subdirectory(icontasks)\n",
    "    add_subdirectory(knowledgebase)\n",
    "    add_subdirectory(community)\n",
    "    add_subdirectory(social-news)\n",
    "add_subdirectory(rememberthemilk)\n",
    "add_subdirectory(webslice)\n",     # KQtWebKit gutted
    "add_subdirectory(mediaplayer)\n",  # qdbusxml2cpp annotation
))
_kill_subdir("runners/CMakeLists.txt", (
    "add_subdirectory(spellchecker)\n",  # QCA2
    "add_subdirectory(kopete)\n",        # kdepimlibs
))
_kill_subdir("wallpapers/CMakeLists.txt", ("    add_subdirectory(marble)\n",))
_kill_subdir("libs/CMakeLists.txt", ("add_subdirectory(rtm)\n",))       # QtOAuth
_kill_subdir("dataengines/CMakeLists.txt", ("add_subdirectory(rememberthemilk)\n",))
_kill_subdir("dataengines/potd/CMakeLists.txt", ("add_subdirectory(natgeo)\n",))  # KWebPage
print("  disabled the applets/runners/libs that need gutted dependencies")

# wallpapers/pattern needs KQImageBlitz (libqimageblitz is not built here)
_top = ROOT / "CMakeLists.txt"
_t = _top.read_text()
_t = _t.replace("add_subdirectory(wallpapers)\n",
                "if(KQImageBlitz_FOUND)\nadd_subdirectory(wallpapers)\n"
                "else(KQImageBlitz_FOUND)\n"
                '  message(STATUS "Kuaternity: qimageblitz unavailable; skipping wallpapers/")\n'
                "endif(KQImageBlitz_FOUND)\n")
_top.write_text(_t)
print("  gated wallpapers/ on KQImageBlitz_FOUND")

# ---- Boost --------------------------------------------------------------
_lanc = ROOT / "libs/lancelot-datamodels/CMakeLists.txt"
if _lanc.is_file():
    _t = _lanc.read_text()
    _t = _t.replace("   ${Boost_INCLUDE_DIR}", "")
    _t = _t.replace("include_directories( ${Boost_INCLUDE_DIRS}",
                    "if(Boost_INCLUDE_DIRS)\n  include_directories( ${Boost_INCLUDE_DIRS} )\nendif()")
    _lanc.write_text(_t)
    print("  made the Boost include dirs optional in lancelot-datamodels")

# ---- knewstuff3 (libattica) --------------------------------------------
# kdelibs skips knewstuff3 because no Qt4 libattica exists in the Kuaternity
# repository, so <knewstuff3/entry.h> and <knewstuff3/downloaddialog.h> are not
# installed (only a dangling KDE/KNS3 forwarding header is) and the
# KDE4_KNEWSTUFF3_LIBS target cannot link.  Strip the includes, gut the callers
# and drop the link entries - never re-add attica.

# plasmaweather: whole-function replacement of the GHNS slot
_strip_includes("libs/plasmaweather/weatherconfig.cpp", KNS3_INCLUDES)
_strip_includes("libs/plasmaweather/weatherconfig.h", KNS3_INCLUDES)
if _drop_function("libs/plasmaweather/weatherconfig.cpp",
                  "void WeatherConfig::getNewStuff()"):
    print("  gutted WeatherConfig::getNewStuff()")
edit("libs/plasmaweather/CMakeLists.txt", " ${KDE4_KNEWSTUFF3_LIBS}", "")

# pastebin: two GHNS slots
_strip_includes("applets/pastebin/pastebin.cpp", KNS3_INCLUDES)
_strip_includes("applets/pastebin/pastebin.h", KNS3_INCLUDES)
if _drop_function("applets/pastebin/pastebin.cpp", "void Pastebin::getNewStuff()"):
    print("  gutted Pastebin::getNewStuff()")
if _drop_function("applets/pastebin/pastebin.cpp", "void Pastebin::newStuffFinished()"):
    print("  gutted Pastebin::newStuffFinished()")
edit("applets/pastebin/CMakeLists.txt", " ${KDE4_KNEWSTUFF3_LIBS}", "")

# comic: the whole KNS3 updater class becomes a no-op object
for _f in ("applets/comic/configwidget.h", "applets/comic/configwidget.cpp",
           "applets/comic/comic.cpp", "applets/comic/comic.h"):
    _strip_includes(_f, KNS3_INCLUDES)

_p = ROOT / "applets/comic/configwidget.h"
if _p.is_file():
    _t = _p.read_text()
    _marker = "class ComicUpdater : public KQObject"
    _s = _t.index(_marker)
    _e = _t.index("class ConfigWidget", _s + len(_marker))
    _t = (_t[:_s]
          + "class ComicUpdater : public KQObject\n"
            "{\n"
            "    public:\n"
            "        explicit ComicUpdater( KQObject *parent = 0 ) : KQObject( parent ) {}\n"
            "        ~ComicUpdater() {}\n"
            "        void init( const KConfigGroup & ) {}\n"
            "        void load() {}\n"
            "        void save() {}\n"
            "        void applyConfig( ConfigWidget * ) {}\n"
            "        void checkForUpdate() {}\n"
            "        void checkForUpdates() {}\n"
            "        void slotUpdatesFound() {}\n"
            "        void configChanged() {}\n"
            "};\n\n"
          + _t[_e:])
    _p.write_text(_t)
    print("  gutted ComicUpdater (header)")

# and every ComicUpdater::* implementation in the .cpp, by line scan
_p = ROOT / "applets/comic/configwidget.cpp"
if _p.is_file():
    _lines = _p.read_text().splitlines(keepends=True)
    _out, _in_kns3, _dropped = [], False, 0
    for _ln in _lines:
        if "ComicUpdater::" in _ln and not _ln.startswith((" ", "\t")):
            _in_kns3, _dropped = True, _dropped + 1
            _out.append("// Kuaternity: KNS3 implementation gutted\n")
            continue
        if _in_kns3:
            if _ln.startswith("}"):
                _in_kns3 = False
            continue
        _out.append(_ln)
    _txt = "".join(_out)
    _txt = _txt.replace("#include <KNS3/Entry>\n", "")
    _txt = _txt.replace("#include <KNS3/DownloadDialog>\n", "")
    _txt = _txt.replace("#include <knewstuff3/downloadmanager.h>\n", "")
    _p.write_text(_txt)
    print("  gutted %d ComicUpdater implementations (line scan)" % _dropped)

edit("applets/comic/CMakeLists.txt", " ${KDE4_KNEWSTUFF3_LIBS}", "")
# ConfigWidget::getNewStuff() still talks to the (removed) mNewStuffDialog.
_n = _drop_function("applets/comic/configwidget.cpp", "void ConfigWidget::getNewStuff()")
if _n:
    print("  gutted ConfigWidget::getNewStuff() (%d)" % _n)

# the potd/natgeo provider: the subdirectory is added through a variable
_p = ROOT / "dataengines/potd/CMakeLists.txt"
if _p.is_file():
    _t = _p.read_text()
    _t = _t.replace("add_subdirectory(natgeo)", "")
    _p.write_text(_t)
    print("  removed the potd/natgeo provider")

# ---- comic ConfigWidget::getNewStuff (final) ----------------------------
_p = ROOT / "applets/comic/configwidget.cpp"
if _p.is_file():
    _lines = _p.read_text().splitlines(keepends=True)
    _out, _skip = [], False
    for _ln in _lines:
        if _ln.startswith("void ConfigWidget::getNewStuff()"):
            _out.append("void ConfigWidget::getNewStuff()\n{\n    // Kuaternity: gutted\n}\n")
            _skip = True
            continue
        if _skip:
            if _ln.startswith("}"):
                _skip = False
            continue
        _out.append(_ln)
    _p.write_text("".join(_out))
    print("  gutted ConfigWidget::getNewStuff() (line based)")

# and the signal/slot wiring that references it
_p = ROOT / "applets/comic/configwidget.cpp"
if _p.is_file():
    _t = _p.read_text()
    _t = _t.replace("    connect( comicUi.pushButton_GHNS, SIGNAL(clicked()), this, SLOT(getNewStuff()) );\n",
                    "    // Kuaternity: knewstuff3 gutted, GHNS button disconnected\n")
    _p.write_text(_t)

# ---- potd/natgeo --------------------------------------------------------
_p = ROOT / "dataengines/potd/CMakeLists.txt"
if _p.is_file():
    _t = _p.read_text()
    for _needle in ("add_subdirectory(natgeo)\n", "add_subdirectory(natgeo)",
                    "macro_optional_add_subdirectory(natgeo)\n"):
        _t = _t.replace(_needle, "")
    _p.write_text(_t)
    print("  removed the potd/natgeo subdirectory")

# ---- potd: the natgeo provider is defined in potd/CMakeLists.txt itself ---
# (there is no natgeo/ subdirectory - the target lives next to the others).
_p = ROOT / "dataengines/potd/CMakeLists.txt"
if _p.is_file():
    _t = _p.read_text()
    _t = _t.replace("set(potd_natgeo_provider_SRCS natgeoprovider.cpp )", "")
    _t = _t.replace("kde4_add_plugin( plasma_potd_natgeoprovider ${potd_natgeo_provider_SRCS} )", "")
    _t = _t.replace("install( TARGETS plasma_potd_natgeoprovider DESTINATION ${PLUGIN_INSTALL_DIR} )", "")
    _t = _t.replace("install( FILES natgeoprovider.desktop DESTINATION ${SERVICES_INSTALL_DIR} )", "")
    _p.write_text(_t)
    print("  gutted the potd/natgeo target")

# ---- lancelot-datamodels/kopete_interface.cpp needs KWebPage ------------
_kill_subdir("libs/lancelot-datamodels/CMakeLists.txt", ("kopete_interface.cpp",))
_p = ROOT / "libs/lancelot-datamodels/CMakeLists.txt"
if _p.is_file():
    _t = _p.read_text()
    _t = _t.replace("set(lancelot_datamodels_SRCS\n", "set(lancelot_datamodels_SRCS\n")
    _p.write_text(_t)

# lancelot-datamodels generates a D-Bus interface from a Kopete XML file whose
# types resolve to KWebPage; drop the generated source from the library.
_p = ROOT / "libs/lancelot-datamodels/CMakeLists.txt"
if _p.is_file():
    _t = _p.read_text()
    _t = _t.replace("qt4_add_dbus_interface(lancelot_datamodels_LIB_SRCS ${kopete_xml} kopete_interface)",
                    "# Kuaternity: the Kopete D-Bus interface needs KWebPage (kdewebkit gutted)")
    _p.write_text(_t)
    print("  dropped the lancelot Kopete D-Bus interface")

# The potd/natgeo target_link_libraries()/install() lines follow the plugin
# definition, so strip the whole tail once the kde4_add_plugin is gone.
_p = ROOT / "dataengines/potd/CMakeLists.txt"
if _p.is_file():
    _lines = _p.read_text().splitlines(keepends=True)
    _out = []
    for _ln in _lines:
        if "natgeo" in _ln and not _ln.lstrip().startswith("#"):
            continue
        _out.append(_ln)
    _p.write_text("".join(_out))
    print("  stripped every natgeo line from potd/CMakeLists.txt")

# Remove the natgeo provider *block* (set()..install()), not just its lines,
# so no stray ")" survives.
_p = ROOT / "dataengines/potd/CMakeLists.txt"
if _p.is_file():
    _t = _p.read_text()
    _start = _t.find("set( potd_natgeo_provider_SRCS")
    if _start != -1:
        _end = _t.find("natgeoprovider.desktop", _start)
        if _end != -1:
            _end = _t.index("\n", _end) + 1
            _t = (_t[:_start]
                  + "# Kuaternity: the natgeo provider needs KWebPage (kdewebkit gutted)\n"
                  + _t[_end:])
    _p.write_text(_t)
    print("  removed the natgeo provider block")

# Swallow the lone ")" that the earlier line-based strip left behind.
_p = ROOT / "dataengines/potd/CMakeLists.txt"
if _p.is_file():
    _t = _p.read_text()
    _t = _t.replace(
        "# Kuaternity: the natgeo provider needs KWebPage (kdewebkit gutted)\n)\n",
        "# Kuaternity: the natgeo provider needs KWebPage (kdewebkit gutted)\n")
    _p.write_text(_t)
    print("  removed the stray closing paren")

# ---- potd/natgeo: final, exact replacement of the whole upstream block ----
_p = ROOT / "dataengines/potd/CMakeLists.txt"
if _p.is_file():
    _t = _p.read_text()
    _block = ("set( potd_natgeo_provider_SRCS\n"
              "\tnatgeoprovider.cpp\n"
              ")\n"
              "\n"
              "kde4_add_plugin( plasma_potd_natgeoprovider ${potd_natgeo_provider_SRCS} )\n"
              "target_link_libraries( plasma_potd_natgeoprovider plasmapotdprovidercore ${KDE4_KIO_LIBS} ${KQT_QTGUI_LIBRARY} ${KDE4_KDECORE_LIBS} ${KDE4_KDEWEBKIT_LIBRARY})\n"
              "install( TARGETS plasma_potd_natgeoprovider DESTINATION ${PLUGIN_INSTALL_DIR} )\n"
              "install( FILES natgeoprovider.desktop DESTINATION ${SERVICES_INSTALL_DIR} )\n")
    if _block in _t:
        _t = _t.replace(
            _block,
            "# Kuaternity: the natgeo provider needs KWebPage (kdewebkit gutted)\n")
        _p.write_text(_t)
        print("  replaced the whole potd/natgeo block")
    else:
        # the block was already mangled by an earlier pass; normalise whatever is
        # left of it into a single comment line
        _lines = _t.splitlines(keepends=True)
        _out = []
        for _i, _ln in enumerate(_lines):
            if "natgeo" in _ln.lower() and not _ln.lstrip().startswith("#"):
                continue
            if _ln.rstrip("\n") == ")" and _out and not _out[-1].strip():
                continue
            _out.append(_ln)
        _p.write_text("".join(_out))
        print("  normalised the leftover natgeo lines")

# ---- lancelot-datamodels/ContactsKopete.cpp -----------------------------
# It includes the generated kopete_interface.h, which is no longer produced;
# drop the source from the library.
_p = ROOT / "libs/lancelot-datamodels/CMakeLists.txt"
if _p.is_file():
    _t = _p.read_text()
    _t = _t.replace("ContactsKopete.cpp", "")
    _t = _t.replace("${copeteinterface_SRCS}", "")
    _p.write_text(_t)
    print("  dropped ContactsKopete.cpp from lancelot-datamodels")

# ---- bare "kactivities" link line in lancelot-datamodels -----------------
# Same problem as kate: the addon links the bare name kactivities, which only
# resolves when the Kuaternity lib dir is on the linker path.
_top = ROOT / "CMakeLists.txt"
_t = _top.read_text()
if "link_directories(${LIB_INSTALL_DIR})" not in _t:
    _t = _t.replace("include (KDE4Defaults)",
                    "include (KDE4Defaults)\n"
                    "# Kuaternity: lancelot-datamodels links the bare name kactivities.\n"
                    "link_directories(${LIB_INSTALL_DIR})")
    _top.write_text(_t)
    print("  added link_directories(${LIB_INSTALL_DIR})")

# ---- lancelot: QtDisplay.h was renamed to KQtDisplay.h ------------------
# rename_kqt.py renamed the *file* but not the quoted local include that two
# sources use, so the include no longer resolves.
for _f in ("applets/lancelot/application/LancelotApplication.cpp",
           "applets/lancelot/application/LancelotApplication.h"):
    _p = ROOT / _f
    if not _p.is_file():
        continue
    _t = _p.read_text()
    _t = _t.replace('#include "QtDisplay.h"', '#include "KQtDisplay.h"')
    _p.write_text(_t)
    print("  fixed the KQtDisplay.h include in " + _f)

# ---- lancelot: ContactsKopete is gone from lancelot-datamodels ----------
_p = ROOT / "applets/lancelot/parts/PartsMergedModel.cpp"
if _p.is_file():
    _t = _p.read_text()
    _t = _t.replace("#include <Lancelot/Models/ContactsKopete>", "")
    _t = _t.replace("model = new Lancelot::Models::ContactsKopete()", "model = 0")
    _p.write_text(_t)
    print("  removed the ContactsKopete usage from PartsMergedModel.cpp")

# KQtDisplay.cpp itself still includes the pre-rename header name.
for _f in ("applets/lancelot/application/KQtDisplay.cpp",
           "applets/lancelot/application/KQtDisplay.h"):
    _p = ROOT / _f
    if not _p.is_file():
        continue
    _t = _p.read_text()
    _t = _t.replace('#include "QtDisplay.h"', '#include "KQtDisplay.h"')
    _t = _t.replace('#include <QtDisplay.h>', '#include <KQtDisplay.h>')
    _p.write_text(_t)

# The lancelot *application* (lancelot-menu) also instantiates ContactsKopete.
for _f in ("applets/lancelot/application/LancelotApplication.cpp",
           "applets/lancelot/application/LancelotApplication.h"):
    _p = ROOT / _f
    if not _p.is_file():
        continue
    _t = _p.read_text()
    _t = _t.replace("#include <Lancelot/Models/ContactsKopete>", "")
    _t = _t.replace("Lancelot::Models::ContactsKopete", "/* Kuaternity: gutted */ nullptr_t")
    _p.write_text(_t)
    print("  removed the ContactsKopete use from " + _f)

# LancelotWindow.cpp is the real user of ContactsKopete.
for _f in ("applets/lancelot/application/LancelotWindow.cpp",
           "applets/lancelot/application/LancelotWindow.h"):
    _p = ROOT / _f
    if not _p.is_file():
        continue
    _t = _p.read_text()
    _t = _t.replace("#include <Lancelot/Models/ContactsKopete>", "")
    _t = _t.replace('        m_models["Contacts"]          = new Lancelot::Models::ContactsKopete();', "")
    _p.write_text(_t)
    print("  removed the ContactsKopete use from " + _f)

print("kdeplasma-addons scratch modifications applied")
