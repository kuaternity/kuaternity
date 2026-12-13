#!/usr/bin/env python3
"""Deterministic builder for kuaternity-oxygen-icons-4.3.

Produces the "Oxygen 4.3" raster icon theme under
/opt/kuaternity/share/icons/oxygen-4.3 from the KDE 4.3.5 Oxygen suite
extracted at /workspace/oxygen-icons-4.3.5/.

Copies the raster size directories (8x8 .. 256x256) verbatim, regenerates
index.theme (Name=Oxygen 4.3, Inherits=oxygen,hicolor) from the directories
that actually exist, then adds the standard freedesktop.org XDG place symlinks
so specialized folders resolve to proper Oxygen icons instead of the generic
folder icon.

Usage:
  build_oxygen_43.py --out <dir> [--source <dir>]
"""
import argparse
import os
import posixpath
import shutil
import subprocess
import sys
from collections import OrderedDict

SOURCE_DEFAULT = "/workspace/oxygen-icons-4.3.5"

# Raster sizes shipped by Oxygen 4.3.5 (in KDE 4 <size>/<context>/ layout).
SIZES = ("8x8", "16x16", "22x22", "32x32", "48x48", "64x64", "128x128", "256x256")

# Contexts that exist in the Oxygen 4.3.5 layout, in upstream order.
CTX = {
    "actions": "Actions", "animations": "Animations",
    "apps": "Applications", "categories": "Categories",
    "devices": "Devices", "emblems": "Emblems", "emotes": "Emotes",
    "filesystems": "FileSystems", "intl": "International",
    "mimetypes": "MimeTypes", "places": "Places", "status": "Status",
}

# Standard freedesktop.org XDG place symlinks added on top of the 4.3.5
# raster files.  Each XDG name maps to
# an existing Oxygen 4.3.5 icon basename; the symlink is created with the
# source icon's real extension inside every <size>/places/ directory.
SYMLINK_MAP = [
    ("folder-open", "folder"),
    ("folder-download", "folder-downloads"),
    ("folder-music", "folder-sound"),
    ("folder-pictures", "folder-image"),
    ("folder-videos", "folder-video"),
    ("folder-templates", "folder"),
    ("folder-publicshare", "folder"),
    ("folder-desktop", "user-desktop"),
    ("inode-directory", "folder"),
]


def copy_raster(source, out):
    """Copy <size>/<category>/*.png from source into out, preserving layout."""
    written = OrderedDict()
    for size in SIZES:
        sizedir = os.path.join(source, size)
        if not os.path.isdir(sizedir):
            continue
        for cat in os.listdir(sizedir):
            catdir = os.path.join(sizedir, cat)
            if not os.path.isdir(catdir):
                continue
            files = [f for f in os.listdir(catdir)
                     if os.path.isfile(os.path.join(catdir, f))]
            if not files:
                continue
            dst_dir = os.path.join(out, size, cat)
            os.makedirs(dst_dir, exist_ok=True)
            for fn in files:
                src = os.path.join(catdir, fn)
                dst = os.path.join(dst_dir, fn)
                if os.path.abspath(src) == os.path.abspath(dst):
                    continue
                shutil.copy2(src, dst)
                os.chmod(dst, 0o644)
                written[posixpath.join(size, cat, fn)] = True
    return written


def create_symlinks(out, written):
    """Create XDG place symlinks in every <size>/places/ directory."""
    symlinks_created = 0
    for size in SIZES:
        places_dir = os.path.join(out, size, "places")
        if not os.path.isdir(places_dir):
            continue
        # Which Oxygen basenames exist (with extension) in this size/places?
        present = {}
        for fn in os.listdir(places_dir):
            if os.path.isfile(os.path.join(places_dir, fn)) and not os.path.islink(os.path.join(places_dir, fn)):
                base, ext = fn.rsplit(".", 1) if "." in fn else (fn, "")
                present.setdefault(base, []).append(ext)
        for xdg, oxygen in SYMLINK_MAP:
            dst_name = None
            if xdg in present:
                continue  # real file already present
            if oxygen not in present:
                continue  # no Oxygen equivalent at this size
            ext = sorted(present[oxygen])[0]
            dst_name = xdg + "." + ext
            dst_path = os.path.join(places_dir, dst_name)
            src_name = oxygen + "." + ext
            if os.path.lexists(dst_path):
                os.remove(dst_path)
            os.symlink(src_name, dst_path)
            written[posixpath.join(size, "places", dst_name)] = True
            symlinks_created += 1
    return symlinks_created


def write_indextheme(out, written):
    """Regenerate index.theme from the directories that actually exist."""
    dirs_on_disk = OrderedDict()
    for rel in written:
        parts = rel.split(posixpath.sep) if posixpath.sep in rel else rel.split("/")
        if len(parts) >= 3:
            key = parts[0] + "/" + parts[1]
            dirs_on_disk[key] = True

    theme = []
    theme.append("[Icon Theme]\n")
    theme.append("Name=Oxygen 4.3\n")
    theme.append("Comment=Oxygen 4.3.5 Icon Theme\n")
    theme.append("\n")
    # Raster 4.3 falls back to the generic oxygen theme, then hicolor.
    theme.append("Inherits=oxygen,hicolor\n")
    theme.append("\n")
    theme.append("Example=folder\n")
    theme.append("\n")
    theme.append("Directories=" + ",".join(dirs_on_disk.keys()) + "\n")
    theme.append("\n")

    for key in dirs_on_disk:
        size, _, rest = key.partition("/")
        ctx = rest.rstrip("/")
        theme.append("[%s]\n" % key)
        theme.append("Size=%s\n" % int(size.split("x")[0]))
        theme.append("Type=Threshold\n")
        if ctx in CTX:
            theme.append("Context=%s\n" % CTX[ctx])
        theme.append("\n")

    with open(os.path.join(out, "index.theme"), "w", encoding="utf-8") as fh:
        fh.write("".join(theme))


def main():
    ap = argparse.ArgumentParser(description="Build Oxygen 4.3 raster icon theme")
    ap.add_argument("--out", required=True, help="output directory")
    ap.add_argument("--source", default=SOURCE_DEFAULT, help="Oxygen 4.3.5 source dir")
    args = ap.parse_args()

    if not os.path.isdir(args.source):
        sys.exit("source dir not found: %s" % args.source)

    if os.path.exists(args.out):
        shutil.rmtree(args.out)
    os.makedirs(args.out, exist_ok=True)

    written = copy_raster(args.source, args.out)
    symlinks_created = create_symlinks(args.out, written)
    write_indextheme(args.out, written)

    # Regenerate the icon theme cache so KIconLoader/GTK pick up the symlinks.
    try:
        subprocess.run(
            ["gtk-update-icon-cache", "-q", "-t", args.out],
            check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    except FileNotFoundError:
        pass

    print("oxygen-icons-4.3 build complete:")
    print("  raster files : %d" % sum(1 for v in written.values() if v is True))
    print("  xdg symlinks : %d" % symlinks_created)
    print("  directories  : %d" % len(
        set(r.rsplit("/", 1)[0] for r in written if "/" in r)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
