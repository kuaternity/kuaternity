cmake_minimum_required(VERSION 3.10)
project(externaltoolkits)

find_package(KDE4 4.6 REQUIRED)
include(KDE4Defaults)

add_definitions(${KDE4_DEFINITIONS} ${QT_DEFINITIONS})
include_directories(
   ${CMAKE_CURRENT_SOURCE_DIR}
   ${CMAKE_CURRENT_BINARY_DIR}
   ${KDE4_INCLUDES}
   ${QT_INCLUDE_DIR}
)

# kuaternity-kde-workspace's startkde sources this snippet (dev-mod.py section
# N of that package).  It is installed verbatim - no @..@ placeholders - so it
# stays a plain POSIX shell file.
configure_file(qt-env.sh ${CMAKE_CURRENT_BINARY_DIR}/qt-env.sh COPYONLY)

kde4_add_plugin(kcm_externaltoolkits externaltoolkits.cpp)
target_link_libraries(kcm_externaltoolkits ${KDE4_KDEUI_LIBS} ${KDE4_KIO_LIBS}
                      ${QT_QTGUI_LIBRARY} ${QT_QTCORE_LIBRARY})

install(TARGETS kcm_externaltoolkits DESTINATION ${PLUGIN_INSTALL_DIR})
install(FILES externaltoolkits.desktop DESTINATION ${SERVICES_INSTALL_DIR})
# startkde (kuaternity-kde-workspace) sources this exact path, so it must not
# live under share/apps (the KDE data dir) where a plain shell script would be
# easy to miss.
install(FILES ${CMAKE_CURRENT_BINARY_DIR}/qt-env.sh
        DESTINATION share/externaltoolkits)