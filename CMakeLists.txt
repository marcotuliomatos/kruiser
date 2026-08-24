cmake_minimum_required(VERSION 3.16)

set(KRUISER_VERSION_FILE "${CMAKE_CURRENT_SOURCE_DIR}/src/kruiser/VERSION")
file(READ "${KRUISER_VERSION_FILE}" KRUISER_VERSION)
string(STRIP "${KRUISER_VERSION}" KRUISER_VERSION)
if(NOT KRUISER_VERSION MATCHES "^[0-9]+\\.[0-9]+\\.[0-9]+(\\.[0-9]+)?$")
    message(FATAL_ERROR
        "${KRUISER_VERSION_FILE} must contain a numeric version such as 1.2.3"
    )
endif()

project(kruiser VERSION "${KRUISER_VERSION}")

set(PYTHON_MIN_VERSION "3.11")
set(QT_MIN_VERSION "6.6")
set(KF_MIN_VERSION "6.0")

find_package(ECM ${KF_MIN_VERSION} REQUIRED NO_MODULE)

set(CMAKE_MODULE_PATH
    ${CMAKE_CURRENT_SOURCE_DIR}/cmake-modules
    ${ECM_MODULE_PATH}
)

include(FeatureSummary)
include(KDEInstallDirs)
include(KDECMakeSettings)

find_package(Python3 ${PYTHON_MIN_VERSION} REQUIRED COMPONENTS Interpreter)
find_package(PySide6 ${QT_MIN_VERSION} REQUIRED)
find_package(Qt6 ${QT_MIN_VERSION} REQUIRED COMPONENTS Core Gui Qml Quick)
find_package(KF6 ${KF_MIN_VERSION} REQUIRED COMPONENTS
    Config
    GuiAddons
    I18n
    Kirigami
    QQC2DesktopStyle
)
find_package(KF6KirigamiAddons 1.0 REQUIRED)

include(KDEPython)

add_library(kruiser_i18n MODULE src/i18ncontext.cpp)
target_link_libraries(kruiser_i18n PRIVATE
    Qt6::Qml
    KF6::I18n
    KF6::I18nQml
)
set_target_properties(kruiser_i18n PROPERTIES
    PREFIX ""
    OUTPUT_NAME "_kruiser_i18n"
)

execute_process(
    COMMAND ${Python3_EXECUTABLE} -c
        "import PySide6; import shiboken6; import gi; gi.require_version('Gio', '2.0'); from gi.repository import Gio; from KGuiAddons import KModifierKeyInfo"
    RESULT_VARIABLE KRUISER_PYTHON_RUNTIME_RESULT
    ERROR_VARIABLE KRUISER_PYTHON_RUNTIME_ERROR
)
if(NOT KRUISER_PYTHON_RUNTIME_RESULT EQUAL 0)
    message(FATAL_ERROR
        "Kruiser requires PyGObject with GIO 2.0 and the KGuiAddons "
        "Python bindings:\n${KRUISER_PYTHON_RUNTIME_ERROR}"
    )
endif()

set(KRUISER_PYTHON_FILES
    src/kruiser.py
    src/kruiser/__init__.py
    src/kruiser/__main__.py
    src/kruiser/app.py
    src/kruiser/application_registry.py
    src/kruiser/browsers.py
    src/kruiser/constants.py
    src/kruiser/controller.py
    src/kruiser/desktop_entries.py
    src/kruiser/discovery.py
    src/kruiser/domain.py
    src/kruiser/fast_startup.py
    src/kruiser/i18n.py
    src/kruiser/launcher.py
    src/kruiser/modifier_state.py
    src/kruiser/models/__init__.py
    src/kruiser/models/browser_models.py
    src/kruiser/models/profile_images.py
    src/kruiser/models/routing_rule_model.py
    src/kruiser/preferences.py
    src/kruiser/providers/__init__.py
    src/kruiser/providers/base.py
    src/kruiser/providers/chromium.py
    src/kruiser/providers/firefox.py
    src/kruiser/providers/generic.py
    src/kruiser/routing.py
    src/kruiser/routing_patterns.py
    src/kruiser/validation.py
)
foreach(SOURCE_FILE IN LISTS KRUISER_PYTHON_FILES)
    file(RELATIVE_PATH RELATIVE_FILE
        "${CMAKE_CURRENT_SOURCE_DIR}/src"
        "${CMAKE_CURRENT_SOURCE_DIR}/${SOURCE_FILE}"
    )
    get_filename_component(RELATIVE_DIRECTORY "${RELATIVE_FILE}" DIRECTORY)
    set(INSTALL_DIRECTORY "${KDE_INSTALL_DATADIR}/kruiser")
    if(RELATIVE_DIRECTORY)
        string(APPEND INSTALL_DIRECTORY "/${RELATIVE_DIRECTORY}")
    endif()
    kde_install_python_file(
        "${CMAKE_CURRENT_SOURCE_DIR}/${SOURCE_FILE}"
        "${INSTALL_DIRECTORY}"
    )
endforeach()
install(FILES "${KRUISER_VERSION_FILE}"
    DESTINATION ${KDE_INSTALL_DATADIR}/kruiser/kruiser
)

install(
    DIRECTORY src/kruiser/qml
    DESTINATION ${KDE_INSTALL_DATADIR}/kruiser/kruiser
    FILES_MATCHING PATTERN "*.qml"
)
install(TARGETS kruiser_i18n
    LIBRARY DESTINATION ${KDE_INSTALL_DATADIR}/kruiser/kruiser
)

kde_add_python_executable(
    "${KDE_INSTALL_DATADIR}/kruiser/kruiser.py"
    kruiser
)

configure_file(
    io.github.marcotuliomatos.kruiser.desktop.in
    io.github.marcotuliomatos.kruiser.desktop
    @ONLY
)
configure_file(
    io.github.marcotuliomatos.kruiser.metainfo.xml.in
    io.github.marcotuliomatos.kruiser.metainfo.xml
    @ONLY
)
install(FILES
    ${CMAKE_CURRENT_BINARY_DIR}/io.github.marcotuliomatos.kruiser.desktop
    DESTINATION ${KDE_INSTALL_APPDIR}
)
install(FILES
    ${CMAKE_CURRENT_BINARY_DIR}/io.github.marcotuliomatos.kruiser.metainfo.xml
    DESTINATION ${KDE_INSTALL_METAINFODIR}
)

ki18n_install(po)

feature_summary(WHAT ALL FATAL_ON_MISSING_REQUIRED_PACKAGES)
