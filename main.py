"""Grader entrypoint: copy PREDICTED.json to /output/PREDICTED.json.

Runs in a sandbox with no network, a read-only repo at /bot, and an
arbitrary working directory, so locate PREDICTED.json relative to this
file (or MAKEFUN_BOT_DIR) rather than the current directory.
"""

import os
import shutil


def main() -> None:
    bot_dir = os.environ.get("MAKEFUN_BOT_DIR") or os.path.dirname(
        os.path.abspath(__file__)
    )
    output_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(output_dir, exist_ok=True)
    shutil.copyfile(
        os.path.join(bot_dir, "PREDICTED.json"),
        os.path.join(output_dir, "PREDICTED.json"),
    )


if __name__ == "__main__":
    main()
