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
