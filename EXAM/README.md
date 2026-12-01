# ТАП — подготовка к экзамену

## Допуск и оценка

По файлу ЭИОС «Экзаменационные задания по дисциплине “Технология автоматизации программирования”», стр. 3:

- В день экзамена нужно **сдать и защитить все отчёты**, **явиться без опоздания** и **иметь при себе зачётную книжку**. Неявка без уважительной причины, в том числе из-за опоздания, означает «не явился».
- Итог — среднее арифметическое двух оценок за теоретические ответы и одной за практику: `(Т1 + Т2 + П) / 3`. Округление отдельно не оговорено.
- Теория: «удовлетворительно» — раскрыть суть в общих чертах; «хорошо» — раскрыть её полностью и отразить конкретное содержание; «отлично» — показать глубокое понимание и привести примеры.
- Практика: «удовлетворительно» — пункты 1–2 с мелкими недоработками; «хорошо» — пункты 1–3 с мелкими недоработками; «отлично» — все три пункта выполнены корректно.

Теорию удобно повторять блоками: вопросы 1–12 — DevOps, Scrum, CI/CD, IaC и контейнеры; 13–28 — архитектура, Git и Django; 29–40 — Docker, GitLab CI и Kubernetes; 41–50 — управление рисками. Для каждого вопроса подготовьте определение, принцип работы, ограничения и пример из лабораторных.

## 1. Apache и bind mount

Файлы: [Dockerfile](apache/Dockerfile), [compose.yaml](apache/compose.yaml), [index.html](apache/index.html).

На **отдельной учебной ВМ**, из корня `LABS`, замените `07` на двузначный номер билета. Скрипт создаёт только новый каталог; если он уже есть, сначала проверьте его содержимое и используйте нужный учебный каталог осознанно.

```sh
export TICKET=07  # пример
(
  set -eu
  case "$TICKET" in [0-9][0-9]) ;; *) echo 'Укажите две цифры' >&2; exit 2 ;; esac
  path="/settings${TICKET}"
  sudo mkdir -m 0755 -- "$path"
  sudo install -m 0644 EXAM/apache/index.html "$path/index.html"
  docker compose -f EXAM/apache/compose.yaml config
  docker compose -f EXAM/apache/compose.yaml up -d --build
  curl --retry 5 --retry-connrefused -fsS http://127.0.0.1:8079/ | grep -F 'Версия страницы: 1'
)
```

Контейнер читает каталог только на чтение. Чтобы проверить монтаж, поменяйте маркер
в учебном `index.html` на хосте и повторите запрос. Пересборка образа для изменения
HTML не требуется. Остановка: `docker compose -f EXAM/apache/compose.yaml down`;
файлы на хосте сохраняются.

## 2. CI/CD для обновления веб-страницы

Пример изменения: добавить информационный блок и повысить видимый маркер до версии 2.

```text
Ветка + commit → Merge Request → CI: проверить HTML, собрать Apache и проверить URL
→ сохранить HTML-артефакт по SHA коммита → CD: развернуть на staging → smoke-тест
→ подтверждение → применить тот же артефакт на целевом стенде → smoke-тест
```

На CI проверить наличие нового блока, HTTP 200 и отображение маркера; для атомарной
функциональности добавить тест сценария в браузере. При деплое создать временный
файл в каталоге `/settingsNN`, затем атомарно заменить `index.html` той же версии.
Предыдущий артефакт сохранить для отката. Секреты и право записи на целевой хост
не выдавать обычному тестовому job.

## 3. Deployment с двумя контейнерами и NodePort

Отдельный [манифест](k8s/exam.yaml), не заменяющий ЛР №6. Deployment держит
один Pod: **Django и PostgreSQL**. Django ждёт БД на `127.0.0.1:5432`,
выполняет миграции и слушает HTTP на 8000. PostgreSQL сохраняет данные на
PVC; NodePort открывает только HTTP на `30086`, не порт БД.

На учебном одноузловом k3s с `local-path`, из корня `LABS`:

```sh
(
  set -eu
  docker build -f LAB4/Dockerfile -t localhost/tap-board:exam LAB2/app
  img="$(mktemp -t tap-exam.XXXXXX)"
  trap 'rm -f -- "$img"' EXIT
  docker image save -o "$img" localhost/tap-board:exam
  sudo k3s ctr images import "$img"
)
sudo k3s kubectl create namespace tap-exam --dry-run=client -o yaml |
  sudo k3s kubectl apply -f -
sudo -v
# Только при первом запуске; существующий пароль должен сохраниться вместе с PVC.
python3 -c 'import secrets; [print(k + "=" + secrets.token_hex(32)) for k in ("DJANGO_SECRET_KEY", "POSTGRES_PASSWORD")]' |
  sudo k3s kubectl -n tap-exam create secret generic exam-board-env --from-env-file=/dev/stdin
sudo k3s kubectl apply -f EXAM/k8s/exam.yaml
sudo k3s kubectl -n tap-exam rollout status deployment/exam-board --timeout=300s
sudo k3s kubectl -n tap-exam get pods,service,pvc -o wide
```

Из другой машины учебной сети: `curl -fsS http://<IPv4_узла>:30086/healthz/`.
Успех — Pod `2/2`, сервис `NodePort`, `{"status": "ok"}` и доступная доска по
`http://<IPv4_узла>:30086/`. Если в вашей сети имя хоста отличается от IP узла,
добавьте конкретное имя в `DJANGO_ALLOWED_HOSTS`. Остановить стенд с
сохранением PVC: `sudo k3s kubectl -n tap-exam delete deployment,service exam-board`.

Справка: [интерполяция Compose](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/),
[тома Compose](https://docs.docker.com/reference/compose-file/services/#volumes),
[NodePort](https://kubernetes.io/docs/concepts/services-networking/service/#type-nodeport),
[зависимые переменные Kubernetes](https://kubernetes.io/docs/tasks/inject-data-application/define-interdependent-environment-variables/).
