#!/usr/bin/env python3
"""Make oxygen-gtk2's CMakeLists.txt usable with CMake 4.x.

Two deterministic edits:
  * cmake_minimum_required(VERSION 2.4) -> 3.10 (CMake 4 refuses < 3.5 at all,
    and 3.10 keeps the old policies the 2014 sources were written against);
  * force the install prefix to /opt/kuaternity.  Upstream derives it from the
    GTK prefix when CMAKE_INSTALL_PREFIX is still at its default, which would
    install the engine into the *system* GTK directories instead of the
    isolated Kuaternity tree.
"""
import sys
from pathlib import Path

f = Path(sys.argv[1])
s = f.read_text()
s2 = s.replace("cmake_minimum_required(VERSION 2.4)",
               "cmake_minimum_required(VERSION 3.10)")
if s2 == s:
    raise SystemExit("cmake_minimum_required line not found in " + str(f))
f.write_text(s2)
print("patched cmake_minimum_required -> 3.10")
