#!/bin/sh
# Offline shortcut tests: every command, HOME and state file is temporary.
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd -P)

if [ "${1-}" != worker ]; then
  temp=$(mktemp -d "${TMPDIR:-/tmp}/rdi-shell-tests.XXXXXX")
  trap 'rm -rf -- "$temp"' EXIT HUP INT TERM
  mkdir -p "$temp/bin" "$temp/home" "$temp/state"
  # A real cloud/auth command is a test failure, never a fallback.
  for name in aws aws-agent-auth saml2aws; do
    printf '#!/bin/sh\nexit 99\n' > "$temp/bin/$name"
    chmod +x "$temp/bin/$name"
  done
  cat > "$temp/bin/rdi" <<'STUB'
#!/bin/sh
set -eu
printf '%s\n' "$*" >> "$RDI_TEST_LOG"
printf '%s\n' "$AWS_CONFIG_FILE" > "$RDI_TEST_CONFIG"
[ "$1" = --aws-profile ] && [ "$3" = --role ] || exit 98
shift 4
case "$1" in
  list)
    [ "${RDI_TEST_LIST_STATUS:-0}" = 0 ] || exit "$RDI_TEST_LIST_STATUS"
    if [ "${RDI_TEST_EMPTY:-0}" = 0 ]; then
      printf '%s\n' 'SSO notice, not an instance' 'Instance ID Type State' \
        'i-0123456789abcdef0 c7g.4xlarge running' \
        'i-0fedcba9876543210 m8g.12xlarge stopped'
    fi
    ;;
  start|reboot) exit "${RDI_TEST_MUTATE_STATUS:-0}" ;;
  *) exit 97 ;;
esac
STUB
  chmod +x "$temp/bin/rdi"
  for shell in bash zsh; do
    binary=$(command -v "$shell" || true)
    if [ -z "$binary" ]; then
      printf 'SKIP RDI shortcuts: %s not installed\n' "$shell"
      continue
    fi
    env -i HOME="$temp/home" PATH="$temp/bin:/usr/bin:/bin" TMPDIR="$temp/state" \
      RDI_TEST_LOG="$temp/state/log" RDI_TEST_OUT="$temp/state/out" \
      RDI_TEST_ERR="$temp/state/err" RDI_TEST_CONFIG="$temp/state/config" \
      "$binary" -f "$0" worker
    printf 'PASS RDI shortcuts: %s\n' "$shell"
  done
  exit
fi

expect_status() {
  expected=$1
  shift
  actual=0
  "$@" > "$RDI_TEST_OUT" 2> "$RDI_TEST_ERR" || actual=$?
  if [ "$actual" != "$expected" ]; then
    printf 'Expected status %s, got %s: %s\n' "$expected" "$actual" "$*" >&2
    exit 1
  fi
}

: > "$RDI_TEST_LOG"
export AWS_PROFILE=unrelated-project
. "$root/shared/rdi-shell.sh"
. "$root/shared/rdi-shell.sh"
[ ! -s "$RDI_TEST_LOG" ]
[ "$AWS_PROFILE" = unrelated-project ]

for shortcut in rdid rdis rdir; do
  expect_status 2 "$shortcut" 0 extra
  expect_status 2 "$shortcut" -1
  expect_status 2 "$shortcut" ''
  expect_status 2 "$shortcut" i-invalid
  [ ! -s "$RDI_TEST_LOG" ]
done

expect_status 0 rdid
[ "$(< "$RDI_TEST_CONFIG")" = "$HOME/.aws/config" ]
[ -z "${AWS_CONFIG_FILE+x}" ]
[ "$(< "$RDI_TEST_OUT")" = i-0123456789abcdef0 ]
expect_status 0 rdid 01
[ "$(< "$RDI_TEST_OUT")" = i-0fedcba9876543210 ]
expect_status 1 rdid 2
[ "$(< "$RDI_TEST_ERR")" = 'No RDI instance at index 2 (2 found)' ]

: > "$RDI_TEST_LOG"
expect_status 0 rdis 1
expected=$(printf '%s\n' \
  '--aws-profile rdi-dev --role ps-eng-opendoor list' \
  '--aws-profile rdi-dev --role ps-eng-opendoor start i-0fedcba9876543210')
[ "$(< "$RDI_TEST_LOG")" = "$expected" ]

: > "$RDI_TEST_LOG"
expect_status 0 rdis i-0fedcba9876543210
[ "$(< "$RDI_TEST_LOG")" = '--aws-profile rdi-dev --role ps-eng-opendoor start i-0fedcba9876543210' ]
expect_status 0 rdir i-0123456789abcdef0
[ "$AWS_PROFILE" = unrelated-project ]

export RDI_AWS_PROFILE='custom profile' RDI_AWS_ROLE=custom-role
export AWS_CONFIG_FILE="$HOME/custom config"
: > "$RDI_TEST_LOG"
expect_status 0 rdir 0
[ "$(< "$RDI_TEST_CONFIG")" = "$AWS_CONFIG_FILE" ]
expected=$(printf '%s\n' \
  '--aws-profile custom profile --role custom-role list' \
  '--aws-profile custom profile --role custom-role reboot i-0123456789abcdef0')
[ "$(< "$RDI_TEST_LOG")" = "$expected" ]
unset RDI_AWS_PROFILE RDI_AWS_ROLE AWS_CONFIG_FILE

export RDI_TEST_LIST_STATUS=9
: > "$RDI_TEST_LOG"
expect_status 9 rdis
[ "$(< "$RDI_TEST_LOG")" = '--aws-profile rdi-dev --role ps-eng-opendoor list' ]
unset RDI_TEST_LIST_STATUS

export RDI_TEST_EMPTY=1
: > "$RDI_TEST_LOG"
expect_status 1 rdir
[ "$(< "$RDI_TEST_ERR")" = 'No RDI instance at index 0 (0 found)' ]
[ "$(< "$RDI_TEST_LOG")" = '--aws-profile rdi-dev --role ps-eng-opendoor list' ]
unset RDI_TEST_EMPTY

export RDI_TEST_MUTATE_STATUS=7
expect_status 7 rdis i-0fedcba9876543210
expect_status 7 rdir i-0123456789abcdef0
