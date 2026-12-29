set -eo pipefail
umask 077
IFS= read -r token < "$2"
unlink "$2"
rmdir "$(dirname "$2")"
source ../../../envs/activate-streamvln.sh
case "$1" in
 fill-benefit) pid=1058277 ;;
 fill-normal) pid=1058285 ;;
esac
printf '%s\n' "$token" | python -Bu "$(dirname "$0")/fill.py" "${1#fill-}" "$pid"
