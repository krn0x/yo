#!/usr/bin/env bash
# Puts `yo` on your PATH (symlink in ~/.local/bin).
set -euo pipefail
mkdir -p ~/.local/bin
ln -sf "$(cd "$(dirname "$0")" && pwd)/bin/yo" ~/.local/bin/yo
echo "installed: ~/.local/bin/yo -> $(readlink ~/.local/bin/yo)"
