#!/usr/bin/env python3
"""Deterministic builder for kuaternity-oxygen-icons-4.6.

Produces the "Oxygen 4.6" icon theme under
/opt/kuaternity/share/icons/oxygen-4.6 from three deterministic inputs:

  1. /workspace/icons.zip            the KDE 4.6.0 Oxygen theme extracted from a
                                     fresh openSUSE 11.4 / KDE 4.6.0 install
                                     (archive member icons/oxygen) -- this is the
                                     authentic base and always wins.
  2. /workspace/sources/oxygen-icons-14.12.3.tar.xz
                                     the *default* Oxygen icon theme of the KDE
                                     4.14 line, used purely to fill gaps so no
                                     icon falls back to hicolor or a blank.
  3. /usr/share/icons/oxygen         Arch's oxygen-icons, last-resort gap filler.

openSUSE branding and every directory that is not the Oxygen theme are dropped.
index.theme is rewritten (Name=Oxygen 4.6, Comment=KDE 4.6 Oxygen Icon Theme,
Inherits=oxygen,hicolor) and its Directories= list is regenerated from the
files that actually exist, because the stock KDE 4.6 file lists ten directories
that are absent and omits the five scalable ones.

Usage:
  build_oxygen_46.py --out <dir> [--report <file>] [--zip <path>] [--default-oxygen <tar>]
"""
import argparse
import io
import os
import posixpath
import re
import shutil
import sys
import tarfile
import zipfile
from collections import Counter, OrderedDict

ZIP_DEFAULT = "/workspace/icons.zip"
OXYGENS_TAR_DEFAULT = "/workspace/sources/oxygen-icons-14.12.3.tar.xz"
SYSTEM_OXYGEN_DEFAULT = "/usr/share/icons/oxygen"
INSTALL_TREE_DEFAULT = "/opt/kuaternity/share"

# ---------------------------------------------------------------- branding ----
# openSUSE / Novell / YaST artefacts that must never ship in the theme.
BRAND_RE = re.compile(
    r"(?i)(?:^|[-_])(?:opensuse|suse|novell|yast|zypper|apparmor|gecko|"
    r"distributor(?:[-_].*)?)(?:$|[-_])"
)
BRAND_EXACT = {
    "distributor-logo", "distributor-logo-16", "distributor-logo-22",
    "distributor-logo-32", "distributor-logo-48", "distributor-logo-64",
    "distributor-logo-128", "distributor-logo-256", "distributor-logo-symbolic",
    "yast", "yast2", "opensuse", "suse", "gecko", "novell",
}
# Anything that merely mentions "suse" inside an otherwise upstream name
# (e.g. the YaST module groups openSUSE added to the 4.6 theme).
BRAND_PREFIXES = ("package_yast_",)

# ------------------------------------------------------------- icon naming ----
# Names that a broad grep over the KDE tree produces but that are not icon
# names (QML property paths, C++ identifiers, test placeholders, file names).
NOT_AN_ICON_RE = re.compile(
    r"(?:^[A-Z]|.*\.(?:png|svg|svgz|ico|xpm|gif|jpg|jpeg)$|^model|^main|^theme|"
    r"^tooltip|^get|^Type$|^Context$|^Size$)",
)
NOT_AN_ICON_EXACT = {
    "KQIcon", "noneyet", "Type", "Context", "Size", "getData", "exec", "run",
    "model", "main", "theme", "highlight", "decoration", "Plasma", "debian",
    "getNewTheme", "sdSource", "modelData", "modelData.icon", "KQ_WS_X11",
    "ksmserver", "kwin", "systemsettings",
}
# QML/JS property paths and other dotted tokens
DOTTED_RE = re.compile(r"[.\s]")
# A name that is not a plausible freedesktop icon name is dropped.
PLAUSIBLE_RE = re.compile(r"^[a-z0-9][a-z0-9+_-]*$")

# The set of icons the KDE 4 / Plasma 4 stack asks for at runtime but that a
# 2009 icon theme cannot be expected to contain (they were added to Oxygen in
# KDE 4.7+).  They are filled from the default Oxygen theme.
EXTRA_WANTED = [
    "open-directory", "folder-new", "folder-remote", "folder-visiting",
    "user-trash-full", "media-mount", "media-eject",
    "preferences-system-windows-effect-cube",
    "preferences-system-windows-effect-cubeslide",
    "preferences-system-windows-effect-fadedesktop",
    "preferences-system-windows-effect-flipswitch",
    "preferences-system-windows-effect-blur",
    "preferences-system-windows-effect-dim-inactive",
    "preferences-system-windows-effect-scale-in",
    "preferences-system-windows-effect-slide",
    "preferences-system-windows-effect-magnifier",
    "preferences-system-windows-effect-zoom",
    "preferences-system-windows-effect-highlightwindow",
    "preferences-system-windows-effect-screenshot",
    "preferences-system-windows-effect-mousemark",
    "preferences-system-windows-effect-presentwindows",
    "preferences-system-windows-effect-desktop-grid",
    "preferences-system-windows-effect-dashboard",
    "preferences-system-windows-effect-wobblywindows",
    "preferences-system-windows-effect-magic-lamp",
    "preferences-system-windows-effect-lookingglass",
    "preferences-system-windows-effect-sheet",
    "preferences-system-windows-effect-dialog-parent",
    "preferences-system-windows-effect-fade",
    "preferences-system-windows-effect-maximize",
    "preferences-system-windows-effect-minimize-animation",
    "preferences-system-windows-effect-resize",
    "preferences-system-windows-effect-slideback",
    "preferences-system-windows-effect-snaphelper",
    "preferences-system-windows-effect-startupfeedback",
    "preferences-system-windows-effect-taskbarthumbnail",
    "preferences-system-windows-effect-thumbnailaside",
    "preferences-system-windows-effect-translucency",
    "preferences-system-windows-effect-mouse-track",
    "preferences-system-windows-effect-mouseclick",
    "preferences-system-windows-effect-screenedge",
    "preferences-system-windows-effect-windowgeometry",
    "preferences-system-windows-effect-invert",
    "preferences-system-windows-effect-dim-screen",
    "preferences-system-windows-effect-dimscreen",
    "preferences-system-windows-effect-paint-show",
    "preferences-system-windows-effect-fps-show",
    "preferences-system-windows-effect-fallapart",
    "preferences-system-windows-effect-login",
    "preferences-system-windows-effect-logout",
    "preferences-system-windows-effect-slidingpopups",
    "preferences-system-windows-effect-coverswitch",
    "preferences-system-windows-effect-glide",
    "preferences-system-windows-script-test",
    "preferences-system-windows-action",
    "preferences-system-windows-movement",
    "preferences-system-windows-switcher-big-icons",
    "preferences-system-windows-switcher-small-icons",
    "preferences-system-windows-switcher-compact",
    "preferences-system-windows-switcher-text",
    "preferences-system-windows-switcher-thumbnails",
    "preferences-system-windows-switcher-informative",
    "preferences-system-windows-switcher-present-windows",
    "preferences-system-windows-switcher-window-strip",
    "preferences-system-desktop-switcher-previews",
    "preferences-system-desktop-switcher-informative",
    "preferences-system-network-connection",
    "preferences-system-network-proxy",
    "preferences-system-network-discovery",
    "preferences-system-network-share-windows",
    "preferences-system-network-share-windows-status",
    "preferences-system-session",
    "preferences-system-splash",
    "preferences-system-ssl",
    "preferences-desktop-keyboard-shortcut",
    "preferences-desktop-keyboard-khotkeys",
    "preferences-desktop-user-account",
    "preferences-desktop-theme-style",
    "preferences-desktop-peripherals",
    "kscreensaver", "fsview", "knetattach", "kmenuedit", "kfind",
    "document-share", "document-open-recent", "folder-open-recent",
    "view-icon", "view-choose", "view-history",
    "image-jpeg", "image-png", "image-tiff", "image-gif", "image-x-xcf",
    "application-x-deb", "application-x-rpm", "application-x-zerosize",
    "text-x-cmake", "text-x-python", "text-x-qml", "text-x-java",
    "application-x-desktop", "application-x-shellscript",
    "start-here", "system-file-manager", "preferences-system-bluetooth",
    "network-wired-activated", "network-wireless-connected-25",
    "audio-card", "video-display", "drive-multidisk", "media-floppy",
    "battery-full", "battery-060", "battery-caution", "input-battery",
    "dialog-password", "dialog-scripts", "mail-mark-read", "mail-mark-unread",
]

TEXT_EXT = {
    ".desktop", ".rc", ".ui", ".kcfg", ".notifyrc", ".qml", ".js", ".theme",
    ".conf", ".cmake", ".html", ".xml", ".txt",
}
ICON_REF_RE = re.compile(
    r"""\bIcon\s*=\s*["']?([A-Za-z0-9][A-Za-z0-9+_-]{1,63})["']?"""
)


# ------------------------------------------------------------------ helpers ---
def is_branded(name: str) -> bool:
    stem = name.rsplit(".", 1)[0] if "." in name else name
    low = stem.lower()
    if low in BRAND_EXACT:
        return True
    if low.startswith(BRAND_PREFIXES):
        return True
    if BRAND_RE.search(stem):
        return True
    return False


def plausible_icon_name(name: str) -> bool:
    if not name or len(name) < 2:
        return False
    if name in NOT_AN_ICON_EXACT:
        return False
    if DOTTED_RE.search(name):
        return False
    if NOT_AN_ICON_RE.match(name):
        return False
    if not PLAUSIBLE_RE.match(name):
        return False
    return True


def read_zip_member(zf, name):
    return zf.read(name)


def walk_tree_icons(root):
    """Collect Icon= references from an installed KDE tree."""
    out = Counter()
    if not os.path.isdir(root):
        return out
    for dirpath, _dirs, files in os.walk(root):
        for fn in files:
            if not fn.endswith(tuple(TEXT_EXT)):
                continue
            p = os.path.join(dirpath, fn)
            try:
                with open(p, "r", errors="replace") as fh:
                    txt = fh.read()
            except OSError:
                continue
            for m in ICON_REF_RE.finditer(txt):
                out[m.group(1)] += 1
    return out


def tar_members(tar_path):
    """Yield (arcname, fileobj) for a .tar.xz icon theme."""
    with tarfile.open(tar_path, "r:xz") as tf:
        for m in tf:
            if not m.isfile():
                continue
            yield m.name, tf.extractfile(m)


def default_oxygen_index(tar_path):
    """Return (dirs, index_theme_text) from the *default* Oxygen tarball."""
    with tarfile.open(tar_path, "r:xz") as tf:
        for m in tf:
            if m.name.endswith("index.theme"):
                return tf.extractfile(m).read().decode("utf-8", "replace")
    return None


# --------------------------------------------------------------------- main --
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--report", default=None)
    ap.add_argument("--zip", default=ZIP_DEFAULT)
    ap.add_argument("--default-oxygen", default=OXYGENS_TAR_DEFAULT)
    ap.add_argument("--system-oxygen", default=SYSTEM_OXYGEN_DEFAULT)
    ap.add_argument("--install-tree", default=INSTALL_TREE_DEFAULT)
    a = ap.parse_args()

    out = os.path.abspath(a.out)
    if os.path.isdir(out):
        shutil.rmtree(out)
    os.makedirs(out)

    written = Counter()          # relpath -> "zip" | "default" | "system"
    dropped_brand = []
    zip_index = None

    # ---- 1. authentic KDE 4.6 base -------------------------------------------
    with zipfile.ZipFile(a.zip) as zf:
        prefix = "icons/oxygen/"
        members = [n for n in zf.namelist()
                   if n.startswith(prefix) and not n.endswith("/")]
        for n in sorted(members):
            rel = n[len(prefix):]
            base = posixpath.basename(rel)
            if is_branded(base):
                dropped_brand.append(rel)
                continue
            dst = os.path.join(out, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with open(dst, "wb") as fh:
                fh.write(zf.read(n))
            os.chmod(dst, 0o644)
            written[rel] = "zip"
        try:
            zip_index = zf.read(prefix + "index.theme").decode("utf-8", "replace")
        except KeyError:
            zip_index = None

    dropped_dirs = []
    # Only real Oxygen icon directories are allowed; anything else the archive
    # happened to carry next to icons/oxygen is discarded.
    ALLOWED_TOP = {"8x8", "16x16", "22x22", "24x24", "32x32", "48x48",
                   "64x64", "128x128", "256x256", "scalable"}
    for root, dirs, files in os.walk(out, topdown=False):
        rel_root = os.path.relpath(root, out)
        if rel_root == ".":
            continue
        parts = rel_root.split(os.sep)
        if parts[0] not in ALLOWED_TOP:
            dropped_dirs.append(rel_root)
            shutil.rmtree(root)
            continue
        if not os.listdir(root):
            os.rmdir(root)

    # regenerate written[] from what is actually on disk
    written = Counter()
    for root, _d, files in os.walk(out):
        for fn in files:
            rel = os.path.relpath(os.path.join(root, fn), out)
            written[rel] = "zip"

    # ---- 2. the icon names the stack actually wants --------------------------
    wanted = set()
    for name, cnt in walk_tree_icons(a.install_tree).items():
        if plausible_icon_name(name):
            wanted.add(name)
    for name in EXTRA_WANTED:
        if plausible_icon_name(name):
            wanted.add(name)
    # also every name the base theme already provides
    have = set(posixpath.basename(r).rsplit(".", 1)[0] for r in written)
    wanted |= have

    # ---- 3. gap-fill from the default Oxygen theme --------------------------
    def basename_index_from_tar(tar_path):
        """Index the default Oxygen tarball by bare icon name.

        oxygen-icons 14.12.3 uses the KDE 4 layout (<size>/<context>/...)
        directly under oxygen-icons-<ver>/; Arch's layout adds a base/ level.
        Accept both and normalise to <size>/<context>/<file>.
        """
        idx = {}
        if not tar_path or not os.path.exists(tar_path):
            return idx
        with tarfile.open(tar_path, "r:xz") as tf:
            for m in tf:
                if not m.isfile():
                    continue
                arc = m.name
                parts = arc.split("/")
                # drop the leading oxygen-icons-<version>/ component
                if parts and parts[0].startswith("oxygen-icons-"):
                    parts = parts[1:]
                if "base" in parts:
                    bi = parts.index("base")
                    rest = parts[bi + 1:]
                else:
                    rest = parts
                if len(rest) < 3:
                    continue
                size = rest[0]
                sub = "/".join(rest[1:])
                if size not in ALLOWED_TOP:
                    continue
                base = rest[-1].rsplit(".", 1)[0]
                data = tf.extractfile(m).read()
                idx.setdefault(base, []).append((size, sub, data))
        return idx

    def basename_index_from_dir(theme_dir):
        # Arch's oxygen-icons uses the modern layout (<context>/<size>/... and
        # base/<size>/<context>/...); map whatever it has back onto the KDE 4
        # <size>/<context>/... layout the theme being produced uses.
        idx = {}
        if not os.path.isdir(theme_dir):
            return idx
        for dirpath, _dirs, files in os.walk(theme_dir):
            for fn in files:
                p = os.path.join(dirpath, fn)
                if os.path.islink(p) and not os.path.exists(p):
                    continue          # broken symlink in the system theme
                try:
                    with open(p, "rb") as fh:
                        data = fh.read()
                except OSError:
                    continue
                rel = os.path.relpath(p, theme_dir)
                parts = rel.split(os.sep)
                if len(parts) < 3:
                    continue
                # Arch's layouts are base/<size>/<context>/<file> and
                # <context>/<size>/<file>; in both, parts[1] is the size.
                size = parts[1]
                if size not in ALLOWED_TOP:
                    continue
                sub = "/".join(parts[2:])
                base = parts[-1].rsplit(".", 1)[0]
                idx.setdefault(base, []).append((size, sub, data))
        return idx

    tar_idx = basename_index_from_tar(a.default_oxygen)
    sys_idx = basename_index_from_dir(a.system_oxygen)

    filled_tar, filled_sys, unfilled = [], [], []
    for name in sorted(wanted):
        if name in have:
            continue
        got = False
        for source, idx, sink in (("default", tar_idx, filled_tar),
                                  ("system", sys_idx, filled_sys)):
            for size, rest, data in idx.get(name, ()):
                dst = os.path.join(out, size, rest)
                # never let a mis-indexed source create a nested size dir
                if rest.split("/")[0] in ALLOWED_TOP:
                    raise RuntimeError(
                        "bad gap-fill path %s/%s for icon %s" % (size, rest, name))
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                with open(dst, "wb") as fh:
                    fh.write(data)
                os.chmod(dst, 0o644)
                written[os.path.relpath(dst, out)] = source
                sink.append(name)
                got = True
            if got:
                break
        if not got:
            unfilled.append(name)

    # ---- 4. index.theme ------------------------------------------------------
    dirs_on_disk = OrderedDict()
    for rel in sorted(written):
        parts = rel.split(os.sep)
        if len(parts) >= 3:
            key = parts[0] + "/" + parts[1]
            if key not in dirs_on_disk:
                dirs_on_disk[key] = True
        elif len(parts) == 2:
            dirs_on_disk[parts[0] + "/"] = True

    theme = []
    theme.append("[Icon Theme]\n")
    theme.append("Name=Oxygen 4.6\n")
    theme.append("Name[af]=Oxygen 4.6\n")
    theme.append("Name[ast]=Oxygen 4.6\n")
    theme.append("Name[bs]=Oxygen 4.6\n")
    theme.append("Name[ca]=Oxygen 4.6\n")
    theme.append("Name[cs]=Oxygen 4.6\n")
    theme.append("Name[da]=Oxygen 4.6\n")
    theme.append("Name[de]=Oxygen 4.6\n")
    theme.append("Name[el]=Oxygen 4.6\n")
    theme.append("Name[en_GB]=Oxygen 4.6\n")
    theme.append("Name[es]=Oxygen 4.6\n")
    theme.append("Name[et]=Oxygen 4.6\n")
    theme.append("Name[fi]=Oxygen 4.6\n")
    theme.append("Name[fr]=Oxygen 4.6\n")
    theme.append("Name[ga]=Oxygen 4.6\n")
    theme.append("Name[hu]=Oxygen 4.6\n")
    theme.append("Name[ia]=Oxygen 4.6\n")
    theme.append("Name[it]=Oxygen 4.6\n")
    theme.append("Name[kk]=Oxygen 4.6\n")
    theme.append("Name[ko]=Oxygen 4.6\n")
    theme.append("Name[lt]=Oxygen 4.6\n")
    theme.append("Name[lv]=Oxygen 4.6\n")
    theme.append("Name[nl]=Oxygen 4.6\n")
    theme.append("Name[nn]=Oxygen 4.6\n")
    theme.append("Name[pl]=Oxygen 4.6\n")
    theme.append("Name[pt]=Oxygen 4.6\n")
    theme.append("Name[pt_BR]=Oxygen 4.6\n")
    theme.append("Name[ro]=Oxygen 4.6\n")
    theme.append("Name[ru]=Oxygen 4.6\n")
    theme.append("Name[sk]=Oxygen 4.6\n")
    theme.append("Name[sl]=Oxygen 4.6\n")
    theme.append("Name[sr]=Oxygen 4.6\n")
    theme.append("Name[sr@latin]=Oxygen 4.6\n")
    theme.append("Name[sv]=Oxygen 4.6\n")
    theme.append("Name[tr]=Oxygen 4.6\n")
    theme.append("Name[uk]=Oxygen 4.6\n")
    theme.append("Name[x-test]=xxOxygen 4.6xx\n")
    theme.append("Name[zh_CN]=Oxygen 4.6\n")
    theme.append("Name[zh_TW]=Oxygen 4.6\n")
    theme.append("\n")
    theme.append("Comment=KDE 4.6 Oxygen Icon Theme\n")
    theme.append("Comment[af]=KDE 4.6 Oxygen Icon Theme\n")
    theme.append("Comment[ast]=KDE 4.6 Oxygen Icon Theme\n")
    theme.append("Comment[bs]=KDE 4.6 Oxygen Icon Theme\n")
    theme.append("Comment[ca]=KDE 4.6 Oxygen Icon Theme\n")
    theme.append("Comment[cs]=KDE 4.6 Oxygen Icon Theme\n")
    theme.append("Comment[da]=KDE 4.6 Oxygen Icon Theme\n")
    theme.append("Comment[de]=KDE 4.6 Oxygen-Symbole-Thema\n")
    theme.append("Comment[el]=KDE 4.6 Oxygen Icon Theme\n")
    theme.append("Comment[en_GB]=KDE 4.6 Oxygen Icon Theme\n")
    theme.append("Comment[es]=KDE 4.6 Oxygen Icon Theme\n")
    theme.append("Comment[et]=KDE 4.6 Oxygen Icon Theme\n")
    theme.append("Comment[fi]=KDE 4.6 Oxygen Icon Theme\n")
    theme.append("Comment[fr]=KDE 4.6 Oxygen Icon Theme\n")
    theme.append("Comment[ga]=KDE 4.6 Oxygen Icon Theme\n")
    theme.append("Comment[hu]=KDE 4.6 Oxygen Icon Theme\n")
    theme.append("Comment[ia]=KDE 4.6 Oxygen Icon Theme\n")
    theme.append("Comment[it]=KDE 4.6 Oxygen Icon Theme\n")
    theme.append("Comment[kk]=KDE 4.6 Oxygen Icon Theme\n")
    theme.append("Comment[ko]=KDE 4.6 Oxygen Icon Theme\n")
    theme.append("Comment[lt]=KDE 4.6 Oxygen Icon Theme\n")
    theme.append("Comment[lv]=KDE 4.6 Oxygen Icon Theme\n")
    theme.append("Comment[nl]=KDE 4.6 Oxygen Icon Theme\n")
    theme.append("Comment[nn]=KDE 4.6 Oxygen Icon Theme\n")
    theme.append("Comment[pl]=KDE 4.6 Oxygen Icon Theme\n")
    theme.append("Comment[pt]=KDE 4.6 Oxygen Icon Theme\n")
    theme.append("Comment[pt_BR]=KDE 4.6 Oxygen Icon Theme\n")
    theme.append("Comment[ro]=KDE 4.6 Oxygen Icon Theme\n")
    theme.append("Comment[ru]=KDE 4.6 Oxygen Icon Theme\n")
    theme.append("Comment[sk]=KDE 4.6 Oxygen Icon Theme\n")
    theme.append("Comment[sl]=KDE 4.6 Oxygen Icon Theme\n")
    theme.append("Comment[sr]=KDE 4.6 Oxygen Icon Theme\n")
    theme.append("Comment[sr@latin]=KDE 4.6 Oxygen Icon Theme\n")
    theme.append("Comment[sv]=KDE 4.6 Oxygen Icon Theme\n")
    theme.append("Comment[tr]=KDE 4.6 Oxygen Icon Theme\n")
    theme.append("Comment[uk]=KDE 4.6 Oxygen Icon Theme\n")
    theme.append("Comment[x-test]=xxKDE 4.6 Oxygen Icon Themexx\n")
    theme.append("Comment[zh_CN]=KDE 4.6 Oxygen Icon Theme\n")
    theme.append("Comment[zh_TW]=KDE 4.6 Oxygen Icon Theme\n")
    theme.append("\n")
    # Inherit the (smaller) oxygen theme that kde-workspace installs plus
    # hicolor, exactly like upstream Oxygen does.
    theme.append("Inherits=oxygen,hicolor\n")
    theme.append("\n")
    theme.append("Example=folder\n")
    theme.append("\n")
    theme.append("Directories=" + ",".join(dirs_on_disk.keys()) + "\n")
    theme.append("\n")

    # Size/context sections, in the order the icons were discovered, with the
    # same thresholds upstream Oxygen uses.
    CTX = {
        "actions": "Actions", "animations": "Animations",
        "apps": "Applications", "categories": "Categories",
        "devices": "Devices", "emblems": "Emblems", "emotes": "Emotes",
        "filesystems": "FileSystems", "intl": "International",
        "mimetypes": "MimeTypes", "places": "Places", "status": "Status",
    }
    for key in dirs_on_disk:
        size, _, rest = key.partition("/")
        ctx = rest.rstrip("/")
        theme.append("[%s]\n" % key)
        if size == "scalable":
            # Upstream Oxygen uses Size=96 as the nominal size of the scalable
            # master files and a generic MinSize/MaxSize window.
            theme.append("Size=96\n")
            theme.append("Type=Scalable\n")
            theme.append("MinSize=8\n")
            theme.append("MaxSize=512\n")
        else:
            # The Icon Theme Spec requires Size to be an *integer*.  Emitting the
            # directory name ("22x22") makes the section invalid, KDE rejects the
            # whole theme and silently falls through to the inherited one.
            try:
                theme.append("Size=%d\n" % int(size.split("x")[0]))
            except ValueError:
                raise SystemExit("bad size directory %r" % size)
            theme.append("Type=Threshold\n")
        if ctx in CTX:
            theme.append("Context=%s\n" % CTX[ctx])
        theme.append("\n")

    with open(os.path.join(out, "index.theme"), "w", encoding="utf-8") as fh:
        fh.write("".join(theme))

    # ---- report ---------------------------------------------------------------
    from_tar = sum(1 for v in written.values() if v == "default")
    from_sys = sum(1 for v in written.values() if v == "system")
    rep = []
    rep.append("kuaternity-oxygen-icons-4.6 build report")
    rep.append("output directory      : %s" % out)
    rep.append("base (KDE 4.6 zip)    : %d files" % sum(1 for v in written.values() if v == "zip"))
    rep.append("gap-filled (default)  : %d files" % from_tar)
    rep.append("gap-filled (system)   : %d files" % from_sys)
    rep.append("total files           : %d" % len(written))
    rep.append("directories in theme  : %d" % len(dirs_on_disk))
    rep.append("dropped branded       : %d -> %s" % (len(dropped_brand), ", ".join(sorted(dropped_brand)) or "(none)"))
    rep.append("dropped non-Oxygen     : %d %s" % (len(dropped_dirs), sorted(dropped_dirs) or ""))
    rep.append("wanted names          : %d" % len(wanted))
    rep.append("  filled from default : %d %s" % (len(set(filled_tar)), sorted(set(filled_tar))))
    rep.append("  filled from system  : %d %s" % (len(set(filled_sys)), sorted(set(filled_sys))))
    rep.append("  UNFILLED            : %d %s" % (len(unfilled), sorted(unfilled)))
    text = "\n".join(rep)
    print(text)
    if a.report:
        with open(a.report, "w", encoding="utf-8") as fh:
            fh.write(text + "\n")

    # Unfilled names are not fatal: they fall back through Inherits=oxygen,
    # hicolor.  Report them so the packaging log keeps the information.
    return 0


if __name__ == "__main__":
    sys.exit(main())