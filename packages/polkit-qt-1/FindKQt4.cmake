# Minimal FindKQt4 module for Kuaternity's isolated Kqt 4.8.7 fork.
#
# Kqt does not ship a CMake package config.  Query kqmake (the renamed
# qmake) and locate the renamed KQt* libraries/tools explicitly.  This is
# the canonical pattern reused by kdelibs and kde-workspace.

set(KQT_PREFIX "/opt/kuaternity" CACHE PATH "Kqt installation prefix")

find_program(KQT_QMAKE_EXECUTABLE NAMES kqmake HINTS "${KQT_PREFIX}/bin" NO_DEFAULT_PATH)
find_program(KQT_MOC_EXECUTABLE NAMES kmoc HINTS "${KQT_PREFIX}/bin" NO_DEFAULT_PATH)
find_program(KQT_UIC_EXECUTABLE NAMES kuic HINTS "${KQT_PREFIX}/bin" NO_DEFAULT_PATH)
find_program(KQT_RCC_EXECUTABLE NAMES krcc HINTS "${KQT_PREFIX}/bin" NO_DEFAULT_PATH)
# qdbusxml2cpp/qdbuscpp2xml keep their historical names; KDE's CMake macros
# look them up under KQT_INSTALL_BINS.
find_program(KQT_DBUSXML2CPP_EXECUTABLE NAMES qdbusxml2cpp HINTS "${KQT_PREFIX}/bin" NO_DEFAULT_PATH)
find_program(KQT_DBUSCPP2XML_EXECUTABLE NAMES qdbuscpp2xml HINTS "${KQT_PREFIX}/bin" NO_DEFAULT_PATH)

# CMake's builtin AUTOMOC auto-detects Qt 4 by looking up the imported targets
# Qt4::moc / Qt4::uic / Qt4::rcc that upstream Modules/FindQt4.cmake creates.
# CMake 3.25 (Arch Linux 32) hard-fails the generate step with
#   AUTOMOC for target X: Could not find moc executable target Qt4::moc
# when they are absent.  CMAKE_AUTOMOC_EXECUTABLE is only a variable in newer
# CMake releases, so define the imported targets here.  CMake 4.x (x86_64)
# ignores them, which is why the omission only surfaced on i686.
if(KQT_MOC_EXECUTABLE AND NOT TARGET Qt4::moc)
  add_executable(Qt4::moc IMPORTED)
  set_target_properties(Qt4::moc PROPERTIES
    IMPORTED_LOCATION "${KQT_MOC_EXECUTABLE}")
endif()
if(KQT_UIC_EXECUTABLE AND NOT TARGET Qt4::uic)
  add_executable(Qt4::uic IMPORTED)
  set_target_properties(Qt4::uic PROPERTIES
    IMPORTED_LOCATION "${KQT_UIC_EXECUTABLE}")
endif()
if(KQT_RCC_EXECUTABLE AND NOT TARGET Qt4::rcc)
  add_executable(Qt4::rcc IMPORTED)
  set_target_properties(Qt4::rcc PROPERTIES
    IMPORTED_LOCATION "${KQT_RCC_EXECUTABLE}")
endif()

if(NOT KQT_QMAKE_EXECUTABLE)
  set(KQT4_FOUND FALSE)
  return()
endif()

function(_kqt_query _key _out)
  execute_process(
    COMMAND "${KQT_QMAKE_EXECUTABLE}" -query "${_key}"
    OUTPUT_VARIABLE _value OUTPUT_STRIP_TRAILING_WHITESPACE
    ERROR_QUIET)
  if(_value AND NOT _value STREQUAL "**Unknown**")
    set(${_out} "${_value}" PARENT_SCOPE)
  endif()
endfunction()

_kqt_query(KQT_INSTALL_PREFIX KQT_INSTALL_PREFIX)
_kqt_query(KQT_INSTALL_HEADERS KQT_INSTALL_HEADERS)
_kqt_query(KQT_INSTALL_LIBS KQT_INSTALL_LIBS)
_kqt_query(KQT_INSTALL_BINS KQT_INSTALL_BINS)
_kqt_query(KQT_INSTALL_DATA KQT_INSTALL_DATA)
_kqt_query(KQT_INSTALL_PLUGINS KQT_INSTALL_PLUGINS)
_kqt_query(KQT_INSTALL_IMPORTS KQT_INSTALL_IMPORTS)
_kqt_query(KQT_VERSION KQT_VERSION)

if(NOT KQT_INSTALL_PREFIX)
  set(KQT_INSTALL_PREFIX "${KQT_PREFIX}")
endif()
if(NOT KQT_INSTALL_HEADERS)
  set(KQT_INSTALL_HEADERS "${KQT_INSTALL_PREFIX}/include")
endif()
if(NOT KQT_INSTALL_LIBS)
  set(KQT_INSTALL_LIBS "${KQT_INSTALL_PREFIX}/lib")
endif()
if(NOT KQT_INSTALL_BINS)
  set(KQT_INSTALL_BINS "${KQT_INSTALL_PREFIX}/bin")
endif()
if(NOT KQT_INSTALL_DATA)
  set(KQT_INSTALL_DATA "${KQT_INSTALL_PREFIX}")
endif()
if(NOT KQT_INSTALL_PLUGINS)
  set(KQT_INSTALL_PLUGINS "${KQT_INSTALL_PREFIX}/plugins")
endif()
if(NOT KQT_INSTALL_IMPORTS)
  set(KQT_INSTALL_IMPORTS "${KQT_INSTALL_PREFIX}/imports")
endif()
if(NOT KQT_VERSION)
  set(KQT_VERSION "4.8.7")
endif()

set(KQT_VERSION_MAJOR 4)
set(KQT_VERSION_MINOR 8)
set(KQT_VERSION_PATCH 7)

# CMake's builtin AUTOMOC (Phonon enables it via CMAKE_AUTOMOC in
# FindPhononInternal.cmake) derives the Qt major version from the plain
# QT_VERSION_MAJOR/QT_VERSION_MINOR variables that upstream FindQt4.cmake
# defines.  Without them CMake 3.25 - the version shipped by Arch Linux 32 -
# aborts every target's autogen with
#   AUTOGEN: No valid Qt version found for target phonon. AUTOMOC disabled.
# and the sources then die on missing moc_<name>.cpp / <name>.moc includes
# (CMake 4.5 tolerates the omission, which is why the x86_64 build worked).
# Mirror upstream FindQt4.cmake so both CMake generations run AUTOMOC.
set(QT_VERSION_MAJOR "${KQT_VERSION_MAJOR}")
set(QT_VERSION_MINOR "${KQT_VERSION_MINOR}")
set(QT_VERSION_PATCH "${KQT_VERSION_PATCH}")
set(QT_VERSION "${KQT_VERSION}")

set(KQT_MKSPECS_DIR "${KQT_INSTALL_DATA}/mkspecs")
set(KQT_PLUGINS_DIR "${KQT_INSTALL_PLUGINS}")
set(KQT_IMPORTS_DIR "${KQT_INSTALL_IMPORTS}")

set(KQT_INCLUDES
  "${KQT_INSTALL_HEADERS}"
  "${KQT_INSTALL_HEADERS}/KQt"
  "${KQT_INSTALL_HEADERS}/KQtCore"
  "${KQT_INSTALL_HEADERS}/KQtGui"
  "${KQT_INSTALL_HEADERS}/KQtDBus"
  "${KQT_INSTALL_HEADERS}/KQtNetwork"
  "${KQT_INSTALL_HEADERS}/KQtOpenGL"
  "${KQT_INSTALL_HEADERS}/KQtSql"
  "${KQT_INSTALL_HEADERS}/KQtSvg"
  "${KQT_INSTALL_HEADERS}/KQtXml"
  "${KQT_INSTALL_HEADERS}/KQtScript"
  "${KQT_INSTALL_HEADERS}/KQtDeclarative")
set(KQT_DEFINITIONS -DKQT_SHARED)

find_library(KQT_QTCORE_LIBRARY NAMES KQtCore HINTS "${KQT_INSTALL_LIBS}")
find_library(KQT_QTGUI_LIBRARY NAMES KQtGui HINTS "${KQT_INSTALL_LIBS}")
find_library(KQT_QTDBUS_LIBRARY NAMES KQtDBus HINTS "${KQT_INSTALL_LIBS}")
find_library(KQT_QTOPENGL_LIBRARY NAMES KQtOpenGL HINTS "${KQT_INSTALL_LIBS}")
find_library(KQT_QTNETWORK_LIBRARY NAMES KQtNetwork HINTS "${KQT_INSTALL_LIBS}")
find_library(KQT_QTXML_LIBRARY NAMES KQtXml HINTS "${KQT_INSTALL_LIBS}")
find_library(KQT_QTSVG_LIBRARY NAMES KQtSvg HINTS "${KQT_INSTALL_LIBS}")
find_library(KQT_QTSQL_LIBRARY NAMES KQtSql HINTS "${KQT_INSTALL_LIBS}")
# QtScript (KJS) and QtDeclarative (QML 1) are built: Plasma 4's script
# engines, KWin scripting and libkdeclarative all need them.
find_library(KQT_QTSCRIPT_LIBRARY NAMES KQtScript HINTS "${KQT_INSTALL_LIBS}")
find_library(KQT_QTDECLARATIVE_LIBRARY NAMES KQtDeclarative HINTS "${KQT_INSTALL_LIBS}")
# Not built in the streamlined Kqt fork:
set(KQT_QTDESIGNER_LIBRARY "KQT_QTDESIGNER_LIBRARY-NOTFOUND")

if(KQT_QTCORE_LIBRARY)
  set(KQT_QTCORE_FOUND TRUE)
endif()
if(KQT_QTGUI_LIBRARY)
  set(KQT_QTGUI_FOUND TRUE)
endif()
if(KQT_QTDBUS_LIBRARY)
  set(KQT_QTDBUS_FOUND TRUE)
else()
  set(KQT_QTDBUS_FOUND FALSE)
endif()
if(KQT_QTOPENGL_LIBRARY)
  set(KQT_QTOPENGL_FOUND TRUE)
else()
  set(KQT_QTOPENGL_FOUND FALSE)
endif()
if(KQT_QTSCRIPT_LIBRARY)
  set(KQT_QTSCRIPT_FOUND TRUE)
else()
  set(KQT_QTSCRIPT_FOUND FALSE)
endif()
if(KQT_QTDECLARATIVE_LIBRARY)
  set(KQT_QTDECLARATIVE_FOUND TRUE)
else()
  set(KQT_QTDECLARATIVE_FOUND FALSE)
endif()
set(KQT_QTDESIGNER_FOUND FALSE)

if(KQT_QTCORE_LIBRARY AND KQT_QTGUI_LIBRARY AND KQT_MOC_EXECUTABLE AND
   KQT_UIC_EXECUTABLE AND KQT_RCC_EXECUTABLE)
  set(KQT4_FOUND TRUE)
  set(KQt4_FOUND TRUE)
else()
  set(KQT4_FOUND FALSE)
  set(KQt4_FOUND FALSE)
endif()

# CMake AUTOMOC must invoke kmoc and recognise the renamed KQ_OBJECT macro.
set(CMAKE_AUTOMOC_EXECUTABLE "${KQT_MOC_EXECUTABLE}")
set(CMAKE_AUTOMOC_MACRO_NAMES "KQ_OBJECT;Q_OBJECT")
set(CMAKE_AUTOUIC_EXECUTABLE "${KQT_UIC_EXECUTABLE}")
set(CMAKE_AUTORCC_EXECUTABLE "${KQT_RCC_EXECUTABLE}")

# Kqt4Macros.cmake was renamed by the deterministic rename; expose the
# traditional qt4_* entry points Phonon's Qt4 compatibility macros call.
if(EXISTS "${CMAKE_CURRENT_LIST_DIR}/KQt4Macros.cmake")
  include("${CMAKE_CURRENT_LIST_DIR}/KQt4Macros.cmake")
  if(NOT COMMAND qt4_wrap_ui)
    macro(qt4_wrap_ui _out)
      KQT4_WRAP_UI(${_out} ${ARGN})
    endmacro()
  endif()
  if(NOT COMMAND qt4_add_resources)
    macro(qt4_add_resources _out)
      KQT4_ADD_RESOURCES(${_out} ${ARGN})
    endmacro()
  endif()
  if(NOT COMMAND qt4_generate_moc)
    macro(qt4_generate_moc _in _out)
      KQT4_GENERATE_MOC(${_in} ${_out})
    endmacro()
  endif()
endif()

if(KQT4_FOUND)
  message(STATUS "Found Kqt4: ${KQT_INSTALL_PREFIX} (version ${KQT_VERSION})")
else()
  message(STATUS "Kqt4 not found in ${KQT_PREFIX}")
endif()

# ---- Kuaternity kdelibs compatibility layer --------------------------------
# The canonical fork finder above intentionally stays minimal.  The KDE 4
# build system below also reads a few legacy FindQt4 variables; derive them
# from the same kqmake query instead of letting CMake fall back to Qt5/Qt6.
set(KQT_INCLUDE_DIR "${KQT_INSTALL_HEADERS}")
set(KQT_QTCORE_INCLUDE_DIR "${KQT_INSTALL_HEADERS}/KQtCore")
set(KQT_QTGUI_INCLUDE_DIR "${KQT_INSTALL_HEADERS}/KQtGui")
set(KQT_QT_INCLUDE_DIR "${KQT_INSTALL_HEADERS}")
set(KQT_LIBRARY_DIR "${KQT_INSTALL_LIBS}")
set(KQT_BINARY_DIR "${KQT_INSTALL_BINS}")
set(KQT_HEADERS_DIR "${KQT_INSTALL_HEADERS}")
set(KQT_TRANSLATIONS_DIR "${KQT_INSTALL_PREFIX}/translations")
set(KQT_DOC_DIR "${KQT_INSTALL_PREFIX}/doc")
set(KQT_LIBINFIX "")
set(KQT_QMAKE_CHANGED FALSE)
set(KQT_USE_FILE "${CMAKE_ROOT}/Modules/UseQt4.cmake")
set(KQT_CONFIG "release")
set(KQT_QCONFIG "release-shared")
set(KQT_IS_STATIC FALSE)
set(KQT_QT3SUPPORT_FOUND FALSE)
set(KQT_QTWEBKIT_FOUND FALSE)
set(KQT_QTWEBKIT_LIBRARY "KQT_QTWEBKIT_LIBRARY-NOTFOUND")
find_library(KQT_QTTEST_LIBRARY NAMES KQtTest HINTS "${KQT_INSTALL_LIBS}")
find_library(KQT_QTSVG_LIBRARY  NAMES KQtSvg  HINTS "${KQT_INSTALL_LIBS}")
find_library(KQT_QTSQL_LIBRARY  NAMES KQtSql  HINTS "${KQT_INSTALL_LIBS}")
# QtScript and QtDeclarative (QML 1) are built again in Kqt 4.8.7-2: they are
# mandatory for libplasma, kross, kwin scripting and libkdeclarative.
find_library(KQT_QTSCRIPT_LIBRARY     NAMES KQtScript     HINTS "${KQT_INSTALL_LIBS}")
find_library(KQT_QTDECLARATIVE_LIBRARY NAMES KQtDeclarative HINTS "${KQT_INSTALL_LIBS}")
foreach(_kqt_mod QTCORE QTGUI QTDBUS QTNETWORK QTOPENGL QTXML QTSVG QTSQL QTTEST
                QTSCRIPT QTDECLARATIVE)
  set(KQT_${_kqt_mod}_LIB_DEPENDENCIES "")
  # The deterministic rename turns ${QT_QTSQL_LIBRARIES} into
  # ${KQT_QTSQL_LIBRARIES}; expose the plural spellings (and the original
  # unprefixed names for any un-renamed CMake snippet) alongside the singular
  # names the canonical finder sets, so link lines never end up empty.
  if(KQT_${_kqt_mod}_LIBRARY)
    set(KQT_${_kqt_mod}_LIBRARIES ${KQT_${_kqt_mod}_LIBRARY})
    set(QT_${_kqt_mod}_LIBRARIES  ${KQT_${_kqt_mod}_LIBRARY})
    set(QT_${_kqt_mod}_LIBRARY    ${KQT_${_kqt_mod}_LIBRARY})
  endif()
endforeach()

# KDE 4 CMake code still uses the lowercase Qt 4 helper names.  Emit explicit
# literal aliases so every renamed KQt4 macro keeps its historical spelling.
if(NOT COMMAND qt4_add_dbus_adaptor AND COMMAND KQT4_ADD_DBUS_ADAPTOR)
  macro(qt4_add_dbus_adaptor)
    KQT4_ADD_DBUS_ADAPTOR(${ARGN})
  endmacro()
endif()
if(NOT COMMAND qt4_add_dbus_interface AND COMMAND KQT4_ADD_DBUS_INTERFACE)
  macro(qt4_add_dbus_interface)
    KQT4_ADD_DBUS_INTERFACE(${ARGN})
  endmacro()
endif()
if(NOT COMMAND qt4_add_dbus_interfaces AND COMMAND KQT4_ADD_DBUS_INTERFACES)
  macro(qt4_add_dbus_interfaces)
    KQT4_ADD_DBUS_INTERFACES(${ARGN})
  endmacro()
endif()
if(NOT COMMAND qt4_generate_dbus_interface AND COMMAND KQT4_GENERATE_DBUS_INTERFACE)
  macro(qt4_generate_dbus_interface)
    KQT4_GENERATE_DBUS_INTERFACE(${ARGN})
  endmacro()
endif()
if(NOT COMMAND qt4_generate_moc AND COMMAND KQT4_GENERATE_MOC)
  macro(qt4_generate_moc)
    KQT4_GENERATE_MOC(${ARGN})
  endmacro()
endif()
if(NOT COMMAND qt4_get_moc_flags AND COMMAND KQT4_GET_MOC_FLAGS)
  macro(qt4_get_moc_flags)
    KQT4_GET_MOC_FLAGS(${ARGN})
  endmacro()
endif()
if(NOT COMMAND qt4_wrap_cpp AND COMMAND KQT4_WRAP_CPP)
  macro(qt4_wrap_cpp)
    KQT4_WRAP_CPP(${ARGN})
  endmacro()
endif()
if(NOT COMMAND qt4_wrap_ui AND COMMAND KQT4_WRAP_UI)
  macro(qt4_wrap_ui)
    KQT4_WRAP_UI(${ARGN})
  endmacro()
endif()
if(NOT COMMAND qt4_add_resources AND COMMAND KQT4_ADD_RESOURCES)
  macro(qt4_add_resources)
    KQT4_ADD_RESOURCES(${ARGN})
  endmacro()
endif()
if(NOT COMMAND qt4_create_translation AND COMMAND KQT4_CREATE_TRANSLATION)
  macro(qt4_create_translation)
    KQT4_CREATE_TRANSLATION(${ARGN})
  endmacro()
endif()
if(NOT COMMAND qt4_add_translation AND COMMAND KQT4_ADD_TRANSLATION)
  macro(qt4_add_translation)
    KQT4_ADD_TRANSLATION(${ARGN})
  endmacro()
endif()
if(NOT COMMAND qt4_automoc AND COMMAND KQT4_AUTOMOC)
  macro(qt4_automoc)
    KQT4_AUTOMOC(${ARGN})
  endmacro()
endif()

find_library(KQT_QTUITOOLS_LIBRARY NAMES KQtUiTools HINTS "${KQT_INSTALL_LIBS}")
