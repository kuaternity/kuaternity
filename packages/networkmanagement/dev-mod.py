#!/usr/bin/env python3
"""Deterministic scratch-tree modifications for the networkmanagement 0.9.0.11 build.

Run INSIDE the kuaternity-dev container.  Baseline is a pristine tarball
extract + scripts/rename_kqt.py; this script adds only the Kuaternity
compatibility/gutting changes that become packages/networkmanagement/patches/*.patch.
"""
from pathlib import Path
import re

ROOT = Path("/tmp/networkmanagement-work/networkmanagement-0.9.0.11")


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

print("networkmanagement scratch modifications applied")

# ============================================================================
# networkmanagement 0.9.0.11 - Kuaternity port
#
# The whole tree talks to NetworkManager over QtDBus; the only hard dependency
# on the 2013-era NetworkManager stack is
#   * find_package(NetworkManager)  (kde-workspace's FindNetworkManager.cmake,
#     which looks for NetworkManager.h + libnm-util/libnm-glib), and
#   * the NM 0.9 enums from that NetworkManager.h,
#   * 39 files including <nm-setting-*.h> (libnm-util's per-setting headers).
# NetworkManager 1.0 removed NetworkManager.h/libnm-util/libnm-glib in favour
# of libnm, which still ships *every* enum this code references (plus a
# NetworkManager.h with all of them).  So the port is a header shim plus the
# libnm include path - no behavioural changes.
# ============================================================================

import shutil
import re as _re

# ---- 0001: gut tests/ (KDE4_BUILD_TESTS builds them otherwise) -----------
_tests = ROOT / "tests"
if _tests.is_dir():
    shutil.rmtree(_tests)
    print("  gutted tests/")
edit("CMakeLists.txt", "        add_subdirectory(tests)\n", "")

# ---- 0001: drop the libnm-util/libnm-glib requirement ---------------------
# Everything from find_package(NetworkManager) to endif(NETWORKMANAGER_FOUND) is
# replaced by the libnm probe.  The NiM gutted `solid/networkmanager-0.9` Solid
# backend is *not* needed: nothing in this tree uses the NM 0.9 GObject API
# (the two matches for "nm-glib" in the tarball are comments), and it needs the
# ${KDEBASE_WORKSPACE_SOURCE_DIR}/libs include that does not exist here.
OLD_NM_BLOCK_START = "find_package(NetworkManager ${MINIMUM_NM_VERSION_REQUIRED})\n"

def strip_include_dirs(txt):
    # remove the two libnm-util/libnm-glib include dirs and the FindNetworkManager
    # include dir from every include_directories() call.
    import re
    txt = txt.replace("   ${NETWORKMANAGER_INCLUDE_DIRS}\n", "")
    txt = txt.replace("${NM-UTIL_INCLUDE_DIRS}\n", "")
    txt = txt.replace("${NM-GLIB_INCLUDE_DIRS}\n", "")
    txt = txt.replace("   ${NETWORKMANAGER_INCLUDE_DIRS}", "")
    txt = txt.replace("${NM-UTIL_INCLUDE_DIRS}", "")
    txt = txt.replace("${NM-GLIB_INCLUDE_DIRS}", "")
    return txt

_cl = ROOT / "CMakeLists.txt"
_s = _cl.read_text()
_start = _s.find(OLD_NM_BLOCK_START)
if _start < 0:
    raise SystemExit("MISSING: find_package(NetworkManager ...) block not found")
_end_marker = "endif(NETWORKMANAGER_FOUND)\n"
_end = _s.find(_end_marker, _start)
if _end < 0:
    raise SystemExit("MISSING: endif(NETWORKMANAGER_FOUND) not found")
_end += len(_end_marker)

NEW_NM_BLOCK = '''# Kuaternity: NetworkManager 0.9.x's libnm-util/libnm-glib and the old
# NetworkManager.h are gone since NetworkManager 1.0.  libnm replaced them and
# still ships every enum this tree references, so probe libnm via pkg-config
# and translate the old header name with the bundled nm09compat shim.
find_package(PkgConfig)
pkg_check_modules(LIBNM REQUIRED libnm)
set(NETWORKMANAGER_FOUND TRUE)
set(NETWORKMANAGER_VERSION "1.0.0")
macro_log_feature(LIBNM_FOUND "libnm" "NetworkManager client library"
    "https://gitlab.freedesktop.org/NetworkManager/NetworkManager" TRUE
    "1.0" "Provides the NM 0.9 enums the KDE4 network management stack needs")

configure_file(backends/NetworkManager/config-nm09backend.h.cmake ${CMAKE_CURRENT_BINARY_DIR}/backends/NetworkManager/config-nm09backend.h )

set(NM_0_9 TRUE)
add_definitions(-DMINIMUM_NM_VERSION_REQUIRED=\\"${MINIMUM_NM_VERSION_REQUIRED}\\")
include_directories(
   ${LIBNM_INCLUDE_DIRS}
   ${CMAKE_CURRENT_SOURCE_DIR}/nm09compat
   ${CMAKE_CURRENT_BUILD_DIR}
   solidcontrolfuture/libs
   ${KDE4_INCLUDE_DIR}/solid/control
)

add_subdirectory(solidcontrolfuture)
add_subdirectory(applet)
add_subdirectory(backends)
add_subdirectory(dataengine)
add_subdirectory(libs)
add_subdirectory(settings)
add_subdirectory(vpnplugins)
add_subdirectory(kded)

# This is unmaintained, do not use it.
#add_subdirectory(monolithic)

install( FILES networkmanagement.notifyrc DESTINATION ${DATA_INSTALL_DIR}/networkmanagement )
'''

_s = _s[:_start] + NEW_NM_BLOCK + _s[_end:]
_cl.write_text(_s)
print("  CMakeLists.txt: libnm replaces FindNetworkManager/libnm-util")

# Remove the solid/networkmanager-0.9 backend (it includes ${KDEBASE_WORKSPACE_...}
# and builds a Solid plugin our Solid does not use).
_scf = ROOT / "solidcontrolfuture" / "solid" / "CMakeLists.txt"
if _scf.is_file():
    _t = _scf.read_text()
    _t = _t.replace("add_subdirectory(modemmanager-0.5)", "add_subdirectory(modemmanager-0.5)")
    # Kuartner: the Solid NM-0.9 backend forward-declares the NetworkManager
    # GObject types (typedef struct _NMAccessPoint NMAccessPoint; ...), which
    # clash with libnm's own declarations in nm-access-point.h.  It cannot be
    # ported without rewriting it against the libnm GObject API - out of scope
    # here (the rename left it unbuilt, and the KDE NetworkManager tray applet
    # does not use Solid for its NM connection anyway).
    _t = _t.replace('add_subdirectory(modemmanager-0.5)', 'add_subdirectory(modemmanager-0.5)\n# Kuartner: solid/networkmanager-0.9 needs the removed libnm-util GObject API; not built.')
    _scf.write_text(_t)
    print("  solidcontrolfuture/solid: networkmanager-0.9 backend disabled")

# The ${NM-UTIL_INCLUDE_DIRS} references in that file are now dead but harmless;
# drop them anyway so no NOT-found variable ends up in an include_directories().
for p in sorted((ROOT / "solidcontrolfuture").rglob("CMakeLists.txt")):
    _t = p.read_text()
    _t2 = strip_include_dirs(_t)
    if _t2 != _t:
        p.write_text(_t2)
        print("  cleaned libnm-util include dirs in " + str(p.relative_to(ROOT)))

# ---- 0001: NetworkManager.h and nm-setting-*.h includes --------------------
# libnm's per-setting headers refuse to be included on their own ("Only
# <NetworkManager.h> can be included directly"), so every <nm-setting-*.h> is
# rewritten to the shim, which includes the umbrella libnm/NetworkManager.h.
def rewrite_includes(rel, repls):
    p = ROOT / rel
    s = p.read_text()
    for old, new in repls:
        s = s.replace(old, new)
    p.write_text(s)

shim = ROOT / "nm09compat"
shim.mkdir(exist_ok=True)
(shim / "NetworkManager.h").write_text('''/* Kuaternity: NetworkManager 0.9 -> libnm compatibility shim.
 *
 * KDE 4's networkmanagement 0.9.0.11 only needs the NM 0.9 *enums*
 * (NM_STATE_*, NM_DEVICE_STATE_*, NM_ACTIVE_CONNECTION_STATE_*,
 * NM_VPN_CONNECTION_STATE_*, NM_802_11_MODE_*, NM_DEVICE_TYPE_*, the
 * NM_SETTING_* constants and the NM_DBUS_* D-Bus names).  NetworkManager 1.0
 * moved all of them into libnm and kept them bit-for-bit compatible, so
 * including libnm's own NetworkManager.h is enough - with two exceptions:
 *
 *   * NM_CHECK_VERSION(), which was removed with libnm 1.0.  libnm is newer
 *     than every version this code asks about, so it always evaluates true.
 */
#ifndef KQT_NM09_COMPAT_H
#define KQT_NM09_COMPAT_H

/* glib/gio is pulled in by libnm/NetworkManager.h, and Gio's
 * GDBusIntrospection tables use `signals` as a *struct field name*.  KQt (like
 * Qt 4) #defines the keywords `signals` to `protected` and `slots`/`emit` to
 * nothing, so the glib headers must be parsed with those keywords temporarily
 * undefined - the very same dance GStreamer and every other glib+Qt4 binding
 * does.
 */
#if defined(signals) || defined(slots) || defined(emit)
#  define KQ_NM09_KEYWORDS_DEFINED 1
#endif

#ifdef signals
#  undef signals
#endif
#ifdef slots
#  undef slots
#endif
#ifdef emit
#  undef emit
#endif

#include <libnm/NetworkManager.h>

#ifdef KQ_NM09_KEYWORDS_DEFINED
#  define signals protected
#  define slots
#  define emit
#  undef KQ_NM09_KEYWORDS_DEFINED
#endif

/* NM_CHECK_VERSION(major, minor, micro) - removed in libnm 1.0. */
#define NM_CHECK_VERSION(major, minor, micro) 1

/* D-Bus property names that NetworkManager 1.0 dropped completely.  KDE 4's
 * networkmanagement still reads them (map.contains(...)), so keep the original
 * NM 0.9 literals: modern NetworkManager never returns them, the contains()
 * check stays false and the code falls back to its default - which is exactly
 * what upstream NetworkManager does now too.
 *   "sec"                    - deprecated with wireless-security 0.9.4
 *   "network-type"           - GSM
 *   "allowed-bands"          - GSM
 */
#ifndef NM_SETTING_WIRELESS_SEC
#  define NM_SETTING_WIRELESS_SEC "sec"
#endif
#ifndef NM_SETTING_GSM_NETWORK_TYPE
#  define NM_SETTING_GSM_NETWORK_TYPE "network-type"
#endif
#ifndef NM_SETTING_GSM_NETWORK_TYPE_ANY
#  define NM_SETTING_GSM_NETWORK_TYPE_ANY 0
#endif
#ifndef NM_SETTING_GSM_ALLOWED_BANDS
#  define NM_SETTING_GSM_ALLOWED_BANDS "allowed-bands"
#endif

#endif /* KQT_NM09_COMPAT_H */
''')
print("  added nm09compat/NetworkManager.h")

for p in sorted(ROOT.rglob("*.cpp")) + sorted(ROOT.rglob("*.h")):
    s = p.read_text()
    orig = s
    s = re.sub(r'#include <nm-setting-[^>]+>',
               '#include <NetworkManager.h>', s)
    if s != orig:
        p.write_text(s)

print("networkmanagement port applied")

# ---- 0001: legacy cmake_policy(SET ... OLD) blocks ------------------------
# po/CMakeLists.txt (generated by kdelibs' Messages.sh) forces CMP0002 OLD for
# target-name uniquification.  CMake 4.5 refuses to set any policy to OLD, and
# NEW behaviour is what we want anyway (the targets it guards are unique here).
for p in sorted(ROOT.rglob("CMakeLists.txt")):
    s = p.read_text()
    s2 = s.replace("cmake_policy(SET CMP0002 OLD)",
                   "# Kuaternity: CMP0002 OLD is rejected by CMake 4.x and the NEW\n"
                   "# behaviour it asks for is already in effect.\n")
    if s2 != s:
        p.write_text(s2)
        print("  dropped legacy cmake_policy from " + str(p.relative_to(ROOT)))

# ---- 0001: libnm merged the shared ip-config properties --------------------
# libnm 1.x moved the properties that are identical for IPv4 and IPv6 from the
# per-family nm-setting-ip4-config / nm-setting-ip6-config into the shared
# nm-setting-ip-config, keeping the very same D-Bus property strings.  The
# per-family METHOD_* enums and SETTING_NAMEs stayed per-family.
# Verified against the installed libnm headers before writing this table:
# every target below is defined in /usr/include/libnm with the same value the
# per-family macro used to have.
IP_CONFIG_SHARED = (
    "ADDRESSES", "DHCP_HOSTNAME", "DNS", "DNS_SEARCH", "IGNORE_AUTO_DNS",
    "IGNORE_AUTO_ROUTES", "MAY_FAIL", "METHOD", "NEVER_DEFAULT", "ROUTES",
)
for p in sorted(ROOT.rglob("*.cpp")) + sorted(ROOT.rglob("*.h")):
    s = p.read_text()
    s2 = s
    for name in IP_CONFIG_SHARED:
        # word-boundary aware: NM_SETTING_IP4_CONFIG_METHOD must not rewrite
        # NM_SETTING_IP4_CONFIG_METHOD_AUTO (the per-family method enums are
        # still per-family in libnm).
        s2 = _re.sub(r"NM_SETTING_IP4_CONFIG_" + name + r"(?![A-Z_])",
                     "NM_SETTING_IP_CONFIG_" + name, s2)
        s2 = _re.sub(r"NM_SETTING_IP6_CONFIG_" + name + r"(?![A-Z_])",
                     "NM_SETTING_IP_CONFIG_" + name, s2)
    if s2 != s:
        p.write_text(s2)

# ---- 0001: NetworkManagerVPN.h is gone with libnm -------------------------
# libnm's NetworkManager.h includes nm-vpn-dbus-interface.h, which provides
# everything the old NetworkManagerVPN.h did (NM_VPN_CONNECTION_STATE_*).
for p in sorted(ROOT.rglob("*.cpp")) + sorted(ROOT.rglob("*.h")):
    s = p.read_text()
    if "#include <NetworkManagerVPN.h>" in s:
        p.write_text(s.replace("#include <NetworkManagerVPN.h>",
                               "#include <NetworkManager.h>"))
        print("  NetworkManagerVPN.h -> NetworkManager.h in " + str(p.relative_to(ROOT)))

# ---- 0001: kuic names unnamed layouts "q<name>Layout" -----------------------
# stock Qt 4's uic gives an unnamed layout the member name derived from its
# class (QGridLayout -> gridLayout), and KDE sources reference
# ui->gridLayout.  Kuaternity's kuic prefixes the default with "q"
# (KQGridLayout -> qgridLayout), which breaks those references.  Naming the
# layout explicitly in the .ui makes both tools generate the same member.

def _name_layout(m):
    tag = m.group(0)
    if " name=" in tag:
        return tag
    cls = _re.search(r'class="K?Q([A-Za-z]+)Layout"', tag)
    if not cls:
        return tag
    stem = cls.group(1)
    name = stem[0].lower() + stem[1:] + "Layout"
    return tag[:-1] + ' name="%s">' % name

for p in sorted(ROOT.rglob("*.ui")):
    s = p.read_text()
    s2 = _re.sub(r'<layout class="K?Q[A-Za-z]+Layout"[^>]*>', _name_layout, s)
    if s2 != s:
        p.write_text(s2)
        print("  named unnamed layouts in " + str(p.relative_to(ROOT)))

# ---- 0001: Qt3Support pixmap functions in generated auth dialogs -----------
# kuic emits `#include <Qt3Support/Q3MimeSourceFactory>` for the legacy
# <pixmapfunction>kqPixmapFromMimeSource</pixmapfunction> element.  Kuaternity's
# KQt was built with -no-qt3support (it is 100% dead weight in 2014-era KDE
# code), so the generated header cannot compile.  The dialogs in question only
# keep the element because upstream's Designer wrote it that way; removing the
# pixmap function keeps the widgets (they reference no MIME source at all).
for p in sorted(ROOT.rglob("*.ui")):
    s = p.read_text()
    s2 = s.replace(" <pixmapfunction>kqPixmapFromMimeSource</pixmapfunction>", "")
    s2 = s2.replace(" <pixmapfunction>qPixmapFromMimeSource</pixmapfunction>", "")
    if s2 != s:
        p.write_text(s2)
        print("  removed the Qt3 pixmap function from " + str(p.relative_to(ROOT)))
