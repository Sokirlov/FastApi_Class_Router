# Публікація на PyPI вручну (з локальної машини)

Покрокова інструкція, як зібрати й опублікувати `fastapi-class-router`
на [PyPI](https://pypi.org/project/fastapi-class-router/) зі свого комп'ютера.
Проєкт збирається бекендом `uv_build`, тому все робиться через
[uv](https://docs.astral.sh/uv/): ні `twine`, ні `build`, ні `hatch`
окремо ставити не треба.

> Автоматичний шлях (GitHub Release → `.github/workflows/publish.yml`)
> описаний у [CONTRIBUTING.md](CONTRIBUTING.md#release-checklist).
> Цей документ про ручну публікацію.

---

## 0. Одноразове налаштування

Робиться один раз, далі пропускайте цей розділ.

1. **uv.** Перевірте, що він встановлений:

   ```bash
   uv --version
   ```

   Якщо ні: `curl -LsSf https://astral.sh/uv/install.sh | sh`
   (або `brew install uv` на macOS).

2. **Акаунти.** Потрібні два окремі акаунти з увімкненою 2FA:
   - PyPI: <https://pypi.org/account/register/>
   - TestPyPI (пісочниця для перевірки): <https://test.pypi.org/account/register/>

3. **API-токени.**
   - PyPI: <https://pypi.org/manage/account/token/>.
     Після першого релізу створіть токен зі scope
     **Project: fastapi-class-router** (а не «Entire account»).
   - TestPyPI: <https://test.pypi.org/manage/account/token/>.

   Токен починається з `pypi-` і показується лише один раз. Збережіть його
   в менеджері паролів. **Не комітьте токен** і не кладіть його у файли
   репозиторію (`.pypirc` і `.env` вже є в `.gitignore`).

4. **Як передавати токен uv.** Найпростіше через змінну оточення лише на
   час однієї команди:

   ```bash
   export UV_PUBLISH_TOKEN="pypi-..."      # токен PyPI або TestPyPI
   ```

   Після публікації: `unset UV_PUBLISH_TOKEN`.

---

## 1. Підготовка релізу

Працюйте з актуального `main` і чистого робочого дерева:

```bash
git switch main
git pull
git status            # має бути "nothing to commit, working tree clean"
uv sync               # оновити .venv під uv.lock
```

### 1.1. Підняти версію

Версія живе лише в `pyproject.toml` (`__version__` береться з метаданих
встановленого пакета). Дотримуємось [SemVer](https://semver.org/):

| Що змінилось                          | Команда                    |
|---------------------------------------|----------------------------|
| лише виправлення                      | `uv version --bump patch`  |
| нова функціональність без поломок API | `uv version --bump minor`  |
| несумісні зміни API                   | `uv version --bump major`  |

Перевірити поточну версію: `uv version`.
Подивитися результат без змін: `uv version --bump patch --dry-run`.

> PyPI **не дозволяє** перезалити ту саму версію, навіть якщо файл видалено.
> Якщо версія вже на PyPI, її треба підняти.

### 1.2. Оновити CHANGELOG.md

Перенесіть записи з `## [Unreleased]` у новий розділ
`## [X.Y.Z] - YYYY-MM-DD`, а `[Unreleased]` залиште порожнім.

---

## 2. Перевірки

```bash
make check            # ruff + mypy --strict + pytest (те саме, що в CI)
```

Не публікуйте, поки тут є помилки.

---

## 3. Збірка

```bash
make build            # = make clean && uv build
```

У `dist/` мають з'явитися рівно два файли поточної версії:

```
dist/fastapi_class_router-X.Y.Z.tar.gz
dist/fastapi_class_router-X.Y.Z-py3-none-any.whl
```

`make build` спершу очищує `dist/`, тому старі версії туди не потраплять.
Якщо збираєте без Makefile, видаліть `dist/` вручну: `uv publish`
завантажує **все**, що лежить у `dist/`.

---

## 4. Перевірка зібраних файлів

1. **Метадані й README** (так само, як їх перевірить PyPI):

   ```bash
   uvx twine check --strict dist/*
   ```

   Обидва файли мають бути `PASSED`.

2. **Вміст wheel:**

   ```bash
   unzip -l dist/*.whl
   ```

   Мають бути `fastapi_class_router/__init__.py`, `core.py`, `py.typed`
   і `LICENSE`. Тестів, прикладів і зайвих файлів там бути не повинно.

3. **Встановлення в чисте оточення:**

   ```bash
   uv run --isolated --no-project --with dist/*.whl \
     python -c "import fastapi_class_router as m; print(m.__version__)"
   ```

   Має надрукувати нову версію.

---

## 5. Пробна публікація на TestPyPI (рекомендовано)

```bash
export UV_PUBLISH_TOKEN="pypi-..."     # токен TestPyPI
make publish-test                      # = make build && uv publish --publish-url https://test.pypi.org/legacy/
unset UV_PUBLISH_TOKEN
```

Сторінка: <https://test.pypi.org/project/fastapi-class-router/>.
Перевірте, що README відображається правильно.

Перевірка встановлення з TestPyPI (залежності беремо зі звичайного PyPI,
бо на TestPyPI їх може не бути):

```bash
uv venv /tmp/fcr-test
uv pip install --python /tmp/fcr-test fastapi
uv pip install --python /tmp/fcr-test --no-deps \
  --index-url https://test.pypi.org/simple/ fastapi-class-router==X.Y.Z
/tmp/fcr-test/bin/python -c "import fastapi_class_router as m; print(m.__version__)"
rm -rf /tmp/fcr-test
```

> На TestPyPI версію теж не можна перезалити. Якщо треба повторити спробу,
> підніміть версію (наприклад, `X.Y.Z.post1` або `X.Y.Zrc1`) або просто
> перейдіть до наступного кроку, якщо все гаразд.

---

## 6. Публікація на PyPI

```bash
export UV_PUBLISH_TOKEN="pypi-..."     # токен PyPI
make publish                           # = make build && uv publish
unset UV_PUBLISH_TOKEN
```

Альтернатива без змінної оточення: `uv publish --token "pypi-..."`
(але тоді токен залишиться в історії shell).

Перевірте:

- сторінку <https://pypi.org/project/fastapi-class-router/>;
- встановлення з PyPI (може знадобитися хвилина на оновлення індексу):

  ```bash
  uv run --isolated --no-project --refresh \
    --with "fastapi-class-router==X.Y.Z" \
    python -c "import fastapi_class_router as m; print(m.__version__)"
  ```

---

## 7. Коміт, тег і GitHub Release

```bash
git add pyproject.toml uv.lock CHANGELOG.md
git commit -m "Release X.Y.Z"
git tag -a vX.Y.Z -m "vX.Y.Z"
git push origin main
git push origin vX.Y.Z
```

> Якщо ви публікували вручну, **не створюйте GitHub Release** для цього тегу
> (або вимкніть workflow), бо `publish.yml` спрацьовує на `release: published`
> і спробує залити ту саму версію вдруге. Завантаження впаде з помилкою
> «File already exists», але червоний workflow вводить в оману.
> Тег без Release workflow не запускає.

---

## Шпаргалка

```bash
git switch main && git pull && uv sync
uv version --bump patch          # або minor / major
# оновити CHANGELOG.md
make check
make build
uvx twine check --strict dist/*
export UV_PUBLISH_TOKEN="pypi-..." && make publish-test && unset UV_PUBLISH_TOKEN   # TestPyPI
export UV_PUBLISH_TOKEN="pypi-..." && make publish && unset UV_PUBLISH_TOKEN        # PyPI
git add pyproject.toml uv.lock CHANGELOG.md && git commit -m "Release X.Y.Z"
git tag -a vX.Y.Z -m "vX.Y.Z" && git push origin main vX.Y.Z
```

---

## Типові помилки

| Повідомлення                                    | Причина й рішення |
|-------------------------------------------------|-------------------|
| `400 File already exists`                       | Ця версія вже є на (Test)PyPI. Підніміть версію в `pyproject.toml` і зберіть заново. |
| `403 Invalid or non-existent authentication`    | Неправильний токен або токен від іншого сервісу (PyPI ≠ TestPyPI). |
| `403 ... isn't allowed to upload to project`    | Токен має scope іншого проєкту, або назва пакета зайнята кимось іншим. |
| `400 ... description failed to render`          | Проблема в README. Запустіть `uvx twine check --strict dist/*`, щоб побачити деталі. |
| `uv publish` заливає старі версії               | У `dist/` лишились старі файли. Використовуйте `make build` (він очищує `dist/`). |
| Нова версія не встановлюється одразу після публікації | Кеш індексу. Зачекайте хвилину або додайте `--refresh` до команди uv. |
