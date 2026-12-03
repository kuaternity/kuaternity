# ---- konsole specific: doc/manual handbook -----------------------------
# konsole's top-level file unconditionally builds doc/manual, whose only target
# is kde4_create_handbook() (needs the DocBook XSL toolchain and meinproc4,
# both gutted in Kuaternity).  Gate it on WITH_KDOCTOOLS like the other
# packages do.
edit("CMakeLists.txt", "add_subdirectory( doc/manual )\n",
     "if(WITH_KDOCTOOLS)\n"
     "add_subdirectory( doc/manual )\n"
     "else(WITH_KDOCTOOLS)\n"
     '  message(STATUS "Kuaternity: DocBook toolchain gutted; skipping doc/manual")\n'
     "endif(WITH_KDOCTOOLS)\n")