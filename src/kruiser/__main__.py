from kruiser.fast_startup import try_fast_startup


def main() -> None:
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
