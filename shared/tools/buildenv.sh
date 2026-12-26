# What the xp-*-for-mint/build.sh scripts share (sourced from the script's folder, with $CALLER set
# to the folder it was started in).

# from_caller PATH: PATH as the caller meant it: relative ones are relative to $CALLER
from_caller() {
  case "$1" in ""|/*) echo "$1" ;; *) echo "$CALLER/$1" ;; esac
}

# ensure_venv DIR: a venv with Pillow in DIR, also when an earlier install failed half-way
ensure_venv() {
  "$1/bin/python" -I -c 'import PIL' 2>/dev/null && return
  python3 -m venv "$1"
  "$1/bin/pip" install -q pillow
}
