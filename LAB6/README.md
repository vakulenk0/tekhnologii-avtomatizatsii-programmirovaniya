# ЛР №6 — Django и PostgreSQL в k3s

В этой работе «Доска задач» из предыдущих лабораторных запускается в одном
Pod с двумя контейнерами: `vakulenko-web` (Django и Gunicorn) и `vakulenko-db`
(PostgreSQL 16). По §4.6.5 пособия в именах используется фамилия: пространство
имён — `vakulenko-ns`, а Pod, созданный Deployment, получает имя с началом
`vakulenko-app-…`.

У контейнеров общая сеть, поэтому Django подключается к PostgreSQL по
`127.0.0.1:5432`. После подключения приложение применяет миграции.
Service типа ClusterIP направляет только HTTP-трафик на Django. PostgreSQL
хранит данные на томе: PVC `vakulenko-data` запрашивает его у `local-path`,
а k3s создаёт PV. При обновлении `Recreate` сначала останавливает старый
Pod, чтобы два экземпляра PostgreSQL не работали с одним томом одновременно.

## 1. Установить k3s и k9s на учебной ВМ

Команды выполняются на учебной ВМ с Debian, из корня репозитория `LABS`.
Если k3s уже установлен, начните с проверки узла. На чистой ВМ сначала
скачайте официальный скрипт, просмотрите его и запустите:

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

Скрипт установки k9s проверяет SHA256 архива для amd64 или arm64. После
развёртывания в шаге 3 откройте k9s в пространстве имён лабораторной:

```sh
sudo /usr/local/bin/k9s --kubeconfig /etc/rancher/k3s/k3s.yaml -n vakulenko-ns
```

Команды `:pods`, `:deploy` и `:pvc` открывают список подов, Deployment
и запросов томов. В списке подов выберите `vakulenko-app-…` и нажмите Enter:
так на снимке k9s будут видны оба контейнера.

## 2. Собрать и импортировать образ

Выполните команды на той же ВМ из корня `LABS`. Если у пользователя пока
нет доступа к Docker, используйте `sudo docker`.

```sh
docker build -f LAB4/Dockerfile -t localhost/tap-board:lab6 LAB2/app
image_tar="$(mktemp -t tap-board.XXXXXX)"
docker image save -o "$image_tar" localhost/tap-board:lab6
sudo k3s ctr images import "$image_tar"
rm -- "$image_tar"
sudo k3s ctr images ls | grep -F 'localhost/tap-board:lab6'
```

k3s сам скачает PostgreSQL, если у ВМ есть выход в интернет. Без него
образ `docker.io/library/postgres:16-bookworm` нужно подготовить и
импортировать так же, как образ Django. Проверьте, что оба образа подходят
по архитектуре. Если пересобираете Django с прежним тегом, повторите импорт
и выполните `sudo k3s kubectl -n vakulenko-ns rollout restart
deployment/vakulenko-app`.

## 3. Создать секрет и развернуть

При первом запуске сгенерируйте ключ Django и пароль PostgreSQL. Команда
передаёт их напрямую в kubectl, без записи в репозиторий. При повторном
развёртывании с прежним томом используйте тот же Secret.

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

Откройте доступ к сервису через локальный порт ВМ:

```sh
sudo k3s kubectl -n vakulenko-ns port-forward service/vakulenko-app 8000:8000
```

В другом терминале проверьте ответ healthcheck и код ответа главной страницы:

```sh
curl -fsS http://127.0.0.1:8000/healthz/
curl -fsS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8000/
```

Если браузер на Mac, подключитесь к ВМ через SSH-туннель:
`ssh -L 8000:127.0.0.1:8000 USER@VM_IP`. На странице
`http://127.0.0.1:8000/` создайте задачу и поменяйте её статус.
Затем перезапустите Deployment. Когда новый Pod будет готов, снова запустите
port-forward: по оставшейся задаче можно проверить, что данные сохранились
на томе.

```sh
sudo k3s kubectl -n vakulenko-ns rollout restart deployment/vakulenko-app
sudo k3s kubectl -n vakulenko-ns rollout status deployment/vakulenko-app --timeout=300s
sudo k3s kubectl -n vakulenko-ns get pods,pvc
```

Для отчёта после запуска сохраните вывод команд, список PV/PVC, снимок k9s
с Pod в состоянии `2/2` и снимок браузера, на котором видна задача после
замены Pod. Если Pod не готов, начните с событий:
`sudo k3s kubectl -n vakulenko-ns describe pod -l
app.kubernetes.io/name=vakulenko-app`. Затем посмотрите логи контейнеров
(`-c vakulenko-web` / `-c vakulenko-db`). Secret и kubeconfig в отчёт не входят.

Чтобы остановить приложение, но оставить базу на томе:
`sudo k3s kubectl -n vakulenko-ns delete deployment,service vakulenko-app`.
Для этой проверки PVC удалять не нужно.

**Источники:** [установка k3s](https://docs.k3s.io/quick-start),
[k9s v0.51.0 и контрольные суммы](https://github.com/derailed/k9s/releases/tag/v0.51.0),
[импорт образов](https://docs.k3s.io/add-ons/import-images),
[локальное хранилище k3s](https://docs.k3s.io/add-ons/storage),
[Kustomize](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/).

[Отчёт о запуске со скриншотами (Word)](REPORT.docx).
