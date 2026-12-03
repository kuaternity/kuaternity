#!/usr/bin/env python3
"""Deterministic scratch-tree modifications for the gwenview 4.14.3 build.

Run INSIDE the kuaternity-dev container.  Baseline is a pristine tarball
extract + scripts/rename_kqt.py; this script adds only the Kuaternity
compatibility/gutting changes that become packages/gwenview/patches/*.patch.
"""
from pathlib import Path
import re

ROOT = Path("/tmp/gwenview-work/gwenview-4.14.3")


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
# gwenview 4.14.3 - Kuaternity scratch edits (see the scaffold for the common)
# ============================================================================
import re as _re


# ---- doc/ ---------------------------------------------------------------
for _p in ("doc/CMakeLists.txt",):
    if (ROOT / _p).is_file():
        _txt = (ROOT / _p).read_text()
        (ROOT / _p).write_text(
            "if(WITH_KDOCTOOLS)\n" + _txt + "\nendif(WITH_KDOCTOOLS)\n")
        print("  gated " + _p)

edit("CMakeLists.txt", "add_subdirectory(doc)\n",
     "if(WITH_KDOCTOOLS)\nadd_subdirectory(doc)\nelse(WITH_KDOCTOOLS)\n"
     '  message(STATUS "Kuaternity: DocBook toolchain gutted; skipping doc/")\n'
     "endif(WITH_KDOCTOOLS)\n")

# ---- tests/ dangling buildtests dependency ------------------------------
_tests = ROOT / "tests" / "CMakeLists.txt"
if _tests.is_file():
    _tests.write_text(_tests.read_text().replace("add_dependencies(check buildtests)", ""))
    print("  removed dangling check->buildtests dependency")

# ---- optional KDE 4 / non-KDE dependencies -------------------------------
_cl = ROOT / "CMakeLists.txt"
_t = _cl.read_text()
for _name in ("EXIV2_FOUND", "Baloo_FOUND", "KFileMetaData_FOUND",
              "KDCRAW_FOUND", "KActivities_FOUND"):
    _pat = _re.compile(
        r'(macro_log_feature\(\s*%s\s+"[^"]*"\s+"[^"]*"\s+"[^"]*"\s+)TRUE' % _name)
    _t, n = _pat.subn(lambda m: m.group(1) + "FALSE", _t)
    if n:
        print("  demoted %s (x%d)" % (_name, n))
_t = _t.replace('set(GWENVIEW_SEMANTICINFO_BACKEND "Baloo" CACHE STRING',
                'set(GWENVIEW_SEMANTICINFO_BACKEND "Fake" CACHE STRING')
_t = _t.replace("find_package(Kdcraw 2.4.2)",
                "macro_optional_find_package(Kdcraw 2.4.2)")
_t = _t.replace("find_package(Exiv2)",
                "find_package(Exiv2)\n"
                "if(NOT EXIV2_FOUND)\n"
                "  set(EXIV2_INCLUDE_DIR \"\")\n"
                "  set(EXIV2_LIBRARIES \"\")\n"
                "endif()")
_t = _t.replace("add_definitions(-DKQT_USE_FAST_CONCATENATION -DKQT_USE_FAST_OPERATOR_PLUS)\n",
                "add_definitions(-DKQT_USE_FAST_CONCATENATION -DKQT_USE_FAST_OPERATOR_PLUS)\n"
                "# Kuaternity: exiv2/lcms need C++ exceptions.\n"
                'set(CMAKE_CXX_FLAGS "${CMAKE_CXX_FLAGS} -fexceptions")\n')
_cl.write_text(_t)

# ---- libkdcraw (absent) -------------------------------------------------
# libkdcraw is not in the Kuaternion tree and Arch no longer ships the Qt4
# build.  Rather than preprocessor surgery on the two KDcrawIface branches,
# neutralise the three KDcrawIface::KDcraw calls: rawFilesList().contains()
# becomes false (so the RAW branch is never taken at runtime and the plain
# QImageReader path is used) and the two preview loaders return false.  The
# branch still type-checks, so no #ifdef is needed and nothing else is touched.
for _f in ("lib/document/loadingdocumentimpl.cpp",
           "lib/thumbnailprovider/thumbnailgenerator.cpp"):
    _p = ROOT / _f
    if not _p.is_file():
        continue
    _t = _p.read_text()
    _t = _t.replace("#include <libkdcraw/kdcraw.h>", "")
    _t = _t.replace("KDcrawIface::KDcraw::rawFilesList().contains(KQString(formatHint))",
                    "false")
    _t = _t.replace("KDcrawIface::KDcraw::rawFilesList().contains(KQString(mFormatHint))",
                    "false")
    _t = _t.replace("KDcrawIface::KDcraw::loadEmbeddedPreview(data, pixPath)",
                    "false")
    _t = _t.replace("KDcrawIface::KDcraw::loadEmbeddedPreview(previewData, buffer)",
                    "false")
    _t = _t.replace("KDcrawIface::KDcraw::loadHalfPreview(data, pixPath)",
                    "false")
    _t = _t.replace("KDcrawIface::KDcraw::loadHalfPreview(previewData, buffer)",
                    "false")
    _p.write_text(_t)
    print("  neutralised libkdcraw in " + _f)

# ---- exiv2 0.28 API port ------------------------------------------------
# gwenview 4.14.3 targets exiv2 <= 0.25 where Image::AutoPtr was a std::auto_ptr
# typedef (copy = transfer).  exiv2 0.27+ removed AutoPtr for Image::UniquePtr
# (std::unique_ptr, move-only), dropped Exifdatum::toLong() for toFloat(),
# removed ExifData::copyThumbnail()/setJpegThumbnail() (replaced by
# ExifThumbC/ExifThumb) and made DataBuf::pData_/size_ private.
for _p in sorted(ROOT.rglob("*")):
    if _p.suffix not in (".h", ".hpp", ".cpp", ".cxx"):
        continue
    try:
        _tx = _p.read_text()
    except (OSError, UnicodeDecodeError):
        continue
    _before = _tx
    _tx = _tx.replace("Exiv2::Image::AutoPtr", "Exiv2::Image::UniquePtr")
    _tx = _tx.replace("Image::AutoPtr", "Image::UniquePtr")
    # force the "new" exiv2 branches that the version macros would select
    _tx = _tx.replace("#if(EXIV2_TEST_VERSION(0,17,91))",
                      "#if 1 /* Kuaternity: exiv2 >= 0.27 */")
    _tx = _tx.replace("#if (EXIV2_TEST_VERSION(0,17,91))",
                      "#if 1 /* Kuaternity: exiv2 >= 0.27 */")
    _tx = _tx.replace("#if EXIV2_VERSION >= EXIV2_MAKE_VERSION(0, 14, 0)",
                      "#if 1 /* Kuaternity: exiv2 >= 0.14 */")
    _tx = _tx.replace("it->toLong()", "it->toFloat()")
    _tx = _tx.replace("thumbnail.pData_, thumbnail.size_",
                      "thumbnail.c_str(), thumbnail.size()")
    _tx = _tx.replace("image.loadFromData(thumbnail.c_str(), thumbnail.size())",
                      "image.loadFromData(reinterpret_cast<const unsigned char*>(\n"
                      "                                       thumbnail.c_str()),\n"
                      "                  int(thumbnail.size()))")
    if _tx != _before:
        _p.write_text(_tx)
        print("  exiv2 port: " + str(_p.relative_to(ROOT)))

edit("lib/document/abstractdocumentimpl.cpp",
     "void AbstractDocumentImpl::setDocumentExiv2Image(Exiv2::Image::UniquePtr image)\n"
     "{\n    d->mDocument->setExiv2Image(image);\n}\n",
     "void AbstractDocumentImpl::setDocumentExiv2Image(Exiv2::Image::UniquePtr image)\n"
     "{\n    d->mDocument->setExiv2Image(std::move(image));\n}\n")
edit("lib/document/document.cpp",
     "    d->mExiv2Image = image;\n"
     "    d->mImageMetaInfoModel.setExiv2Image(d->mExiv2Image.get());",
     "    d->mExiv2Image = std::move(image);\n"
     "    d->mImageMetaInfoModel.setExiv2Image(d->mExiv2Image.get());")
edit("lib/document/loadingdocumentimpl.cpp",
     "setDocumentExiv2Image(d->mExiv2Image);",
     "setDocumentExiv2Image(std::move(d->mExiv2Image));")
edit("lib/exiv2imageloader.cpp",
     "Exiv2::Image::UniquePtr Exiv2ImageLoader::popImage()\n{\n    return d->mImage;\n}\n",
     "Exiv2::Image::UniquePtr Exiv2ImageLoader::popImage()\n{\n"
     "    return std::move(d->mImage);\n}\n")
# ---- force the exiv2 detection ------------------------------------------
# gwenview ships no FindExiv2.cmake, so find_package(Exiv2) resolves through
# CMake's own Module, which looks for exiv2-config (removed by exiv2 0.27) and
# reports NOT FOUND even though /usr/include/exiv2 and libexiv2.so are there.
# Force the variables instead, and add -lexiv2 to the link line.
_cl = ROOT / "CMakeLists.txt"
_t = _cl.read_text()
_t = _t.replace("find_package(Exiv2)\n"
                "if(NOT EXIV2_FOUND)\n"
                "  set(EXIV2_INCLUDE_DIR \"\")\n"
                "  set(EXIV2_LIBRARIES \"\")\n"
                "endif()",
                "# Kuaternity: exiv2 0.28 dropped exiv2-config, which is the only\n"
                "# probe CMake's FindExiv2 module performs.  Fill the variables in\n"
                "# by hand from pkg-config, which still describes the library.\n"
                "find_package(Exiv2)\n"
                "find_package(PkgConfig REQUIRED)\n"
                "pkg_check_modules(EXIV2PKG QUIET exiv2)\n"
                "if(NOT EXIV2_FOUND AND EXIV2PKG_FOUND)\n"
                "  set(EXIV2_FOUND TRUE)\n"
                "  set(EXIV2_INCLUDE_DIRS \"${EXIV2PKG_INCLUDE_DIRS}\")\n"
                "  set(EXIV2_INCLUDE_DIR \"${EXIV2PKG_INCLUDE_DIRS}\")\n"
                "  set(EXIV2_LIBRARIES \"${EXIV2PKG_LIBRARIES}\")\n"
                "  set(EXIV2_LIBRARY_DIRS \"${EXIV2PKG_LIBRARY_DIRS}\")\n"
                "endif()\n"
                "if(NOT EXIV2_FOUND)\n"
                "  set(EXIV2_INCLUDE_DIR \"\")\n"
                "  set(EXIV2_LIBRARIES \"\")\n"
                "endif()")
_cl.write_text(_t)
print("  exiv2 variables forced from pkg-config")

print("gwenview scratch modifications applied")
