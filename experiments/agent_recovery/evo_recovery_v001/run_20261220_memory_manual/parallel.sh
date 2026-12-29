set -eo pipefail
umask 077
IFS= read -r token < "$2"
unlink "$2"
rmdir "$(dirname "$2")"
source ../../../envs/activate-streamvln.sh
printf '%s\n' "$token" | python -Bu "$(dirname "$0")/parallel.py" "$1"
