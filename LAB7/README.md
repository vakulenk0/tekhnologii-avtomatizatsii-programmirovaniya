# ЛР №7 — CI/CD на GitHub Actions

GitHub Actions проверяет код, собирает Docker-образ и запускает его, чтобы
проверить ответы по HTTP. Публикация в GitHub Container Registry (GHCR) и
развёртывание в k3s включаются отдельно. На staging и production должен
попасть один и тот же образ, указанный по digest.

## 1. Проверки в GitHub Actions

На вкладке **Actions** откройте **TAP — tests and Docker image**. Конфигурация
находится в [.github/workflows/ci.yml](../.github/workflows/ci.yml).
В [прогоне на коммите `b85961b`](https://github.com/vakulenk0/tekhnologii-avtomatizatsii-programmirovaniya/actions/runs/46833663994)
прошли проверки Django и Model Checking, сборка контейнера и запросы к
`/` и `/healthz/`. Для этих шагов не нужен доступ к кластеру.

Если образ нужен в реестре, задайте `PUBLISH_IMAGE=true` в
**Settings → Secrets and variables → Actions → Variables**. Затем запустите
workflow из `main` через push или **Run workflow**. На этапе публикации
появится тот же образ, который прошёл проверку контейнера. Ссылка вида
`ghcr.io/<владелец>/<репозиторий>@sha256:…` будет в **Summary**. Настройка
видимости пакета выполняется отдельно от настройки репозитория.

Для ВМ на arm64, например Debian на Mac с Apple Silicon, перед сборкой задайте
`TAP_ARCH=arm64`. Для x86-64 переменную можно не задавать. Если ARM runner
недоступен, соберите и проверьте образ на ВМ подходящей архитектуры.

## 2. Доставка в два окружения (нужен работающий k3s)

Используйте кластер из [ЛР №6](../LAB6/). У каждого стенда своё пространство
имён (`tap-staging` или `tap-production`), свои секреты и тома. Из корня
проекта выполните команды по разу для каждого окружения. В переменной
`CONTEXT` должен быть контекст учебного кластера:

```bash
NS=tap-staging  # затем отдельно tap-production
kubectl --context "$CONTEXT" create namespace "$NS"
python3 -c 'import secrets; [print(k + "=" + secrets.token_hex(32)) for k in ("DJANGO_SECRET_KEY", "POSTGRES_PASSWORD")]' |
  kubectl --context "$CONTEXT" -n "$NS" create secret generic tap-app --from-env-file=/dev/stdin
```

Для закрытого GHCR-пакета создайте в каждом пространстве имён Secret
**tap-registry**. Используйте локальный Docker config с доступом на чтение
этого пакета; сам файл не добавляйте в Git:

```bash
kubectl --context "$CONTEXT" -n "$NS" create secret generic tap-registry \
  --type=kubernetes.io/dockerconfigjson --from-file=.dockerconfigjson="$REGISTRY_AUTH_FILE"
```

**Если стенд доступен только локально.** Скопируйте полную ссылку на образ из
сводки CI и с терминала, у которого уже есть доступ к кластеру, выполните
`LAB7/scripts/deploy.sh "$CONTEXT" tap-staging "$IMAGE_BY_DIGEST"`. Проверьте
staging, затем повторите для `tap-production` с тем же
`IMAGE_BY_DIGEST`. Это ручное развёртывание: открывать Kubernetes API
для GitHub Actions здесь не требуется.

**Если GitHub Actions уже может подключиться к стенду.** В
**Settings → Environments** создайте `staging` и `production`, разрешите
развёртывание из `main`. Для каждого окружения задайте `KUBE_CONTEXT`,
`KUBECTL_VERSION` и свой секрет `KUBECONFIG_B64`. В секрет помещается
kubeconfig в base64 с правами только на объекты своего пространства имён.
Административный kubeconfig k3s здесь не нужен, а base64 сам по себе данные
не защищает. Если настройки репозитория позволяют, включите обязательное
подтверждение для production.

Задайте переменную репозитория `DEPLOY_ENABLED=true` и на `main` нажмите
**Run workflow** для **TAP — deploy a verified GHCR image** из
[.github/workflows/deploy.yml](../.github/workflows/deploy.yml).
Введите полный SHA коммита и digest `sha256:…` из сводки CI. Перед
развёртыванием workflow сверит digest с тегом коммита в GHCR. Флажок
**promote_production** разрешает второй этап только после успеха staging.

В каждом окружении дождитесь завершения обновления, сверьте ссылку на образ
и выполните HTTP-запрос:

```bash
kubectl --context "$CONTEXT" -n "$NS" rollout status deployment/vakulenko-app
kubectl --context "$CONTEXT" -n "$NS" get deployment vakulenko-app -o jsonpath='{.spec.template.spec.containers[?(@.name=="vakulenko-web")].image}'
kubectl --context "$CONTEXT" -n "$NS" port-forward service/vakulenko-app 8001:8000
# Во втором терминале:
curl -fsS http://127.0.0.1:8001/healthz/
```

## 3. Что показать

Индивидуальное изменение внесите отдельным коммитом в `main`. Если
преподаватель разрешил выбрать изменение, можно добавить фильтр по статусу и
тест для него. На защите покажите коммит и связанный с ним прогон Actions.
Когда отработает доставка, по сводке CI и выводу kubectl покажите, что в
staging и production развёрнут образ с одинаковым digest. Добавьте скриншот изменения в
приложении; результаты публикации и развёртывания пока не получены.

**Документация:** [GitHub Actions](https://docs.github.com/en/actions),
[GitHub Container Registry](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry),
[окружения GitHub](https://docs.github.com/en/actions/managing-workflow-runs-and-deployments/managing-deployments/managing-environments-for-deployment),
[установка kubectl](https://kubernetes.io/docs/tasks/tools/install-kubectl-linux/).

[Отчёт о запуске со скриншотами (Word)](REPORT.docx).
