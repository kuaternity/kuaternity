#!/usr/bin/env python3
"""Deterministic scratch-tree modifications for the okular 4.14.3 build.

Run INSIDE the kuaternity-dev container.  Baseline is a pristine tarball
extract + scripts/rename_kqt.py; this script adds only the Kuaternity
compatibility/gutting changes that become packages/okular/patches/*.patch.
"""
from pathlib import Path
import re

ROOT = Path("/tmp/okular-work/okular-4.14.3")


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
# okular 4.14.3 - Kuaternity scratch edits
# ============================================================================

# ---- doc/ handbook and man page ----------------------------------------
# doc/ holds only kde4_create_handbook()/kde4_create_manpage() targets that need
# the DocBook XSL toolchain and meinproc4, both gutted in Kuaternity.  The
# macro_optional_add_subdirectory(doc) gate would already skip it, but the
# subdirectory is removed outright so a WITH_KDOCTOOLS=ON configure cannot
# resurrect it.
edit("CMakeLists.txt", "macro_optional_add_subdirectory(doc)\n", "")

# ---- tests/ needs QtTest and downloads test documents -------------------
# kde4_add_unit_test() targets are the KDE4_BUILD_TESTS path; the flag is
# forced OFF in the PKGBUILD and the subdirectory is not added at all.
edit("CMakeLists.txt", "add_subdirectory( tests )\n", "")

# ---- QImageBlitz is not built in Kuaternity ------------------------------
# macro_optional_find_package(QImageBlitz) leaves QIMAGEBLITZ_FOUND false (no
# libqimageblitz in the stack), but ui/pagepainter.cpp includes
# <qimageblitz.h> and calls Blitz::flatten() unconditionally - that is an
# upstream packaging bug that every KDE 4 distro masked by shipping the
# library.  Stub the single call site instead of reviving the dependency
# (see AGENTS.md rule 7): the accessibility "Recolor" render mode now blends
# the two configured colours by page intensity, which is what
# Blitz::flatten(..., dither:0) did anyway.
edit("ui/pagepainter.cpp",
     "#include <qimageblitz.h>\n", "")

edit("ui/pagepainter.cpp",
     "                case Okular::SettingsCore::EnumRenderMode::Recolor:\n"
     "                    // Recolor image using Blitz::flatten with dither:0\n"
     "                    Blitz::flatten( backImage, Okular::Settings::recolorForeground(), Okular::Settings::recolorBackground() );\n"
     "                    break;\n",
     "                case Okular::SettingsCore::EnumRenderMode::Recolor:\n"
     "                    // Kuaternity: qimageblitz is not part of this stack, so\n"
     "                    // blend the two configured colours by page intensity -\n"
     "                    // the same per-pixel result Blitz::flatten(dither:0)\n"
     "                    // produced (backImage is Format_ARGB32_Premultiplied).\n"
     "                    // NOTE: this text is inserted *after* rename_kqt.py ran,\n"
     "                    // so every Qt type/function must already use the KQ\n"
     "                    // spelling (KQRgb, kqRed, ...) exactly as the rest of\n"
     "                    // the file does.\n"
     "                    {\n"
     "                        const KQRgb onColor = Okular::Settings::recolorForeground().rgb();\n"
     "                        const KQRgb offColor = Okular::Settings::recolorBackground().rgb();\n"
     "                        const int deltaRed = kqRed( onColor ) - kqRed( offColor );\n"
     "                        const int deltaGreen = kqGreen( onColor ) - kqGreen( offColor );\n"
     "                        const int deltaBlue = kqBlue( onColor ) - kqBlue( offColor );\n"
     "                        const int deltaAlpha = kqAlpha( onColor ) - kqAlpha( offColor );\n"
     "                        KQRgb * const recolorData = reinterpret_cast<KQRgb *>( backImage.bits() );\n"
     "                        const int recolorPixels = backImage.width() * backImage.height();\n"
     "                        for ( int pixel = 0; pixel < recolorPixels; ++pixel )\n"
     "                        {\n"
     "                            const KQRgb source = recolorData[ pixel ];\n"
     "                            const int intensity = ( kqRed( source ) + kqGreen( source )\n"
     "                                                    + kqBlue( source ) ) / 3;\n"
     "                            recolorData[ pixel ] = kqRgba(\n"
     "                                kqRed( offColor ) + deltaRed * intensity / 255,\n"
     "                                kqGreen( offColor ) + deltaGreen * intensity / 255,\n"
     "                                kqBlue( offColor ) + deltaBlue * intensity / 255,\n"
     "                                kqAlpha( offColor ) + deltaAlpha * intensity / 255 );\n"
     "                        }\n"
     "                    }\n"
     "                    break;\n")

# ---- QImageBlitz feature-log entry is not required ------------------------
# Upstream marks QImageBlitz as required in the feature log even though
# macro_optional_find_package() leaves it optional, so configure dies with
# "Exiting: Missing Requirements" the moment the library is absent (and it
# always is in Kuaternity).  The name/post-rename spelling is KQImageBlitz:
# rename_kqt.py renames the QImageBlitz word token.  Note the post-rename
# spelling in every oldString below.
edit("CMakeLists.txt",
     'macro_log_feature(KQIMAGEBLITZ_FOUND "KQImageBlitz" "An image effects library" "http://sourceforge.net/projects/qimageblitz" TRUE "kdesupport" "Required to build Okular.")\n',
     'macro_log_feature(KQIMAGEBLITZ_FOUND "KQImageBlitz" "An image effects library" "http://sourceforge.net/projects/qimageblitz" FALSE "kdesupport" "Optional in Kuaternity: the Blitz::flatten call site in ui/pagepainter.cpp is stubbed.")\n')

# ---- C++17 removed operator++ on bool ------------------------------------
# generators/fax/faxinit.cpp guards its huffman tables with
# `static bool already_initialized = 0; ... ++already_initialized;`, which is a
# hard error since C++17 (the whole stack is built with -std=gnu++17).
edit("generators/fax/faxinit.cpp",
     "    ++already_initialized;\n",
     "    // Kuaternity: C++17 forbids operator++ on a bool operand.\n"
     "    already_initialized = true;\n")

# ---- LibKScreen message hygiene -----------------------------------------
# macro_log_feature for LibKScreen is already FALSE (optional); keep it.
# Nothing to edit - recorded here so the reason is searchable.

print("okular scratch modifications applied")