# ЛР №6 — запуск Django и PostgreSQL в Kubernetes k3s

По заданию §4.6.5 пособия приложение предыдущих ЛР разворачивается в одном Pod
с двумя контейнерами: `vakulenko-web` (Django + Gunicorn) и `vakulenko-db`
(PostgreSQL 16). Используется отдельное пространство имён `vakulenko-ns`,
Deployment `vakulenko-app` даёт Pod имена вида `vakulenko-app-…`.
Контейнеры Pod используют один сетевой интерфейс: Django соединяется с СУБД по
`127.0.0.1:5432`, ждёт успешного подключения, затем выполняет миграции.
ClusterIP-сервис публикует только HTTP. PVC `vakulenko-data` запрашивает
том у `local-path`; k3s создаёт соответствующий PV. Стратегия `Recreate`
не запускает два экземпляра PostgreSQL с одной базой.

## 1. Установить k3s и k9s на учебной ВМ

Из корня репозитория `LABS` на Debian. Если учебный кластер уже работает,
заново устанавливать k3s не нужно. Для новой ВМ скачайте и просмотрите
официальный скрипт, затем запустите:

```sh
curl --proto '=https' --tlsv1.2 -fSL https://get.k3s.io -o /tmp/install-k3s.sh
less /tmp/install-k3s.sh
sh /tmp/install-k3s.sh
sudo k3s --version
sudo k3s kubectl wait --for=condition=Ready nodes --all --timeout=180s
sudo k3s kubectl get nodes -o wide
sudo k3s kubectl get storageclass local-path
LAB6/scripts/install-k9s.sh
```

Скрипт установки k9s проверяет SHA256 архива релиза для amd64/arm64. Чтобы
зафиксировать ход работы в k9s, запустите:

```sh
sudo /usr/local/bin/k9s --kubeconfig /etc/rancher/k3s/k3s.yaml -n vakulenko-ns
```

В k9s команды `:pods`, `:deploy`, `:pvc` открывают нужные ресурсы.
В списке Pod выберите запущенный Pod и нажмите Enter, чтобы увидеть
оба контейнера; сделайте скриншоты после развёртывания.

## 2. Собрать и импортировать образ

Из корня `LABS` на той же ВМ. Docker-команды выполняются пользователем
с доступом к Docker; используйте `sudo docker`, если доступ ещё не настроен.

```sh
docker build -f LAB4/Dockerfile -t localhost/tap-board:lab6 LAB2/app
image_tar="$(mktemp -t tap-board.XXXXXX)"
docker image save -o "$image_tar" localhost/tap-board:lab6
sudo k3s ctr images import "$image_tar"
rm -- "$image_tar"
sudo k3s ctr images ls | grep -F 'localhost/tap-board:lab6'
```

Образ PostgreSQL k3s скачивает сам; для узла без внешней сети аналогично
подготовьте и импортируйте `docker.io/library/postgres:16-bookworm`.
Образы должны соответствовать архитектуре узла. При пересборке с тем же тегом
повторите импорт и выполните `sudo k3s kubectl -n vakulenko-ns rollout restart
deployment/vakulenko-app`.

## 3. Создать секрет и развернуть

Генерация ключа Django и пароля PostgreSQL передаёт значения напрямую в
kubectl. Для существующей БД сохраняйте прежний Secret.

```sh
sudo k3s kubectl create namespace vakulenko-ns
sudo -v
python3 -c 'import secrets; [print(k + "=" + secrets.token_hex(32)) for k in ("DJANGO_SECRET_KEY", "POSTGRES_PASSWORD")]' |
  sudo k3s kubectl -n vakulenko-ns create secret generic tap-app --from-env-file=/dev/stdin
sudo k3s kubectl -n vakulenko-ns apply -k LAB6/k8s
sudo k3s kubectl -n vakulenko-ns rollout status deployment/vakulenko-app --timeout=300s
sudo k3s kubectl -n vakulenko-ns get deployment,pod,service,pvc -o wide
sudo k3s kubectl get pv
sudo k3s kubectl -n vakulenko-ns logs deployment/vakulenko-app -c vakulenko-web --tail=30
```

Для локального доступа на ВМ:

```sh
sudo k3s kubectl -n vakulenko-ns port-forward service/vakulenko-app 8000:8000
```

Из второго терминала ВМ:

```sh
curl -fsS http://127.0.0.1:8000/healthz/
curl -fsS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8000/
```

Если браузер открыт на Mac, поднимите SSH-туннель на ВМ:
`ssh -L 8000:127.0.0.1:8000 USER@VM_IP`. Откройте
`http://127.0.0.1:8000/`, создайте тестовую задачу и проверьте допустимые
статусы. Для проверки PV перезапустите Deployment, дождитесь нового Pod, заново
запустите port-forward и проверьте, что задача сохранилась:

```sh
sudo k3s kubectl -n vakulenko-ns rollout restart deployment/vakulenko-app
sudo k3s kubectl -n vakulenko-ns rollout status deployment/vakulenko-app --timeout=300s
sudo k3s kubectl -n vakulenko-ns get pods,pvc
```

В отчёт добавьте реальный вывод команд, состояние Pod `2/2`, скриншот k9s,
список PV/PVC и снимок браузера после перезапуска. Если Pod не готов,
проверьте события `sudo k3s kubectl -n vakulenko-ns describe pod -l
app.kubernetes.io/name=vakulenko-app` и логи каждого контейнера (`-c
vakulenko-web` / `-c vakulenko-db`). Не публикуйте Secret или kubeconfig.

Для отключения приложения с сохранением данных:
`sudo k3s kubectl -n vakulenko-ns delete deployment,service vakulenko-app`.
Не удаляйте PVC при проверке сохранения данных.

**Источники:** [установка k3s](https://docs.k3s.io/quick-start),
[k9s v0.51.0 и контрольные суммы](https://github.com/derailed/k9s/releases/tag/v0.51.0),
[импорт образов](https://docs.k3s.io/add-ons/import-images),
[локальное хранилище k3s](https://docs.k3s.io/add-ons/storage),
[Kustomize](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/).
