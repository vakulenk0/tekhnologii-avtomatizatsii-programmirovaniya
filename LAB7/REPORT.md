# Лабораторная работа №7. Сборка и доставка приложения в GitHub Actions

[Отчёт со скриншотами (Word)](REPORT.docx).

Д. М. Вакуленко, группа ФИ-61

## Цель

Настроить проверки и сборку «Доски задач». Для доставки взять образ,
прошедший проверку в CI, и развернуть его без повторной сборки в двух
учебных окружениях.

## Как проходит сборка

При отправке коммита или открытии pull request GitHub Actions проверяет
настройки Django, миграции и тесты приложения. Отдельный шаг запускает
проверку конечной модели и Bash-скрипта для ЛР1. Если любой из этих шагов завершается ошибкой,
до Docker-сборки workflow не доходит.

Собранный контейнер запускается на runner. После того как Docker
помечает его готовым, проверяются адреса `/` и `/healthz/`. Тот же образ
затем запускается с PostgreSQL и параметрами ЛР5 из `LAB5/.env.example`.
Если включена
переменная `PUBLISH_IMAGE`, проверенный образ из `main` отправляется в
GitHub Container Registry (GHCR), где получает тег по SHA коммита.
Для развёртывания используется digest: в отличие от тега, он однозначно
указывает, какая версия образа попадает в кластер.

Конфигурация доставки сначала использует digest в `tap-staging`, затем
передаёт ту же ссылку в `tap-production`, если второй этап включён.
Доступ к кластеру не нужен обычному CI. Секреты не хранятся в Git.
Порядок настройки описан в [инструкции ЛР №7](./).

## Что получилось проверить

[Прогон GitHub Actions](https://github.com/vakulenk0/tekhnologii-avtomatizatsii-programmirovaniya/actions/runs/46833663994)
для коммита `b85961b` завершился успешно. Прошли проверки Django и
конечной модели, собрался Docker-образ, контейнер ответил на оба запроса.
Публикацию в GHCR и развёртывание в k3s в этом прогоне не запускали.

## Индивидуальная проверка

Изменение из задания преподавателя нужно внести отдельным коммитом
и добавить тест, если меняется поведение доски. Для защиты пригодятся
ссылка на коммит, прогон Actions, digest опубликованного образа и вывод
kubectl из двух окружений. По скриншотам до и после можно показать,
что индивидуальное изменение действительно появилось в приложении,
а не только прошло сборку.

## Приложения

### `.github/workflows/ci.yml`

```yaml
name: TAP — tests and Docker image

"on":
  push:
  pull_request:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  test_and_build:
    runs-on: ${{ vars.TAP_ARCH == 'arm64' && 'ubuntu-24.04-arm' || 'ubuntu-24.04' }}
    timeout-minutes: 15
    steps:
      - uses: actions/checkout@d23441a48e516b6c34aea4fa41551a30e30af803 # v6.1.0
        with:
          persist-credentials: false
      - uses: actions/setup-python@ece7cb06caefa5fff74198d8649806c4678c61a1 # v6.3.0
        with:
          python-version: "3.12"
      - name: Validate shell scripts
        shell: bash
        run: |
          sh -n LAB7/scripts/deploy.sh
          sh -n LAB7/scripts/install-kubectl.sh
          sh -n LAB6/scripts/install-k9s.sh
          LAB7/scripts/test-deploy.sh
      - name: Check LAB1 variant 3
        shell: bash
        run: bash LAB1/test-variant3.sh
      - name: Check Django and run tests
        working-directory: LAB2/app
        env:
          DJANGO_DEBUG: "1"
        run: |
          python -m pip install --disable-pip-version-check -r requirements.txt
          python manage.py check
          python manage.py makemigrations --check --dry-run
          python manage.py test
      - name: Check the finite workflow model
        run: |
          python -m unittest discover -s MODEL_CHECKING -p 'test_*.py'
          python MODEL_CHECKING/check_model.py --tasks 3
      - name: Build Docker image
        run: |
          docker build --label "org.opencontainers.image.source=${GITHUB_SERVER_URL}/${GITHUB_REPOSITORY}" \
            --label "org.opencontainers.image.revision=${GITHUB_SHA}" \
            -f LAB4/Dockerfile -t "tap-board:${GITHUB_SHA}" LAB2/app
      - name: Smoke test of the packaged image
        shell: bash
        run: |
          set -eu
          container="$(docker run --detach --publish 127.0.0.1::8000 \
            --health-interval=2s --health-start-period=15s \
            --env "DJANGO_SECRET_KEY=$(openssl rand -hex 32)" \
            --env DJANGO_DEBUG=0 --env DJANGO_ALLOWED_HOSTS=127.0.0.1 \
            "tap-board:${GITHUB_SHA}")"
          trap 'err=$?; if [ "$err" -ne 0 ]; then docker logs "$container" || true; fi; docker rm -f "$container" >/dev/null 2>&1 || true' EXIT
          for attempt in {1..45}; do
            test "$(docker inspect --format '{{.State.Running}}' "$container")" = true
            health="$(docker inspect --format '{{.State.Health.Status}}' "$container")"
            case "$health" in
              healthy) break ;;
              unhealthy) echo 'Container health check failed.' >&2; exit 1 ;;
              *) sleep 1 ;;
            esac
          done
          test "$health" = healthy || { echo 'Container did not become ready.' >&2; exit 1; }
          address="$(docker port "$container" 8000/tcp)"
          curl -fsS --max-time 5 "http://$address/healthz/"
          curl -fsS --max-time 5 --output /dev/null "http://$address/"
      - name: Check the LAB5 variant with Docker Compose
        if: runner.environment == 'github-hosted'
        working-directory: LAB5
        shell: bash
        run: |
          set -euo pipefail
          LAB_VARIANT="$(sed -n 's/^LAB_VARIANT=//p' .env.example)"
          if [[ ! "$LAB_VARIANT" =~ ^[1-9][0-9]{0,2}$ ]] || (( LAB_VARIANT > 254 )); then
            echo 'LAB5/.env.example must contain a numeric LAB_VARIANT from 1 to 254.' >&2
            exit 2
          fi
          export LAB_VARIANT
          export TAP_IMAGE="tap-board:$GITHUB_SHA"
          export COMPOSE_PROJECT_NAME="tap-lab5-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT"
          DJANGO_SECRET_KEY="$(openssl rand -hex 32)"
          POSTGRES_PASSWORD="$(openssl rand -hex 24)"
          printf '::add-mask::%s\n' "$DJANGO_SECRET_KEY" "$POSTGRES_PASSWORD"
          export DJANGO_SECRET_KEY POSTGRES_PASSWORD
          LAB_TEMPLATE_DIR="$(bash prepare-templates.sh)"
          export LAB_TEMPLATE_DIR
          sudo install -d -o 10001 -g 10001 -m 0750 "$PWD/logs/runtime"

          cleanup() {
            local result=$? down_result=0
            trap - EXIT
            if (( result != 0 )); then
              docker compose logs --no-color --tail=80 || true
            fi
            docker compose down --volumes || down_result=$?
            if (( result == 0 )); then
              result=$down_result
            fi
            exit "$result"
          }
          trap cleanup EXIT

          docker compose config --quiet
          docker compose up -d --wait --wait-timeout 120 --no-build
          web_id="$(docker compose ps -q web)"
          test "$(docker inspect --format '{{.Image}}' "$web_id")" = "$(docker image inspect --format '{{.Id}}' "$TAP_IMAGE")"
          bash verify.sh
      - name: Export the already-tested image
        if: github.ref == 'refs/heads/main' && github.event_name != 'pull_request' && vars.PUBLISH_IMAGE == 'true'
        shell: bash
        run: |
          set -euo pipefail
          docker image save "tap-board:${GITHUB_SHA}" | gzip -1 > "${RUNNER_TEMP}/tap-board.tar.gz"
      - name: Pass image to publisher
        if: github.ref == 'refs/heads/main' && github.event_name != 'pull_request' && vars.PUBLISH_IMAGE == 'true'
        uses: actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7.0.2
        with:
          name: tap-board-${{ github.sha }}
          path: ${{ runner.temp }}/tap-board.tar.gz
          if-no-files-found: error
          overwrite: true
          retention-days: 1
          compression-level: 0

  publish_ghcr:
    if: github.ref == 'refs/heads/main' && github.event_name != 'pull_request' && vars.PUBLISH_IMAGE == 'true'
    needs: test_and_build
    runs-on: ubuntu-24.04
    timeout-minutes: 15
    permissions:
      packages: write
    steps:
      - uses: actions/download-artifact@9000827ccba6bdab643e8b6fd33ac0654aef8333 # v8.0.2
        with:
          name: tap-board-${{ github.sha }}
          path: ${{ runner.temp }}
      - name: Publish tested image and record digest
        shell: bash
        env:
          GHCR_TOKEN: ${{ github.token }}
        run: |
          set -euo pipefail
          umask 077
          export DOCKER_CONFIG="$(mktemp -d)"
          trap 'rm -rf -- "$DOCKER_CONFIG"' EXIT
          image="ghcr.io/${GITHUB_REPOSITORY,,}"
          tag="$image:$GITHUB_SHA"
          docker image load --input "${RUNNER_TEMP}/tap-board.tar.gz"
          local_config="$(docker image inspect --format '{{.Id}}' "tap-board:$GITHUB_SHA")"
          docker image tag "tap-board:$GITHUB_SHA" "$tag"
          printf '%s\n' "$GHCR_TOKEN" | docker login ghcr.io -u "$GITHUB_ACTOR" --password-stdin
          unset GHCR_TOKEN
          docker image push "$tag"
          digest="$(docker buildx imagetools inspect --format '{{.Manifest.Digest}}' "$tag")"
          [[ "$digest" =~ ^sha256:[0-9a-f]{64}$ ]]
          pushed_config="$(docker buildx imagetools inspect --raw "$image@$digest" | jq -er '.config.digest')"
          [[ "$pushed_config" == "$local_config" ]]
          printf 'IMAGE_BY_DIGEST=%s@%s\n' "$image" "$digest"
          printf '### Проверенный образ\n\nКоммит: `%s`\n\nОбраз: `%s@%s`\n' \
            "$GITHUB_SHA" "$image" "$digest" >> "$GITHUB_STEP_SUMMARY"
```

### `.github/workflows/deploy.yml`

```yaml
name: TAP — deploy a verified GHCR image

"on":
  workflow_dispatch:
    inputs:
      image_commit:
        description: "Полный SHA коммита из сводки CI"
        required: true
        type: string
      image_digest:
        description: "Digest из сводки CI в формате sha256:..."
        required: true
        type: string
      promote_production:
        description: "После успешного staging запустить production"
        default: false
        type: boolean

permissions:
  contents: read

concurrency:
  group: tap-k3s-deploy
  cancel-in-progress: false

jobs:
  verify_image:
    if: github.ref == 'refs/heads/main' && vars.DEPLOY_ENABLED == 'true'
    runs-on: ubuntu-24.04
    timeout-minutes: 5
    permissions:
      packages: read
    outputs:
      image: ${{ steps.verify.outputs.image }}
    steps:
      - name: Check the published digest of the given commit
        id: verify
        shell: bash
        env:
          CI_COMMIT: ${{ inputs.image_commit }}
          CI_DIGEST: ${{ inputs.image_digest }}
          GHCR_TOKEN: ${{ github.token }}
        run: |
          set -euo pipefail
          [[ "$CI_COMMIT" =~ ^[0-9a-f]{40}$ ]] || { echo 'Enter a complete commit SHA.' >&2; exit 2; }
          [[ "$CI_DIGEST" =~ ^sha256:[0-9a-f]{64}$ ]] || { echo 'Enter the SHA256 digest.' >&2; exit 2; }
          umask 077
          export DOCKER_CONFIG="$(mktemp -d)"
          trap 'rm -rf -- "$DOCKER_CONFIG"' EXIT
          image="ghcr.io/${GITHUB_REPOSITORY,,}"
          printf '%s\n' "$GHCR_TOKEN" | docker login ghcr.io -u "$GITHUB_ACTOR" --password-stdin
          unset GHCR_TOKEN
          actual="$(docker buildx imagetools inspect --format '{{.Manifest.Digest}}' "$image:$CI_COMMIT")"
          [[ "$actual" == "$CI_DIGEST" ]] || { echo 'This digest does not match the commit tag in GHCR.' >&2; exit 1; }
          printf 'image=%s@%s\n' "$image" "$actual" >> "$GITHUB_OUTPUT"

  deploy_staging:
    needs: verify_image
    environment: staging
    runs-on: ubuntu-24.04
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@d23441a48e516b6c34aea4fa41551a30e30af803 # v6.1.0
        with:
          persist-credentials: false
      - name: Deploy to tap-staging
        shell: bash
        env:
          KUBE_CONTEXT: ${{ vars.KUBE_CONTEXT }}
          KUBECTL_VERSION: ${{ vars.KUBECTL_VERSION }}
          KUBECONFIG_B64: ${{ secrets.KUBECONFIG_B64 }}
          IMAGE_BY_DIGEST: ${{ needs.verify_image.outputs.image }}
        run: |
          set -euo pipefail
          : "${KUBECONFIG_B64:?Configure the staging environment secret}" "${KUBE_CONTEXT:?}" "${KUBECTL_VERSION:?}" "${IMAGE_BY_DIGEST:?}"
          umask 077
          tmpdir="$(mktemp -d)"
          trap 'rm -rf -- "$tmpdir"' EXIT
          printf '%s' "$KUBECONFIG_B64" | base64 --decode > "$tmpdir/kubeconfig"
          unset KUBECONFIG_B64
          LAB7/scripts/install-kubectl.sh "$KUBECTL_VERSION" "$tmpdir/kubectl"
          PATH="$tmpdir:$PATH" KUBECONFIG="$tmpdir/kubeconfig" \
            LAB7/scripts/deploy.sh "$KUBE_CONTEXT" tap-staging "$IMAGE_BY_DIGEST"

  deploy_production:
    if: inputs.promote_production
    needs: [verify_image, deploy_staging]
    environment: production
    runs-on: ubuntu-24.04
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@d23441a48e516b6c34aea4fa41551a30e30af803 # v6.1.0
        with:
          persist-credentials: false
      - name: Deploy to tap-production
        shell: bash
        env:
          KUBE_CONTEXT: ${{ vars.KUBE_CONTEXT }}
          KUBECTL_VERSION: ${{ vars.KUBECTL_VERSION }}
          KUBECONFIG_B64: ${{ secrets.KUBECONFIG_B64 }}
          IMAGE_BY_DIGEST: ${{ needs.verify_image.outputs.image }}
        run: |
          set -euo pipefail
          : "${KUBECONFIG_B64:?Configure the production environment secret}" "${KUBE_CONTEXT:?}" "${KUBECTL_VERSION:?}" "${IMAGE_BY_DIGEST:?}"
          umask 077
          tmpdir="$(mktemp -d)"
          trap 'rm -rf -- "$tmpdir"' EXIT
          printf '%s' "$KUBECONFIG_B64" | base64 --decode > "$tmpdir/kubeconfig"
          unset KUBECONFIG_B64
          LAB7/scripts/install-kubectl.sh "$KUBECTL_VERSION" "$tmpdir/kubectl"
          PATH="$tmpdir:$PATH" KUBECONFIG="$tmpdir/kubeconfig" \
            LAB7/scripts/deploy.sh "$KUBE_CONTEXT" tap-production "$IMAGE_BY_DIGEST"
```

## Фактический запуск

В [прогоне GitHub Actions №47093933656](https://github.com/vakulenk0/tekhnologii-avtomatizatsii-programmirovaniya/actions/runs/47093933656) из ветки `lab7-status-demo` прошли 14 тестов. Один проверенный образ доставлен в два раздельных временных окружения: staging-demo и production-demo. В обоих поднялись веб-приложение и PostgreSQL, фильтр проверен по HTTP. Фильтр демонстрационный; отдельный runner на локальном целевом стенде не регистрировался, преподавательское индивидуальное изменение не подтверждено.
