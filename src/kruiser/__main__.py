import sys

from kruiser.fast_startup import try_fast_startup


def _run_desktop_integration(arguments: list[str]) -> bool:
    requested = {"--register", "--unregister"}.intersection(arguments)
    if not requested:
        return False
    if arguments not in (["--register"], ["--unregister"]):
        print(
            "kruiser: --register and --unregister must be used alone",
            file=sys.stderr,
        )
        raise SystemExit(2)

    from kruiser.desktop_integration import (
        DesktopIntegrationError,
        register_desktop,
        unregister_desktop,
    )

    try:
        if arguments == ["--register"]:
            destination = register_desktop()
            print(f"Kruiser desktop integration registered at {destination}")
        else:
            destination = unregister_desktop()
            if destination is None:
                print("Kruiser desktop integration was not registered")
            else:
                print(f"Kruiser desktop integration removed from {destination}")
    except DesktopIntegrationError as error:
        print(f"kruiser: {error}", file=sys.stderr)
        raise SystemExit(1) from error
    return True


def main() -> None:
    if _run_desktop_integration(sys.argv[1:]):
        return
    fast_result = try_fast_startup()
    if fast_result.exit_code is not None:
        raise SystemExit(fast_result.exit_code)

    from kruiser.app import main as run_application

    run_application(
        application=fast_result.application,
        startup_override=fast_result.startup_override,
    )


if __name__ == "__main__":
    main()
