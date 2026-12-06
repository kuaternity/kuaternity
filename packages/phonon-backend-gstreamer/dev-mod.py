#!/usr/bin/env python3
"""Deterministic scratch-tree modifications for the phonon-backend-gstreamer 4.8.0 build.

Run INSIDE the kuaternity-dev container.  Baseline is a pristine tarball
extract + scripts/rename_kqt.py; this script adds only the Kuaternity
compatibility/gutting changes that become packages/phonon-backend-gstreamer/patches/*.patch.
"""
from pathlib import Path
import re

ROOT = Path("/tmp/phonon-backend-gstreamer-work/phonon-backend-gstreamer-4.8.0")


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
# phonon-backend-gstreamer 4.8.0 - Kuaternity scratch edits
#
# 4.8.0 is the last Qt4 Phonon-gstreamer backend (4.9 moved to Qt5); it needs
# the isolated Phonon (kuaternity-phonon) plus GStreamer 1.0.
# ============================================================================

# ---- gstreamer plugin lookup at build time ------------------------------
# FindGStreamer resolves gstreamer-1.0 via pkg-config (fine on Arch), and the
# backend needs the *plugin* registry at runtime; nothing to install here, but
# the environment must point at the system GStreamer (startkde exports nothing
# extra because /usr is the default prefix).
_cl = ROOT / "CMakeLists.txt"
if _cl.is_file() and "GStreamer lives in the system prefix" not in _cl.read_text():
    _t = _cl.read_text()
    _t = _t.replace("install( TARGETS phonon_gstreamer DESTINATION ${PLUGIN_INSTALL_DIR} )",
                    "install( TARGETS phonon_gstreamer DESTINATION ${PLUGIN_INSTALL_DIR} )\n"
                    "# Kuaternity: GStreamer lives in the system prefix (/usr).")
    _cl.write_text(_t)
    print("  documented the gstreamer install layout")

# ---- audio sink selection: never lock the ALSA hardware -------------------
# Symptom: Kuaternity's KDE apps (knotify4, Ark, Gwenview) grab the sound card
# exclusively, so the host's PipeWire/PulseAudio apps and vice versa block each
# other first-come-first-served.
#
# Root cause: DeviceManager::createAudioSink() tries the sinks in the order
# gconfaudiosink -> alsasink -> autoaudiosink -> osssink.  alsasink opens
# /dev/snd/pcmC*xD0 directly and modern ALSA cards have no dmix by default, so
# the first client that gets there owns the device.  When a Pulse/PipeWire
# server IS reachable, Phonon::PulseSupport::isActive() is true, and the
# DeviceManager constructor already flips "auto" to "pulsesink" - but that only
# works when the element actually exists (gst-plugins-good, a new runtime dep)
# and when the sound server was already up when the backend was constructed.
# Start the sound server later (or lose the plugin) and the code silently
# returns to alsasink.
#
# Fix: try pulsesink first in the 'auto' branch as well, whenever the server is
# active.  If pulsesink cannot be opened we still fall through to alsasink, so
# this is strictly more permissive than before.
edit("gstreamer/devicemanager.cpp",
     "        if (!sink) {\n"
     "            sink = gst_element_factory_make(\"alsasink\", NULL);\n"
     "            if (canOpenDevice(sink)) {\n"
     "                debug() << \"AudioOutput using alsa audio sink\";\n",
     "        if (!sink && PulseSupport::getInstance()->isActive()) {\n"
     "            // Kuaternity: prefer the sound server.  pulsesink hands the\n"
     "            // stream to PipeWire/PulseAudio, which mixes it with every\n"
     "            // other client; alsasink takes an exclusive lock on the\n"
     "            // hardware instead, so the first program to open it wins and\n"
     "            // all other clients (host PipeWire apps included) are blocked.\n"
     "            // Needs gst-plugins-good for the element - now a runtime dep.\n"
     "            sink = gst_element_factory_make(\"pulsesink\", NULL);\n"
     "            if (canOpenDevice(sink)) {\n"
     "                debug() << \"AudioOutput using pulse audio sink\";\n"
     "            } else if (sink) {\n"
     "                gst_object_unref(sink);\n"
     "                sink = 0;\n"
     "            }\n"
     "        }\n"
     "\n"
     "        if (!sink) {\n"
     "            sink = gst_element_factory_make(\"alsasink\", NULL);\n"
     "            if (canOpenDevice(sink)) {\n"
     "                debug() << \"AudioOutput using alsa audio sink\";\n")
print("  devicemanager.cpp: auto sink prefers pulsesink over alsasink")

print("phonon-backend-gstreamer scratch modifications applied")
