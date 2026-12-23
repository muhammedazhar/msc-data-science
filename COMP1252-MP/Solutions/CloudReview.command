#!/bin/zsh
# Double-click in Finder to reopen the existing local review.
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
if curl -fsS --max-time 3 http://127.0.0.1:8765/api/session 2>/dev/null | grep -q '"packet"'; then
  open http://127.0.0.1:8765/
else
  exec python -B Solutions/cloud_review_app.py --open
fi
