# Лабораторная работа №7. Автоматизация CI/CD
Группа ФИ-61 · Д. М. Вакуленко

## Цель
Автоматизировать проверки и сборку образа, затем развёртывать проверенную версию в разных окружениях.

## Конвейер
| Стадия | Вход | Граница успеха |
|---|---|---|
| Тестирование | Git-коммит и закреплённые зависимости | Django-check, отсутствие незафиксированных миграций, тесты приложения и конечной модели. |
| Сборка и упаковка | Успешное тестирование и Dockerfile | Образ собран и связан с конкретным коммитом; в GitLab образ доступен для следующих стадий. |
| Staging | Образ того же коммита | Применён в учебном staging; rollout и HTTP-проверка успешны. |
| Production | Тот же образ после staging | Развёртывание разрешается вручную в другом окружении; состояние проверяется отдельно. |

GitLab CI — основной вариант с этапами публикации и развёртывания. GitHub Actions предусмотрен как дополнительная проверка тестов и сборки. На целевой системе поставить GitLab Runner и зарегистрировать его в проекте. Параметры Runner, registry и доступа к кластеру создаются в настройках проекта, не в Git. Индивидуальное изменение для ЛР7 следует сверить с заданием преподавателя; базовый pipeline не выдаётся за его выполнение. Подробности — в [инструкции ЛР7](./).

## Контрольный эксперимент
Запустить pipeline в окружении курса; сверить идентификатор образа в build и deploy. Вызвать контролируемый сбой теста на учебной ветке и проверить, что последующие стадии не запускаются. Затем выполнить успешный pipeline, проверить staging и отдельно подтвердить учебный production, если настроено второе окружение.

## Что приложить после запуска
По §4.7.9: скриншоты выполнения задания, репозитория и зарегистрированного Runner, листинг `.gitlab-ci.yml` (ниже), скриншоты реального Pipeline. В демонстрацию включить итог тестов, идентификатор образа и статусы развёртываний. Локальный тест конфигурации не заменяет Runner и кластер.

## Приложения

### A. Конфигурация GitLab CI/CD
Файл: `.gitlab-ci.yml`.

```yaml
stages:
  - test
  - build
  - deploy

default:
  tags:
    - tap-lab

test_django:
  stage: test
  image: python:3.12-slim-bookworm
  variables:
    DJANGO_DEBUG: "1"
  script:
    - LAB7/scripts/test-deploy.sh
    - python -m pip install --disable-pip-version-check -r LAB2/app/requirements.txt
    - cd LAB2/app
    - python manage.py check
    - python manage.py makemigrations --check --dry-run
    - python manage.py test

package_image:
  stage: build
  image:
    name: moby/buildkit:v0.35.1-rootless
    entrypoint: [""]
  needs: [test_django]
  variables:
    BUILDKITD_FLAGS: --oci-worker-no-process-sandbox
  rules:
    - if: '$CI_COMMIT_BRANCH == "main" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  script:
    - |
      set -eu
      : "${CI_REGISTRY:?Enable the GitLab Container Registry}" "${CI_REGISTRY_IMAGE:?}" "${CI_REGISTRY_USER:?}" "${CI_REGISTRY_PASSWORD:?}"
      umask 077
      DOCKER_CONFIG="$(mktemp -d)"
      metadata="$(mktemp)"
      export DOCKER_CONFIG
      trap 'rm -rf "$DOCKER_CONFIG"; rm -f "$metadata"' EXIT
      auth="$(printf '%s:%s' "$CI_REGISTRY_USER" "$CI_REGISTRY_PASSWORD" | base64 | tr -d '\r\n')"
      printf '{"auths":{"%s":{"auth":"%s"}}}\n' "$CI_REGISTRY" "$auth" > "$DOCKER_CONFIG/config.json"
      unset auth
      buildctl-daemonless.sh build \
        --frontend dockerfile.v0 \
        --local context=LAB2/app \
        --local dockerfile=LAB4 \
        --output "type=image,name=$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA,push=true" \
        --metadata-file "$metadata"
      digest="$(sed -n 's/.*"containerimage\.digest"[[:space:]]*:[[:space:]]*"\(sha256:[0-9a-f]\{64\}\)".*/\1/p' "$metadata")"
      printf '%s\n' "$digest" | grep -Eq '^sha256:[0-9a-f]{64}$'
      printf 'TAP_PACKAGED_IMAGE=%s@%s\n' "$CI_REGISTRY_IMAGE" "$digest" > tap-image.env
  artifacts:
    expire_in: 7 days
    reports:
      dotenv: tap-image.env
    paths:
      - tap-image.env

.deploy_k8s:
  stage: deploy
  image: alpine:3.22
  rules:
    - if: '$CI_COMMIT_BRANCH == "main" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH && $DEPLOY_ENABLED == "true"'
      when: manual
      allow_failure: false
  before_script:
    - apk add --no-cache ca-certificates curl
    - LAB7/scripts/install-kubectl.sh "${KUBECTL_VERSION:?Configure kubectl version for K3s}" /usr/local/bin/kubectl
  script:
    - LAB7/scripts/deploy.sh "${KUBE_CONTEXT:?Configure GitLab agent context}" "$KUBE_NAMESPACE" "${TAP_PACKAGED_IMAGE:?Image artifact missing}"

deploy_staging:
  extends: .deploy_k8s
  needs:
    - job: package_image
      artifacts: true
  variables:
    KUBE_CONTEXT: $KUBE_CONTEXT_STAGING
    KUBE_NAMESPACE: tap-staging
  environment:
    name: staging
    deployment_tier: staging
  resource_group: tap-staging

deploy_production:
  extends: .deploy_k8s
  needs:
    - job: package_image
      artifacts: true
    - job: deploy_staging
      artifacts: false
  variables:
    KUBE_CONTEXT: $KUBE_CONTEXT_PRODUCTION
    KUBE_NAMESPACE: tap-production
  environment:
    name: production
    deployment_tier: production
  resource_group: tap-production
```
