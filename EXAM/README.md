# ТАП — подготовка к экзамену

## Допуск и оценка

По файлу ЭИОС «Экзаменационные задания по дисциплине “Технология автоматизации программирования”», стр. 3:

- В день экзамена нужно **сдать и защитить все отчёты**, **явиться без опоздания** и **иметь при себе зачётную книжку**. Неявка без уважительной причины, в том числе из-за опоздания, означает «не явился».
- Итог — среднее арифметическое двух оценок за теоретические ответы и одной за практику: `(Т1 + Т2 + П) / 3`. Округление отдельно не оговорено.
- Теория: «удовлетворительно» — раскрыть суть в общих чертах; «хорошо» — раскрыть её полностью и отразить конкретное содержание; «отлично» — показать глубокое понимание и привести примеры.
- Практика: «удовлетворительно» — пункты 1–2 с мелкими недоработками; «хорошо» — пункты 1–3 с мелкими недоработками; «отлично» — все три пункта выполнены корректно.

Вопросы 1–12 посвящены DevOps, Scrum, CI/CD, IaC и контейнерам; 13–28 —
архитектуре, Git и Django; 29–40 — Docker, GitLab CI и Kubernetes;
41–50 — управлению рисками. При подготовке полезно связать определение
с примером из лабораторных: что настроили, зачем и при каких условиях
такое решение не подойдёт.

## 1. Apache и bind mount

Файлы: [Dockerfile](apache/Dockerfile), [compose.yaml](apache/compose.yaml), [index.html](apache/index.html).

Выполните команды на **отдельной учебной ВМ**, из корня `LABS`.
Вместо `07` укажите двузначный номер билета. Если каталог с таким номером
уже существует, команда остановится на `mkdir`. Прежде чем продолжить
вручную, проверьте, что в каталоге нет чужих файлов.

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

Apache видит каталог хоста в режиме только для чтения. Поменяйте номер
версии в `index.html` на хосте и повторите запрос: Apache отдаст новую
страницу без пересборки образа. Стенд можно остановить командой
`docker compose -f EXAM/apache/compose.yaml down`; HTML на хосте сохранится.

## 2. CI/CD для обновления веб-страницы

Пример изменения: добавить информационный блок и повысить видимый маркер до версии 2.

```text
Ветка + commit → Merge Request → CI: проверить HTML, собрать Apache и проверить URL
→ сохранить HTML-артефакт по SHA коммита → CD: развернуть на staging → smoke-тест
→ подтверждение → применить тот же артефакт на целевом стенде → smoke-тест
```

В CI проверьте, что сервер отвечает HTTP 200 и отдаёт новый блок с номером
версии. Если задание меняет поведение страницы, добавьте тест нужного
действия в браузере. При доставке сначала запишите новую страницу во
временный файл в `/settingsNN`, затем замените им `index.html` одним
переименованием. Предыдущую версию артефакта сохраните для отката. Доступ
на запись в целевой каталог нужен только заданию развёртывания, а не тестам.

## 3. Deployment с двумя контейнерами и NodePort

Для экзамена используется отдельный [манифест](k8s/exam.yaml).
Deployment запускает один Pod с **Django и PostgreSQL**. Django ждёт
подключения к БД на `127.0.0.1:5432`, применяет миграции и начинает
принимать HTTP-запросы на порту 8000. PostgreSQL пишет данные на том,
подключённый через PVC. NodePort `30086` ведёт к Django и не открывает БД.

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

На другой машине в учебной сети выполните
`curl -fsS http://<IPv4_узла>:30086/healthz/`. При исправном запуске Pod
будет в состоянии `2/2`, сервис — типа `NodePort`, а запрос вернёт
`{"status": "ok"}`. Доска должна открываться по
`http://<IPv4_узла>:30086/`. Если обращаетесь по имени, а не по IP,
добавьте это имя в `DJANGO_ALLOWED_HOSTS`. Чтобы остановить стенд, но
оставить том с данными, выполните
`sudo k3s kubectl -n tap-exam delete deployment,service exam-board`.

Справка: [интерполяция Compose](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/),
[тома Compose](https://docs.docker.com/reference/compose-file/services/#volumes),
[NodePort](https://kubernetes.io/docs/concepts/services-networking/service/#type-nodeport),
[зависимые переменные Kubernetes](https://kubernetes.io/docs/tasks/inject-data-application/define-interdependent-environment-variables/).
