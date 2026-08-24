from __future__ import annotations

import unittest
from unittest.mock import patch

from kruiser.__main__ import main
from kruiser.fast_startup import FastStartupResult


class MainTests(unittest.TestCase):
    def test_fast_startup_result_is_forwarded_to_normal_path(self) -> None:
        application = object()
        fast_result = FastStartupResult(
            application=application,
            startup_override=True,
        )

        with (
            patch(
                "kruiser.__main__.try_fast_startup",
                return_value=fast_result,
            ),
            patch("kruiser.app.main") as run_application,
        ):
            main()

        run_application.assert_called_once_with(
            application=application,
            startup_override=True,
        )


if __name__ == "__main__":
    unittest.main()
