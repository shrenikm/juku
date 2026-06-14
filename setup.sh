#!/usr/bin/env bash
#
# Set up the juku conda environment and install the project into it. Idempotent:
# creates the env if missing, otherwise updates it, then (re)installs juku.

set -euo pipefail

ENV_NAME="juku"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if ! command -v conda >/dev/null 2>&1; then
    echo "error: conda not found on PATH. Install miniconda/anaconda first." >&2
    exit 1
fi

# 1. Create or update the juku conda env from environment.yml (python + uv).
if conda env list | grep -qE "^${ENV_NAME}[[:space:]]"; then
    echo "Conda env '${ENV_NAME}' exists; updating from environment.yml."
    conda env update -n "${ENV_NAME}" -f "${SCRIPT_DIR}/environment.yml" --prune
else
    echo "Creating conda env '${ENV_NAME}' from environment.yml."
    conda env create -f "${SCRIPT_DIR}/environment.yml"
fi

# 2. Install the juku project (with dev deps) into the env using uv.
echo "Installing juku (editable, with dev extras) into the '${ENV_NAME}' env."
conda run -n "${ENV_NAME}" uv pip install -e "${SCRIPT_DIR}[dev]"

echo
echo "Done. The juku CLI now lives in the '${ENV_NAME}' env:"
echo "    conda run -n ${ENV_NAME} juku --help"
