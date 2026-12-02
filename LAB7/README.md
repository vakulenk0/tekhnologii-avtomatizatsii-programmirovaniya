# ЛР №7 — CI/CD на GitHub Actions

Учебный конвейер: автоматические проверки → сборка и HTTP-проверка контейнера → опциональная публикация этого же образа в GitHub Container Registry → управляемая доставка по точному digest в два окружения.

## 1. Запустить CI

1. Опубликуйте существующую ветку `main` в GitHub-репозиторий `labs`. На вкладке **Actions** откройте workflow **TAP — tests and Docker image** из [.github/workflows/ci.yml](../.github/workflows/ci.yml).
2. Убедитесь, что проходят проверки Django, Model Checking, сборка и проверка URL `/` и `/healthz/` внутри контейнера. Для тестов и сборки не нужны секреты кластера.
3. Если для k3s нужен публикуемый образ, установите переменную репозитория `PUBLISH_IMAGE=true` в **Settings → Secrets and variables → Actions → Variables**. Следующий запуск с `main` (push или **Run workflow**) загрузит именно протестированный образ. В сводке **Summary** появится ссылка вида `ghcr.io/<владелец>/labs@sha256:…`. Package изначально может быть закрытым; видимость пакета настраивается отдельно от видимости репозитория.
4. На arm64-узле, например Debian-ВМ на Mac с Apple Silicon, установите переменную `TAP_ARCH=arm64` перед сборкой. Если GitHub-hosted ARM runner недоступен для этого репозитория, использовать отдельный стенд/runner подходящей архитектуры или собирать и проверять целевой образ непосредственно на своей ВМ. Для узла x86-64 оставьте настройку пустой.

## 2. Доставка в два окружения (нужен работающий k3s)

Одному проверенному digest соответствуют два отдельных namespace — `tap-staging` и `tap-production`, у каждого свои настройки, секреты и PVC. Подготовьте кластер из [ЛР №6](../LAB6/). Из корня проекта локально, с правильным `CONTEXT`, один раз для каждого namespace:

```bash
NS=tap-staging  # затем отдельно tap-production
kubectl --context "$CONTEXT" create namespace "$NS"
python3 -c 'import secrets; [print(k + "=" + secrets.token_hex(32)) for k in ("DJANGO_SECRET_KEY", "POSTGRES_PASSWORD")]' |
  kubectl --context "$CONTEXT" -n "$NS" create secret generic tap-app --from-env-file=/dev/stdin
```

Если GHCR-пакет закрытый, в каждом namespace также нужен pull secret **tap-registry**. Создайте его из Docker config, содержащего только доступ на чтение соответствующего GHCR-пакета. Не публикуйте этот файл:

```bash
kubectl --context "$CONTEXT" -n "$NS" create secret generic tap-registry \
  --type=kubernetes.io/dockerconfigjson --from-file=.dockerconfigjson="$REGISTRY_AUTH_FILE"
```

- **Стэнд доступен только локально.** Не открывайте Kubernetes API в интернет ради задания. Возьмите digest из сводки CI и с доверенного терминала выполните `LAB7/scripts/deploy.sh "$CONTEXT" tap-staging "$IMAGE_BY_DIGEST"`. После проверки повторите с `tap-production` и **тем же** значением `IMAGE_BY_DIGEST`. Это ручная доставка артефакта, не запуск автоматического GitHub-деплоя.
- **Есть согласованный доступ из GitHub Actions.** В **Settings → Environments** создайте `staging` и `production` и ограничьте доступ к ним веткой `main`. В каждом Environment задайте переменные `KUBE_CONTEXT`, `KUBECTL_VERSION` и отдельный секрет `KUBECONFIG_B64` (base64 от ограниченного kubeconfig; base64 не заменяет хранение в секретах). Каждому credential давать права лишь на deploy-объекты его namespace; не использовать административный kubeconfig k3s. Для production включите required reviewers, если это поддерживает репозиторий. Установите переменную репозитория `DEPLOY_ENABLED=true`. На `main` вручную запустите **TAP — deploy a verified GHCR image** из [.github/workflows/deploy.yml](../.github/workflows/deploy.yml). Укажите из CI полный SHA коммита и `sha256:…`. Workflow сверит digest с образом в GHCR; опция **promote_production** разрешит production только после успешного staging.

После доставки проверьте rollout, точный образ и HTTP. Пример проверки каждого окружения:

```bash
kubectl --context "$CONTEXT" -n "$NS" rollout status deployment/vakulenko-app
kubectl --context "$CONTEXT" -n "$NS" get deployment vakulenko-app -o jsonpath='{.spec.template.spec.containers[?(@.name=="vakulenko-web")].image}'
kubectl --context "$CONTEXT" -n "$NS" port-forward service/vakulenko-app 8001:8000
# Во втором терминале:
curl -fsS http://127.0.0.1:8001/healthz/
```

## 3. Что показать

В отдельном коммите на `main` реализуйте задание преподавателя; если разрешено выбирать, пример — фильтр задач по статусу с автотестом. Покажите изменение, вкладку Actions с фактическим прогоном, сборку и digest, затем успешный rollout в обоих окружениях. Приложите ссылки и скриншоты только после реального запуска. Файл старого варианта GitLab не участвует в работе GitHub Actions.

**Документация:** [GitHub Actions](https://docs.github.com/en/actions),
[GitHub Container Registry](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry),
[окружения GitHub](https://docs.github.com/en/actions/managing-workflow-runs-and-deployments/managing-deployments/managing-environments-for-deployment),
[установка kubectl](https://kubernetes.io/docs/tasks/tools/install-kubectl-linux/).
