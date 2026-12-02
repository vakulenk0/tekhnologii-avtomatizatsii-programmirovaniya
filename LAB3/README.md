# ЛР №3 — Docker Engine и Compose на Debian 12

Для этой работы нужна отдельная чистая ВМ с Debian 12. Если сеть настроена через NAT и DHCP, проверьте после загрузки адрес, маршрут и DNS: `ip -brief address`, `ip route`, `getent hosts download.docker.com`.

Скопируйте папку `LAB3` на ВМ, перейдите в неё и выполните:
```bash
set -o pipefail
sudo bash install-docker.sh --clean-lab-vm
sudo bash verify.sh | tee docker-verify.txt
```

Скрипт добавляет [официальный APT-репозиторий Docker](https://docs.docker.com/engine/install/debian/) для bookworm, указывает отдельный ключ через `Signed-By` и устанавливает Engine, Buildx и Compose v2. При конфликте пакетов установка останавливается и ничего не удаляет. Команды на ВМ запускаются через `sudo`; добавлять пользователя в группу `docker` не требуется. Плагин вызывается как `docker compose`, без дефиса.

Проверьте, что служба показывает `active`, выводятся версии клиента и сервера Docker, Buildx и Compose, а тестовый контейнер печатает `Hello from Docker!`. После завершения Docker удалит тестовый контейнер.

По §4.3.4 приложите вывод `docker -v`, `hostname` и `docker ps -a` со своей ВМ. Можно сохранить один скриншот, если на нём читаются все три команды.
