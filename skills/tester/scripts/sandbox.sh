#!/usr/bin/env bash
# One isolated sandbox per tester persona: a git worktree with the current working tree,
# separate data, home and temp directories, a free block of ports, and an optional VM clone.
# Never modifies the source repository's files or the source VM.
#
#   sandbox.sh create  <run> <persona> [--repo PATH] [--vm VMX] [--snapshot NAME]
#   sandbox.sh list    <run>
#   sandbox.sh destroy <run> [persona]
#
# TESTER_ROOT (default ${TMPDIR:-/tmp}/testers) holds <run>/<persona>/.
# TESTER_PORT_BASE (default 18000): ports are handed out in blocks of 10 from there.
set -euo pipefail

ROOT="${TESTER_ROOT:-${TMPDIR:-/tmp}/testers}"
PORT_BASE="${TESTER_PORT_BASE:-18000}"

die() { echo "sandbox: $*" >&2; exit 1; }
valid() { [[ "$1" =~ ^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$ ]] || die "bad name: $1"; }

port_free() { ! ss -Htln "sport = :$1" 2>/dev/null | grep -q .; }

# The first block of 10 ports not used by another sandbox of any run and not listening now.
pick_ports() {
  local taken p ok i
  taken=$(cat "$ROOT"/*/*/port 2>/dev/null || true)
  for ((p = PORT_BASE; p < 65000; p += 10)); do
    grep -qx "$p" <<<"$taken" && continue
    ok=1
    for ((i = 0; i < 10; i++)); do port_free $((p + i)) || { ok=0; break; }; done
    ((ok)) && { echo "$p"; return; }
  done
  die "no free port block"
}

create() {
  local run="$1" persona="$2"; shift 2
  valid "$run"; valid "$persona"
  local repo="" vm="" snap="tester-base"
  while (($#)); do
    case "$1" in
      --repo) repo="$(cd "$2" && pwd)"; shift 2 ;;
      --vm) vm="$2"; shift 2 ;;
      --snapshot) snap="$2"; shift 2 ;;
      *) die "unknown option $1" ;;
    esac
  done
  local box="$ROOT/$run/$persona"
  [[ -e "$box" ]] && die "$box exists; destroy it first"
  mkdir -p "$box"/{data,home,logs,evidence}
  # Chrome's socket path must stay under about 100 bytes, so the temp directory is short and
  # lives outside the sandbox; the sandbox links to it and destroy removes it.
  local short="${TESTER_SHORT_TMP:-/tmp/tst-$(id -u)}/$run-$persona"
  mkdir -p "$short" && ln -s "$short" "$box/tmp" && echo "$short" >"$box/short_tmp"
  local port; port=$(pick_ports); echo "$port" >"$box/port"

  local target="$ROOT/$run/_shared/target"
  if [[ -n "$repo" ]]; then
    git -C "$repo" rev-parse --show-toplevel >/dev/null 2>&1 || die "$repo is not a git repository"
    repo=$(git -C "$repo" rev-parse --show-toplevel)
    echo "$repo" >"$box/repo"
    git -C "$repo" worktree add --detach --quiet "$box/worktree" HEAD
    # What is on disk now: uncommitted changes and untracked (not ignored) files.
    git -C "$repo" diff --binary HEAD | git -C "$box/worktree" apply --whitespace=nowarn --allow-empty
    git -C "$repo" ls-files --others --exclude-standard -z |
      rsync -a --from0 --files-from=- "$repo/" "$box/worktree/"
    # Installed dependencies, linked read only in spirit: testers must not install into them.
    while IFS= read -r -d '' nm; do
      local rel="${nm#"$repo"/}"
      [[ -e "$box/worktree/$rel" ]] || ln -s "$nm" "$box/worktree/$rel"
    done < <(find "$repo" -maxdepth 3 -name node_modules -type d -prune -not -path '*/.git/*' -print0)
    mkdir -p "$target"
  fi

  if [[ -n "$vm" ]]; then
    [[ -f "$vm" ]] || die "no VM at $vm"
    command -v vmrun >/dev/null || die "vmrun not installed"
    local clone="$box/vm/$persona.vmx" kind=full
    mkdir -p "$box/vm"
    if vmrun -T ws listSnapshots "$vm" 2>/dev/null | tail -n +2 | grep -qx "$snap"; then
      vmrun -T ws clone "$vm" "$clone" linked -snapshot="$snap" -cloneName="tester-$run-$persona"
      kind=linked
    else
      vmrun -T ws clone "$vm" "$clone" full -cloneName="tester-$run-$persona"
    fi
    sed -i '/^ethernet[0-9]*\.generatedAddress\(Offset\)\? =/d' "$clone"
    echo "$clone" >"$box/vm.path"; echo "$kind" >"$box/vm.kind"
  fi

  cat >"$box/env" <<EOF
# source this before starting anything: set -a && . ./env && set +a
TESTER_RUN=$run
TESTER_PERSONA=$persona
TESTER_BOX=$box
PORT=$port
PORT_LAST=$((port + 9))
DATA_DIR=$box/data
HOME=$box/home
XDG_CONFIG_HOME=$box/home/.config
XDG_DATA_HOME=$box/home/.local/share
XDG_CACHE_HOME=$box/home/.cache
TMPDIR=$short
EVIDENCE=$box/evidence
LOGS=$box/logs
CARGO_HOME=${CARGO_HOME:-$HOME/.cargo}
RUSTUP_HOME=${RUSTUP_HOME:-$HOME/.rustup}
CARGO_TARGET_DIR=$target
npm_config_cache=${npm_config_cache:-$HOME/.npm}
PLAYWRIGHT_BROWSERS_PATH=${PLAYWRIGHT_BROWSERS_PATH:-$HOME/.cache/ms-playwright}
EOF
  [[ -f "$box/vm.path" ]] && echo "TESTER_VM=$(cat "$box/vm.path")" >>"$box/env"
  echo "$box"
}

list() {
  local run="$1"; valid "$run"
  [[ -d "$ROOT/$run" ]] || die "no run $run under $ROOT"
  printf '%-14s %-6s %-7s %s\n' PERSONA PORT VM PATH
  for box in "$ROOT/$run"/*/; do
    local p; p=$(basename "$box"); [[ "$p" == _shared ]] && continue
    printf '%-14s %-6s %-7s %s\n' "$p" "$(cat "$box/port")" "$(cat "$box/vm.kind" 2>/dev/null || echo -)" "${box%/}"
  done
}

destroy_one() {
  local box="$1"
  [[ -f "$box/port" ]] || die "$box is not a sandbox"
  if [[ -f "$box/vm.path" ]]; then
    local vmx; vmx=$(cat "$box/vm.path")
    vmrun -T ws stop "$vmx" hard >/dev/null 2>&1 || true
    vmrun -T ws deleteVM "$vmx" >/dev/null 2>&1 || true
  fi
  if [[ -f "$box/repo" ]]; then
    git -C "$(cat "$box/repo")" worktree remove --force "$box/worktree" 2>/dev/null || true
    git -C "$(cat "$box/repo")" worktree prune
  fi
  [[ -f "$box/short_tmp" ]] && case "$(cat "$box/short_tmp")" in /tmp/*) rm -rf "$(cat "$box/short_tmp")" ;; esac
  # Only ever delete inside the tester root.
  case "$(realpath "$box")" in "$(realpath "$ROOT")"/*) rm -rf "$box" ;; *) die "refusing to delete $box" ;; esac
  echo "removed $box"
}

destroy() {
  local run="$1" persona="${2:-}"; valid "$run"
  [[ -d "$ROOT/$run" ]] || die "no run $run under $ROOT"
  if [[ -n "$persona" ]]; then valid "$persona"; destroy_one "$ROOT/$run/$persona"; return; fi
  for box in "$ROOT/$run"/*/; do
    [[ "$(basename "$box")" == _shared ]] && continue
    destroy_one "${box%/}"
  done
  rm -rf "${ROOT:?}/$run"
  echo "removed run $run"
}

cmd="${1:-}"; shift || true
case "$cmd" in
  create) (($# >= 2)) || die "create <run> <persona> [--repo PATH] [--vm VMX]"; create "$@" ;;
  list) (($# == 1)) || die "list <run>"; list "$1" ;;
  destroy) (($# >= 1)) || die "destroy <run> [persona]"; destroy "$@" ;;
  *) sed -n '2,12p' "$0"; exit 2 ;;
esac
