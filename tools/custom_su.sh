#!/system/bin/sh
PATH=/system/bin:/system/xbin:/sbin:/vendor/bin
SUQ=/data/local/tmp/suqueue

if [ "$1" = "-v" ] || [ "$1" = "--version" ]; then
  echo "2.82:SUPERSU"
  exit 0
fi
if [ "$1" = "-V" ]; then
  echo "282"
  exit 0
fi
if [ "$1" = "-h" ] || [ "$1" = "--help" ]; then
  echo "Usage: su [options] [--] [args...]"
  echo "  -c, --command COMMAND"
  echo "  -v, --version"
  echo "  -V"
  exit 0
fi

CMD=""
have_cmd=0
while [ $# -gt 0 ]; do
  case "$1" in
    -c|--command)
      shift
      CMD="$1"
      shift
      have_cmd=1
      break
      ;;
    -s|--shell|-cn|--context)
      shift
      shift
      ;;
    -m|-p|-l|--mount-master|--preserve-environment|--login|-)
      shift
      ;;
    --)
      shift
      break
      ;;
    *)
      break
      ;;
  esac
done

if [ "$have_cmd" -eq 0 ] && [ $# -gt 0 ]; then
  if [ "$1" = "0" ]; then
    shift
  fi
  CMD="$*"
  have_cmd=1
fi

run_root() {
  [ -d "$SUQ" ] || { echo "su: queue directory missing" >&2; return 1; }
  base="su_$$_$(date +%s 2>/dev/null)"
  while [ -e "$SUQ/$base.req" ] || [ -e "$SUQ/$base.out" ] || [ -e "$SUQ/$base.rc" ]; do
    base="${base}x"
  done
  req="$SUQ/$base.req"
  tmp="$SUQ/$base.tmp"
  out="$SUQ/$base.out"
  rcfile="$SUQ/$base.rc"
  {
    echo '#!/system/bin/sh'
    echo 'export PATH=/system/bin:/system/xbin:/sbin:/vendor/bin'
    echo " $1"
  } > "$tmp" 2>/dev/null || { echo "su: cannot write request" >&2; return 1; }
  mv "$tmp" "$req" 2>/dev/null || { rm -f "$tmp"; echo "su: cannot submit request" >&2; return 1; }
  i=0
  while [ ! -f "$rcfile" ] && [ "$i" -lt 6000 ]; do
    sleep 0.05
    i=$((i + 1))
  done
  if [ ! -f "$rcfile" ]; then
    rm -f "$req" "$tmp" 2>/dev/null
    echo "su: timeout" >&2
    return 1
  fi
  cat "$out" 2>/dev/null
  rc=$(cat "$rcfile" 2>/dev/null)
  rm -f "$out" "$rcfile" "$req" "$base.done" 2>/dev/null
  case "$rc" in
    ''|*[!0-9]*) return 1 ;;
    *) return "$rc" ;;
  esac
}

if [ "$have_cmd" -eq 1 ]; then
  run_root "$CMD"
  exit $?
fi

while IFS= read -r line; do
  case "$line" in
    exit|exit\ *)
      exit 0
      ;;
    '')
      echo
      ;;
    *)
      run_root "$line"
      ;;
  esac
done
exit 0
