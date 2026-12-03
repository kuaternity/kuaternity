# ============================================================================
# ark 4.14.3 - Kuaternity scratch edits (see the scaffold for the common ones)
# ============================================================================

# ---- doc/ handbook and man page ----------------------------------------
# doc/ holds only kde4_create_handbook()/kde4_create_manpage() targets that need
# the DocBook XSL toolchain and meinproc4, both gutted in Kuaternity.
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
