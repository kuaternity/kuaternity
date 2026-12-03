#!/usr/bin/env python3
"""Append the konsole-specific scratch edits (run after the scaffold dev-mod)."""
from pathlib import Path
ROOT = Path("/tmp/konsole-work/konsole-4.14.3")

# konsole has no tests/ dir; its handbook uses kde4_create_handbook (meinproc4)
edit("CMakeLists.txt", "add_subdirectory( doc/manual )\n",
     "if(WITH_KDOCTOOLS)\nadd_subdirectory( doc/manual )\nelse(WITH_KDOCTOOLS)\n"
     '  message(STATUS "Kuaternity: DocBook toolchain gutted; skipping doc/manual")\n'
     "endif(WITH_KDOCTOOLS)\n")
print("konsole doc/manual gated")
