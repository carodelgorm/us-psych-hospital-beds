#!/usr/bin/env bash
# Rebuild everything from CMS's raw files. Run from the repository root.
set -euo pipefail
cd "$(dirname "$0")"
python3 download_hcris.py
python3 extract_hcris.py
python3 build_panel.py
python3 build_site_data.py
