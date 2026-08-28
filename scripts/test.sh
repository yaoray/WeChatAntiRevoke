#!/bin/bash
set -euo pipefail

project_root=$(cd "$(dirname "$0")/.." && pwd)
cd "$project_root"

PYTHONPATH=src python3 -m unittest discover -s tests -v
bash tests/test_copy_script.sh
bash tests/test_sign_copy.sh
bash tests/test_sign_refusal.sh

echo 'all tests passed'
