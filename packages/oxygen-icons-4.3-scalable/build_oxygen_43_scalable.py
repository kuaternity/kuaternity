#!/usr/bin/env python3
"""Deterministic builder for kuaternity-oxygen-icons-4.3-scalable.

Produces the "Oxygen 4.3 Scalable" SVG icon theme under
/opt/kuaternity/share/icons/oxygen-4.3-scalable/ from the scalable/ directory
of the KDE 4.3.5 Oxygen suite extracted at /workspace/oxygen-icons-4.3.5/.

Copies only the real scalable icon categories (actions, apps, categories,
devices, emblems, emotes, mimetypes, places, status) - skipping empty dirs,
the "plasma apps" directory, top-level stray files, and any nested "small/"
subdirectories - then regenerates index.theme (Name=Oxygen 4.3 Scalable,
Inherits=oxygen-4.3,hicolor, Size=48/MinSize=8/MaxSize=256/Type=Scalable) and
adds the standard freedesktop.org XDG place symlinks pointing at .svgz/.svg
targets.

Usage:
  build_oxygen_43_scalable.py --out <dir> [--source <dir>]
"""
import argparse
import os
import posixpath
import shutil
import subprocess
import sys
from collections import OrderedDict

SOURCE_DEFAULT = "/workspace/oxygen-icons-4.3.5"

# Scalable icon categories that actually ship icons in Oxygen 4.3.5.
# Empty dirs (animations, intl, plasma apps) are intentionally skipped.
SCALABLE_CATEGORIES = (
    "actions", "apps", "categories", "devices", "emblems",
    "emotes", "mimetypes", "places", "status",
)

CTX = {
    "actions": "Actions", "apps": "Applications",
    "categories": "Categories", "devices": "Devices",
    "emblems": "Emblems", "emotes": "Emotes",
    "mimetypes": "MimeTypes", "places": "Places", "status": "Status",
}

# Standard freedesktop.org XDG place symlinks for the scalable theme.  Each
# XDG name maps to an existing Oxygen 4.3.5 scalable icon basename; the
# symlink uses the target's real extension (.svgz or .svg).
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


def copy_scalable(source, out):
    """Copy scalable/<category>/*.{svg,svgz} (top-level only) into out."""
    written = OrderedDict()
    src_scalable = os.path.join(source, "scalable")
    if not os.path.isdir(src_scalable):
        sys.exit("scalable dir not found: %s" % src_scalable)

    for cat in SCALABLE_CATEGORIES:
        catdir = os.path.join(src_scalable, cat)
        if not os.path.isdir(catdir):
            continue
        # Top-level icon files only (exclude nested "small/" subdirs etc.).
        files = sorted(
            f for f in os.listdir(catdir)
            if os.path.isfile(os.path.join(catdir, f))
            and f.endswith((".svg", ".svgz"))
        )
        if not files:
            continue
        dst_dir = os.path.join(out, "scalable", cat)
        os.makedirs(dst_dir, exist_ok=True)
        for fn in files:
            src = os.path.join(catdir, fn)
            dst = os.path.join(dst_dir, fn)
            shutil.copy2(src, dst)
            os.chmod(dst, 0o644)
            written[posixpath.join("scalable", cat, fn)] = True
    return written


def create_symlinks(out, written):
    """Create XDG place symlinks in scalable/places/ pointing to .svgz/.svg."""
    symlinks_created = 0
    places_dir = os.path.join(out, "scalable", "places")
    if not os.path.isdir(places_dir):
        return 0

    present = {}
    for fn in os.listdir(places_dir):
        full = os.path.join(places_dir, fn)
        if os.path.isfile(full) and not os.path.islink(full) and "." in fn:
            base, ext = fn.rsplit(".", 1)
            present.setdefault(base, []).append(ext)

    for xdg, oxygen in SYMLINK_MAP:
        if xdg in present:
            continue
        if oxygen not in present:
            continue
        ext = sorted(present[oxygen])[0]
        dst_name = xdg + "." + ext
        dst_path = os.path.join(places_dir, dst_name)
        src_name = oxygen + "." + ext
        if os.path.lexists(dst_path):
            os.remove(dst_path)
        os.symlink(src_name, dst_path)
        written[posixpath.join("scalable", "places", dst_name)] = True
        symlinks_created += 1
    return symlinks_created


def write_indextheme(out, written):
    """Regenerate index.theme for the scalable theme."""
    dirs_on_disk = OrderedDict()
    for rel in written:
        parts = rel.split("/")
        if len(parts) >= 2:
            dirs_on_disk[parts[0] + "/" + parts[1]] = True

    theme = []
    theme.append("[Icon Theme]\n")
    theme.append("Name=Oxygen 4.3 Scalable\n")
    theme.append("Comment=Oxygen 4.3.5 Scalable Vector Icons\n")
    theme.append("\n")
    # Scalable falls back to the raster Oxygen 4.3 theme, then hicolor.
    theme.append("Inherits=oxygen-4.3,hicolor\n")
    theme.append("\n")
    theme.append("Example=folder\n")
    theme.append("\n")
    theme.append("Directories=" + ",".join(dirs_on_disk.keys()) + "\n")
    theme.append("\n")

    for key in dirs_on_disk:
        size, _, rest = key.partition("/")
        ctx = rest.rstrip("/")
        theme.append("[%s]\n" % key)
        theme.append("Size=48\n")
        theme.append("MinSize=8\n")
        theme.append("MaxSize=256\n")
        theme.append("Type=Scalable\n")
        if ctx in CTX:
            theme.append("Context=%s\n" % CTX[ctx])
        theme.append("\n")

    with open(os.path.join(out, "index.theme"), "w", encoding="utf-8") as fh:
        fh.write("".join(theme))


def main():
    ap = argparse.ArgumentParser(description="Build Oxygen 4.3 scalable icon theme")
    ap.add_argument("--out", required=True, help="output directory")
    ap.add_argument("--source", default=SOURCE_DEFAULT, help="Oxygen 4.3.5 source dir")
    args = ap.parse_args()

    if not os.path.isdir(args.source):
        sys.exit("source dir not found: %s" % args.source)

    if os.path.exists(args.out):
        shutil.rmtree(args.out)
    os.makedirs(args.out, exist_ok=True)

    written = copy_scalable(args.source, args.out)
    symlinks_created = create_symlinks(args.out, written)
    write_indextheme(args.out, written)

    # Regenerate the icon theme cache (-f forces overwrite).
    try:
        subprocess.run(
            ["gtk-update-icon-cache", "-q", "-t", "-f", args.out],
            check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    except FileNotFoundError:
        pass

    print("oxygen-icons-4.3-scalable build complete:")
    print("  svg files    : %d" % sum(1 for v in written.values() if v is True))
    print("  xdg symlinks : %d" % symlinks_created)
    print("  directories  : %d" % len(written and set(
        r.rsplit("/", 1)[0] for r in written if "/" in r) or []))
    return 0


if __name__ == "__main__":
    sys.exit(main())
