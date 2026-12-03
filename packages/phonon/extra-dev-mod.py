# ============================================================================
# phonon 4.9.1 - Kuaternity scratch edits
# ============================================================================

# ---- rename collateral: QUIET -> KQUIET ----------------------------------
# rename_kqt.py rewrote the "QUIET" keyword inside Phonon's own CMake
# buildsystem (PhononConfig.cmake.in in particular), so
# find_package(... CONFIG KQUIET) is emitted and every consumer configure dies
# with "find_package called with invalid argument KQUIET".  Same class of
# collateral as kdelibs' 0002 patch.
for _p in sorted(ROOT.rglob("*.cmake")) + sorted(ROOT.rglob("*.cmake.in")):
    _t = _p.read_text()
    _n = _t.count("KQUIET")
    if _n:
        _p.write_text(_t.replace("KQUIET", "QUIET"))
        print("  restored QUIET (%d) in %s" % (_n, _p.relative_to(ROOT)))

# PhononConfig.cmake.in is also installed as-is; make sure the generated copy
# in the build tree is not the source of truth for the install rule.
_p = ROOT / "PhononConfig.cmake.in"
if _p.is_file():
    _t = _p.read_text()
    _t = _t.replace("CONFIG KQUIET", "CONFIG QUIET")
    _p.write_text(_t)
    print("  restored QUIET in PhononConfig.cmake.in")