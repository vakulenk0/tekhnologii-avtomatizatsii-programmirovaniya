# ЛР №7 — CI/CD: тесты, сборка, доставка и два окружения

## Что делает CI/CD

| Шаг | Условие | Результат |
|---|---|---|
| Тестирование | pipeline в GitLab либо push / pull request в GitHub | Django checks, проверка наличия миграций, тесты приложения на SQLite. |
| Сборка и упаковка | проверки прошли; GitLab публикует из ветки `main`, назначенной веткой по умолчанию | Docker-образ с тегом коммита; GitLab Container Registry возвращает точный digest, который job передаёт как dotenv-артефакт. |
| Staging | в `main` при `DEPLOY_ENABLED=true`, ручной запуск | Образ с переданным digest применяется в `tap-staging`; job ждёт успешный rollout (готовность проверяет HTTP-страница `/`, читающая БД) и сверяет образ в Deployment. |
| Production | staging успешен, ручное подтверждение | Тот же digest применяется в `tap-production`, без повторной сборки. |

Окружения используют разные namespace, Secret и PVC. Даже на одном учебном
кластере данные staging и production не общие. Имя production здесь обозначает
учебное окружение: в каждом стенде один Pod с Django и PostgreSQL, а
`Recreate` предполагает короткую остановку при обновлении.
GitHub Actions проверяет ещё и работу HTTP `/healthz/` и `/` внутри собранного
образа; развёртывание настроено через GitLab CI.

## 1. Установить и зарегистрировать GitLab Runner на целевой ВМ

1. Создайте проект GitLab и включите Container Registry. В **Settings →
   CI/CD → Runners** создайте project runner с тегом `tap-lab` и сохраните
   выданный GitLab токен регистрации для локального ввода. В git и отчёт
   токен не помещать.
2. На целевой Debian-ВМ с Docker установите GitLab Runner из
   [официального репозитория](https://docs.gitlab.com/runner/install/linux-repository/):

```sh
curl --proto '=https' --tlsv1.2 -fSL \
  https://packages.gitlab.com/install/repositories/runner/gitlab-runner/script.deb.sh \
  -o /tmp/gitlab-runner-repo.sh
less /tmp/gitlab-runner-repo.sh
sudo bash /tmp/gitlab-runner-repo.sh
sudo apt-get install -y gitlab-runner
sudo gitlab-runner register
```

   При регистрации введите URL учебного GitLab и токен в интерактивное
   приглашение, выберите исполнитель `docker`, базовый образ
   `python:3.12-slim-bookworm`. Runner должен быть отдельным для проекта,
   с поддержкой rootless BuildKit, без запуска задач от посторонних проектов.

```sh
sudo gitlab-runner verify
sudo systemctl status gitlab-runner --no-pager
```

   Проверьте статус **Online** и тег `tap-lab` в интерфейсе GitLab. Если
   университет предоставляет runner с заданным тегом, настройку
   `default.tags` в `.gitlab-ci.yml` согласуйте с преподавателем.
3. Загрузите корень репозитория (включая `.gitlab-ci.yml`) в ветку `main`
   и назначьте её веткой по умолчанию. На странице **Build → Pipelines** проверьте `test_django` и
   `package_image`, наличие образа в Registry и артефакт `tap-image.env`
   со строкой `TAP_PACKAGED_IMAGE=...@sha256:...`.
4. По умолчанию BuildKit собирает образ для архитектуры runner, поэтому
   используйте runner той же архитектуры, что и узел k3s.

На GitHub репозиторий откроет проверки из `.github/workflows/ci.yml` после
push. Они не требуют публикации образа, подключения к кластеру или секрета
из учётной записи.

## 2. Подготовка окружений к развёртыванию

Настройте [агента GitLab для Kubernetes](https://docs.gitlab.com/user/clusters/agent/ci_cd_workflow/)
на учебном кластере k3s. Можно использовать один кластер и один разрешённый
контекст для двух отдельных namespace. Дайте CI права только на создание,
чтение и обновление Deployment, Service и PVC в этих namespace; rollout требует
также наблюдения за Deployment. Секреты создаёт оператор кластера, не job CI.
Оставьте ветку по умолчанию защищённой; если инстанс поддерживает защищённые
окружения, ограничьте запуск production уполномоченным пользователем.

Для каждого окружения явно укажите правильные `CONTEXT` и `NS` в терминале
оператора (`NS=tap-staging` или `NS=tap-production`), затем выполните один раз:

```sh
kubectl --context "$CONTEXT" create namespace "$NS"
python3 -c 'import secrets; [print(k + "=" + secrets.token_hex(32)) for k in ("DJANGO_SECRET_KEY", "POSTGRES_PASSWORD")]' |
  kubectl --context "$CONTEXT" -n "$NS" create secret generic tap-app --from-env-file=/dev/stdin
```

Отдельно создайте в каждом namespace pull secret `tap-registry` типа
`kubernetes.io/dockerconfigjson`. Используйте GitLab Deploy Token только с
правом `read_registry`, а не пароль от учётной записи или временный пароль job.
Ниже команда принимает уже созданный локальный Docker config с этими
учётными данными, без вывода секрета:

```sh
kubectl --context "$CONTEXT" -n "$NS" create secret generic tap-registry \
  --type=kubernetes.io/dockerconfigjson \
  --from-file=.dockerconfigjson="$REGISTRY_AUTH_FILE"
```

В **Settings → CI/CD → Variables** задайте:

- `DEPLOY_ENABLED`: `true` только после настройки кластера;
- `KUBE_CONTEXT_STAGING` и `KUBE_CONTEXT_PRODUCTION`: имена контекстов агента
  в формате `ПУТЬ_ПРОЕКТА_АГЕНТА:ИМЯ_АГЕНТА`;
- `KUBECTL_VERSION`: точная версия вида `vMAJOR.MINOR.PATCH`, совместимая
  с кластером (проще указать ту же minor-версию, что у его API server).
  Скрипт загрузки сверяет SHA256 официального бинарника.

## 3. Демонстрация автоматического развёртывания

1. Выполнить изменение по индивидуальному заданию преподавателя и отправить
   его отдельным коммитом в `main`. Добавить тест, если изменение
   затрагивает поведение приложения. Использовать merge request только
   если это согласовано с преподавателем; итоговый коммит должен попасть
   в `main`. Открыть pipeline этого коммита и после сборки запустить
   `deploy_staging` вручную, дождаться его успеха и проверить приложение.
2. Запустить `deploy_production` вручную. В обоих выводах должна быть
   строка `Deployment image verified:` с одинаковым digest.
3. С терминала, где есть доступ к окружениям, получить фактические состояния
   Deployment и PVC (контексты используются из настроек оператора):

```sh
kubectl --context "$STAGING_CONTEXT" -n tap-staging get deployment,pod,pvc -o wide
kubectl --context "$PRODUCTION_CONTEXT" -n tap-production get deployment,pod,pvc -o wide
```

4. Для проверки HTTP поднимите два локальных port-forward в отдельных
   терминалах и затем запросите оба адреса:

```sh
kubectl --context "$STAGING_CONTEXT" -n tap-staging port-forward service/vakulenko-app 8001:8000
kubectl --context "$PRODUCTION_CONTEXT" -n tap-production port-forward service/vakulenko-app 8002:8000
```

```sh
curl -fsS http://127.0.0.1:8001/healthz/
curl -fsS http://127.0.0.1:8002/healthz/
```

В отчёт приложите содержимое `.gitlab-ci.yml`, реальный снимок репозитория и
зарегистрированного runner, скриншоты pipeline, оба digest и вывод проверки
окружений. Покажите индивидуальное изменение до и после доставки. GitHub
Actions дополняет проверку, но не заменяет зарегистрированный GitLab Runner
и результаты развёртывания по заданию.

Если нужно повторить развёртывание вручную, из корня репозитория запустите
`LAB7/scripts/deploy.sh "$CONTEXT" "$NS" "$IMAGE_BY_DIGEST"` для
существующего доступного образа. Скрипт принимает только ссылку по SHA256
и отказывается применять её в посторонний namespace.

Если новая версия не готова, посмотрите `kubectl ... describe deployment
vakulenko-app` и события Pod. Для отката образа, убедившись в совместимости
миграций и сохранив данные, выполните для нужного окружения:

```sh
kubectl --context "$CONTEXT" -n "$NS" rollout undo deployment/vakulenko-app
kubectl --context "$CONTEXT" -n "$NS" rollout status deployment/vakulenko-app --timeout=300s
```

Откат Deployment меняет конфигурацию приложения, но не откатывает данные
и схему PostgreSQL. Для первого развёртывания предыдущей версии для отката нет.

**Источники:** [rootless BuildKit в GitLab](https://docs.gitlab.com/ci/docker/using_buildkit/),
[BuildKit: метаданные образа](https://github.com/moby/buildkit#metadata),
[агент GitLab](https://docs.gitlab.com/user/clusters/agent/ci_cd_workflow/),
[регистрация GitLab Runner](https://docs.gitlab.com/runner/register/),
[проверка бинарника kubectl](https://kubernetes.io/docs/tasks/tools/install-kubectl-linux/),
[GitHub Actions](https://docs.github.com/en/actions).
