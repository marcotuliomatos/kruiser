# SPDX-License-Identifier: GPL-3.0-or-later

import argparse
import py_compile

parser = argparse.ArgumentParser()
parser.add_argument("--output-file", required=True)
parser.add_argument("--installed-file", required=True)
parser.add_argument("source_file")
arguments = parser.parse_args()

py_compile.compile(
    arguments.source_file,
    cfile=arguments.output_file,
    dfile=arguments.installed_file,
    doraise=True,
)
