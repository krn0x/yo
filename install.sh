#!/usr/bin/env bash
# Puts `clauder` on your PATH (symlink in ~/.local/bin).
set -euo pipefail
mkdir -p ~/.local/bin
ln -sf "$(cd "$(dirname "$0")" && pwd)/bin/clauder" ~/.local/bin/clauder
echo "installed: ~/.local/bin/clauder -> $(readlink ~/.local/bin/clauder)"
