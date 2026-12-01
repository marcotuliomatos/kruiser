from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from kruiser.domain import DesktopEntry

_DEPRECATED_FIELD_CODES = frozenset("dDnmNv")
_SINGLE_ARGUMENT_CODES = frozenset("fFuU")


class ExecParseError(ValueError):
    pass


def tokenize_exec(exec_line: str) -> tuple[str, ...]:
    """Tokenize the Desktop Entry Exec grammar without invoking a shell."""

    tokens: list[str] = []
    current: list[str] = []
    quoted = False
    index = 0

    while index < len(exec_line):
        char = exec_line[index]
        if char == '"':
            quoted = not quoted
            index += 1
            continue
        if char == "\\":
            index += 1
            if index == len(exec_line):
                raise ExecParseError("trailing backslash in Exec")
            escaped = exec_line[index]
            if quoted and escaped not in {'"', "`", "$", "\\"}:
                current.append("\\")
            current.append(escaped)
            index += 1
            continue
        if char.isspace() and not quoted:
            if current:
                tokens.append("".join(current))
                current.clear()
            index += 1
            continue
        current.append(char)
        index += 1

    if quoted:
        raise ExecParseError("unterminated quote in Exec")
    if current:
        tokens.append("".join(current))
    if not tokens:
        raise ExecParseError("empty Exec")
    return tuple(tokens)


def command_executable(command: Sequence[str]) -> str:
    if not command:
        return ""
    if Path(command[0]).name != "env":
        return command[0]

    index = 1
    options_with_values = {
        "-u",
        "--unset",
        "-C",
        "--chdir",
        "-S",
        "--split-string",
    }
    while index < len(command):
        token = command[index]
        if token in options_with_values:
            index += 2
        elif token.startswith("-") or "=" in token:
            index += 1
        else:
            return token
    return ""


def forward_local_file(command: tuple[str, ...]) -> tuple[str, ...]:
    if not command[-1].startswith("file:"):
        return command
    executable = command_executable(command)
    if Path(executable).name != "flatpak":
        return command
    try:
        run = command.index("run", command.index(executable) + 1)
    except ValueError:
        return command
    # Export the document to the sandbox, keeping profile flags outside the markers.
    return (
        *command[:run + 1], "--file-forwarding", *command[run + 1:-1],
        "@@u", command[-1], "@@",
    )


def uses_shell(command: Sequence[str]) -> bool:
    shell_executables = {
        "bash",
        "csh",
        "dash",
        "fish",
        "ksh",
        "mksh",
        "sh",
        "tcsh",
        "zsh",
    }
    executable_name = Path(command_executable(command)).name.lower()
    if executable_name in shell_executables:
        return True
    if executable_name == "flatpak":
        for index, token in enumerate(command):
            if token.startswith("--command="):
                command_name = token.partition("=")[2]
            elif token == "--command" and index + 1 < len(command):
                command_name = command[index + 1]
            else:
                continue
            if Path(command_name).name.lower() in shell_executables:
                return True
    return False


def _expand_exec_token(
    token: str,
    entry: DesktopEntry,
) -> tuple[str, ...]:
    if token in {f"%{code}" for code in _SINGLE_ARGUMENT_CODES}:
        return ()
    if token == "%i":
        return ("--icon", entry.icon_name) if entry.icon_name else ()
    if token in {f"%{code}" for code in _DEPRECATED_FIELD_CODES}:
        return ()

    result: list[str] = []
    index = 0
    while index < len(token):
        char = token[index]
        if char != "%":
            result.append(char)
            index += 1
            continue
        index += 1
        if index == len(token):
            raise ExecParseError("trailing '%' in Exec")
        code = token[index]
        index += 1
        if code == "%":
            result.append("%")
        elif code == "c":
            result.append(entry.display_name)
        elif code == "k":
            if entry.path is not None:
                result.append(str(entry.path))
        elif code in _SINGLE_ARGUMENT_CODES or code == "i":
            raise ExecParseError(f"%{code} must be a separate argument")
        elif code in _DEPRECATED_FIELD_CODES:
            raise ExecParseError(f"deprecated field code %{code} must be separate")
        else:
            raise ExecParseError(f"unknown field code %{code}")
    return ("".join(result),) if result else ()


def command_prefix(entry: DesktopEntry) -> tuple[str, ...]:
    expanded = tuple(
        value
        for token in tokenize_exec(entry.exec_line)
        for value in _expand_exec_token(token, entry)
    )
    if not expanded or not expanded[0]:
        raise ExecParseError("Exec did not produce an executable")
    return expanded
