"""Grader entrypoint: copy PREDICTED.json to /output/PREDICTED.json."""

import os
import shutil


def main() -> None:
    os.makedirs("/output", exist_ok=True)
    shutil.copyfile("PREDICTED.json", "/output/PREDICTED.json")


if __name__ == "__main__":
    main()
