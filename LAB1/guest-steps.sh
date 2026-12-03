#!/usr/bin/env bash
# Только собственная чистая гостевая Debian 12: создаёт учебную структуру и копии логов.
set -euo pipefail
if [[ $(uname -s) != Linux || ! -r /etc/os-release || $EUID != 0 ]]; then
  echo 'Запустите как root на своей Debian 12 ВМ: guest-steps.sh --lab-guest NVAR USER' >&2
  exit 2
fi
# shellcheck disable=SC1091
source /etc/os-release
[[ ${ID:-} == debian && ${VERSION_ID:-} == 12 ]]
# Debian 12 systemd 252 may miss VirtualBox on ARM without SMBIOS details.
# Only accept the Oracle VirtualBox VMMDev PCI device (80ee:cafe) there.
is_virtualbox_arm64() {
  [[ $(uname -m) == aarch64 ]] || return 1
  local pci vendor device
  for pci in /sys/bus/pci/devices/*; do
    [[ -r $pci/vendor && -r $pci/device ]] || continue
    read -r vendor < "$pci/vendor"
    read -r device < "$pci/device"
    [[ $vendor == 0x80ee && $device == 0xcafe ]] && return 0
  done
  return 1
}
systemd-detect-virt --vm --quiet || is_virtualbox_arm64 || {
  echo 'Нужна отдельная виртуальная машина.' >&2
  exit 2
}
[[ $# == 3 && $1 == --lab-guest && $2 =~ ^[1-9][0-9]{0,2}$ && $3 =~ ^[a-z][a-z0-9_-]{0,30}$ ]] ||
  { echo 'Нужны --lab-guest, номер варианта 1–254 и имя учебного пользователя.' >&2; exit 2; }
n=$2
username=$3
(( n <= 254 )) || { echo 'Номер варианта должен быть от 1 до 254.' >&2; exit 2; }
group=$(id -gn "$username")
uid=$(id -u "$username")
home=$(getent passwd "$username" | cut -d: -f6)
[[ $uid -ge 1000 && $home == "/home/$username" && $(realpath -e "$home") == "$home" ]]

site=/srv/domains/mysite.com
lab="$home/lab$n"
for path in "$site" "$lab" "$home/auth.log" "$home/syslog" "$home/find_output.txt"; do
  [[ ! -e $path && ! -L $path ]] || { echo "Ничего не перезаписано: существует $path" >&2; exit 3; }
done
[[ $(realpath -e /srv) == /srv && ! -L /srv/domains ]]
test -r /var/log/auth.log && test -r /var/log/syslog || {
  echo 'Установите и запустите rsyslog; сначала получите auth.log и syslog.' >&2
  exit 3
}

printf '\n== Система, память, uptime ==\n'
uname -srm
free -h
uptime
printf '\n== Пакеты ==\n'
apt policy git mc sudo curl 2>/dev/null

printf '\n== Макет сайта и архив логов ==\n'
install -d -m 0755 "$site/html"
install -d -m 0700 "$site/logs"
printf '%s\n' '<!doctype html><title>Учебный сайт ТАП</title><p>ЛР №1</p>' > "$site/html/site.html"
install -m 0600 /dev/null "$site/logs/apache.log"
find /var/log -mindepth 1 -maxdepth 1 -exec cp -a -- {} "$site/logs/" \;
find "$site" -maxdepth 2 -printf '%M %p\n'
printf 'Удаление не выполнялось; просмотр файлов собственного учебного дерева: find %s -xdev -type f -print\n' "$site"

printf '\n== Учётные записи (поля паролей скрыты) ==\n'
awk 'BEGIN { FS=OFS=":" } NF>1 { $2="<hidden>"; print }' /etc/passwd /etc/group /etc/shadow /etc/gshadow

printf '\n== Владелец и права ==\n'
install -d -o "$username" -g "$group" -m 0764 "$lab"
install -o "$username" -g "$group" -m 0760 /dev/null "$lab/lab$n.txt"
stat -c '%a %U:%G %n' "$lab" "$lab/lab$n.txt"

printf '\n== Выборки из логов: только на экране учебной ВМ ==\n'
tail -n "$((n * 2))" /var/log/auth.log
head -n "$((n * 3))" /var/log/syslog
samples=$(mktemp -d)
job=''
cleanup() {
  if [[ -n $job ]]; then wait "$job" 2>/dev/null || true; fi
  rm -rf -- "$samples"
}
trap cleanup EXIT
filter() {
  { grep -F -- "$1" "$2" || [[ $? == 1 ]]; } >"$3"
}
filter pam /var/log/auth.log "$samples/auth.log"
filter cron /var/log/syslog "$samples/syslog"
install -o "$username" -g "$group" -m 0600 "$samples/auth.log" "$home/auth.log"
install -o "$username" -g "$group" -m 0600 "$samples/syslog" "$home/syslog"
printf 'Строки root: '
{ grep -F -- root /var/log/auth.log || [[ $? == 1 ]]; } | wc -l

printf '\n== Процессы ==\n'
ps aux
find / \( -path /proc -o -path /sys -o -path /dev -o -path /run \) -prune -o \
  -type f -name '*log*' -print >"$samples/find_output.txt" 2>"$samples/find_errors.txt" &
job=$!
printf 'Фоновый find PID=%s\n' "$job"
if ! wait "$job"; then
  echo 'Часть путей недоступна; первые сообщения find:' >&2
  sed -n '1,10p' "$samples/find_errors.txt" >&2
fi
job=''
install -o "$username" -g "$group" -m 0600 "$samples/find_output.txt" "$home/find_output.txt"
printf 'Контрольное задание для этого варианта: %s\n' "$((n % 10 + 1))"
