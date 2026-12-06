# Sourced by /opt/kuaternity/bin/startkde (installed by kuaternity-kde-workspace).
#
# Kuaternity itself is Qt 4 only, but the host's Qt 5 and Qt 6 applications
# are styled through qt5ct / qt6ct.  Exporting QT_QPA_PLATFORMTHEME here, only
# when the matching platform theme plugin is really installed, keeps a host
# without qt5ct/qt6ct on the plain platform theme instead of breaking its Qt
# applications with a missing platform theme.

if test -f "$HOME/.config/qt6ct/qt6ct.conf" \
   && test -f /usr/lib/qt6/plugins/platformthemes/libqt6ct.so ; then
    QT_QPA_PLATFORMTHEME=qt6ct
    export QT_QPA_PLATFORMTHEME
elif test -f "$HOME/.config/qt5ct/qt5ct.conf" \
     && test -f /usr/lib/qt/plugins/platformthemes/libqt5ct.so ; then
    QT_QPA_PLATFORMTHEME=qt5ct
    export QT_QPA_PLATFORMTHEME
fi