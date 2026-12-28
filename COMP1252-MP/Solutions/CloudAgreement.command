#!/bin/zsh
# Open a separate, read-only comparison of the locked review and frozen AI labels.
set -e
cd "$(dirname "$0")/.."
if [[ -z "$CONDA_PREFIX" || "$CONDA_DEFAULT_ENV" != "COMP1252-MP" ]]; then
  for base in "$HOME/.miniconda3" "$HOME/miniconda3" "$HOME/anaconda3" /opt/anaconda3; do
    if [[ -f "$base/etc/profile.d/conda.sh" ]]; then
      source "$base/etc/profile.d/conda.sh"
      break
    fi
  done
  conda activate COMP1252-MP
fi
exec python -B Solutions/compare_cloud_labels.py --open
