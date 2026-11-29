"""Run BaseData's live HTTP scenarios and save redacted evidence."""
import argparse
import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8080")
    parser.add_argument("--evidence", type=Path, default=ROOT / "evidence" / "acceptance.json")
    parser.add_argument("--deployment", choices=["docker-compose", "native-nginx"],
                        default="docker-compose")
    args = parser.parse_args()
    os.environ["BASEDATA_TEST_URL"] = args.base_url
    os.environ["BASEDATA_TEST_EVIDENCE"] = str(args.evidence.resolve())
    os.environ["BASEDATA_TEST_DEPLOYMENT"] = args.deployment
    return pytest.main(["-q", "--tb=short", str(ROOT / "tests")])


if __name__ == "__main__":
    raise SystemExit(main())
