# SPDX-License-Identifier: GPL-3.0-or-later

function(kde_install_python_file source_file destination)
    get_filename_component(source_name "${source_file}" NAME)
    get_filename_component(source_stem "${source_file}" NAME_WE)
    file(RELATIVE_PATH relative_file
        "${CMAKE_CURRENT_SOURCE_DIR}"
        "${source_file}"
    )
    get_filename_component(relative_directory "${relative_file}" DIRECTORY)

    set(build_directory
        "${CMAKE_CURRENT_BINARY_DIR}/python/${relative_directory}"
    )
    set(bytecode_file
        "${build_directory}/__pycache__/${source_stem}.cpython-${Python3_VERSION_MAJOR}${Python3_VERSION_MINOR}.pyc"
    )
    set(installed_source
        "${CMAKE_INSTALL_PREFIX}/${destination}/${source_name}"
    )

    string(MD5 target_suffix "${relative_file}")
    add_custom_command(
        OUTPUT "${bytecode_file}"
        COMMAND ${CMAKE_COMMAND} -E make_directory
            "${build_directory}/__pycache__"
        COMMAND ${Python3_EXECUTABLE}
            "${CMAKE_CURRENT_FUNCTION_LIST_DIR}/PythonCompile.py"
            --output-file "${bytecode_file}"
            --installed-file "${installed_source}"
            "${source_file}"
        DEPENDS
            "${source_file}"
            "${CMAKE_CURRENT_FUNCTION_LIST_DIR}/PythonCompile.py"
        VERBATIM
    )
    add_custom_target("python_${target_suffix}" ALL DEPENDS "${bytecode_file}")

    install(FILES "${source_file}" DESTINATION "${destination}")
    install(FILES "${bytecode_file}"
        DESTINATION "${destination}/__pycache__"
    )
endfunction()

function(kde_add_python_executable installed_script executable_name)
    set(installed_target
        "${CMAKE_INSTALL_PREFIX}/${installed_script}"
    )
    set(installed_link
        "${CMAKE_INSTALL_PREFIX}/${KDE_INSTALL_BINDIR}/${executable_name}"
    )
    get_filename_component(installed_link_directory
        "${installed_link}" DIRECTORY
    )
    file(RELATIVE_PATH link_target
        "${installed_link_directory}"
        "${installed_target}"
    )

    install(CODE "
        file(MAKE_DIRECTORY
            \"\$ENV{DESTDIR}${installed_link_directory}\"
        )
        file(CHMOD \"\$ENV{DESTDIR}${installed_target}\"
            PERMISSIONS
                OWNER_READ OWNER_WRITE OWNER_EXECUTE
                GROUP_READ GROUP_EXECUTE
                WORLD_READ WORLD_EXECUTE
        )
        execute_process(COMMAND \"${CMAKE_COMMAND}\" -E create_symlink
            \"${link_target}\"
            \"\$ENV{DESTDIR}${installed_link}\"
        )
    ")
endfunction()
