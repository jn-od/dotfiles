# RDI terminal shortcuts. Source explicitly from Bash or zsh; sourcing does not
# authenticate or contact AWS. Requires the current SSO-based company RDI CLI.
# Keep credentials and machine-specific defaults outside this file.

_rdi_command() {
  AWS_CONFIG_FILE="${AWS_CONFIG_FILE:-$HOME/.aws/config}" \
    command rdi --aws-profile "${RDI_AWS_PROFILE:-rdi-dev}" \
    --role "${RDI_AWS_ROLE:-ps-eng-opendoor}" "$@"
}

# Print an instance ID by zero-based list index, or accept an explicit ID.
# Indexes follow `rdi list` order and can change; use an ID for a stable target.
rdid() {
  local target="${1-0}" listing id count

  if [ "$#" -gt 1 ]; then
    printf '%s\n' 'usage: rdid [index|instance-id]' >&2
    return 2
  fi

  case "$target" in
    i-?*)
      case "${target#i-}" in
        *[!0123456789abcdef]*) ;;
        *) printf '%s\n' "$target"; return 0 ;;
      esac
      ;;
  esac
  case "$target" in
    ''|*[!0123456789]*)
      printf '%s\n' 'usage: rdid [index|instance-id]' >&2
      return 2
      ;;
  esac

  listing="$(_rdi_command list)" || return $?
  id="$(printf '%s\n' "$listing" | awk -v target="$target" '
    $1 ~ /^i-[[:xdigit:]]+$/ {
      if (seen++ == target) {
        print $1
        exit
      }
    }
  ')"
  if [ -z "$id" ]; then
    count="$(printf '%s\n' "$listing" | awk '
      $1 ~ /^i-[[:xdigit:]]+$/ { count++ }
      END { print count + 0 }
    ')"
    printf 'No RDI instance at index %s (%s found)\n' "$target" "$count" >&2
    return 1
  fi
  printf '%s\n' "$id"
}

rdis() {
  local id
  if [ "$#" -gt 1 ]; then
    printf '%s\n' 'usage: rdis [index|instance-id]' >&2
    return 2
  fi
  id="$(rdid "${1-0}")" || return $?
  _rdi_command start "$id"
}

rdir() {
  local id
  if [ "$#" -gt 1 ]; then
    printf '%s\n' 'usage: rdir [index|instance-id]' >&2
    return 2
  fi
  id="$(rdid "${1-0}")" || return $?
  _rdi_command reboot "$id"
}
