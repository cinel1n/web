
## Запуск

Нужны Docker, Docker Compose, Buildx и OpenSSL.

```bash
sh nginx/gen_certs.sh                              # самоподписанный сертификат (один раз)
docker compose up --build -d                       # сборка и запуск
docker compose exec web python manage.py seed      # тестовые данные
```

После запуска страница со списком товаров доступна по адресу https://localhost:8443, документация API (Swagger) по адресу https://localhost:8443/api/docs/, а OpenAPI-схема по адресу https://localhost:8443/api/schema/.

Тестовый пользователь: `demo` / `demo-pass-123`. Браузер предупредит о самоподписанном сертификате.

Остановка: `docker compose down`.

## Структура проекта

В папке `config/` находятся настройки Django, маршруты и Celery. Основной код лежит в приложении `shop/`: обработчики HTTP-запросов в `views.py`, бизнес-логика в `services.py`, работа с базой данных в `repositories.py`, сборка зависимостей в `container.py`, модели в `models.py`, валидация и формат данных в `serializers.py`, ошибки в `errors.py`, Request ID и логирование запросов в `middleware.py`, кэш в `cache.py`, фоновые задачи в `tasks.py`. Там же расположены миграции (`migrations/`), команды `seed` и `explain` (`management/commands/`) и тесты (`tests/`). Конфигурация Nginx лежит в `nginx/`, статическая страница в `static/`, а контейнеризация описана в `Dockerfile` и `docker-compose.yml`.

Запрос проходит такой путь: Nginx, Gunicorn, middleware, views, services, repositories, PostgreSQL.

## API

Без входа доступны проверка работы `GET /api/health`, регистрация `POST /api/auth/register` (201, 400, 409), получение JWT `POST /api/auth/login` (200, 401), обновление токена `POST /api/auth/refresh` (200, 401), список товаров с поиском `GET /api/products?search=` (200) и один товар `GET /api/products/{id}` (200, 404).

Авторизованный пользователь может смотреть и изменять профиль через `GET` и `PATCH /api/me` (200, 400, 401) и создавать товары через `POST /api/products` (201, 400, 401, 409). Изменить товар (`PUT /api/products/{id}`: 200, 400, 401, 403, 404, 409) или удалить его (`DELETE /api/products/{id}`: 204, 401, 403, 404, 409) может только создавший его пользователь или администратор.

Для заказов есть список своих заказов `GET /api/orders` (200, 401), создание `POST /api/orders` (201, 400, 401, 404, 409), просмотр одного заказа `GET /api/orders/{id}` (200, 401, 404) и отмена `POST /api/orders/{id}/cancel` (200, 401, 404, 409).

## Подготовка к проверке

Команды из разделов ниже выполняются после этих (нужны `curl` и `python`):

```bash
API=https://localhost:8443/api
TOKEN=$(curl -sk $API/auth/login -H 'Content-Type: application/json' \
  -d '{"username":"demo","password":"demo-pass-123"}' \
  | python -c 'import sys,json; print(json.load(sys.stdin)["access"])')
```

Токен действует 30 минут.

---

## ЛР1. Окружение и первый HTTP-сервер

Окружение описано в `requirements.txt`, `manage.py` и `config/settings.py`. HTTP-сервером служит Django под управлением Gunicorn (строка `CMD` в `Dockerfile`), простейший обработчик это `HealthView` в `shop/views.py`. Контейнеризация приложения сделана в `Dockerfile` и `.dockerignore`, запуск всех сервисов описан в `docker-compose.yml`.

Проверка (видны строка статуса, заголовки и тело ответа):

```bash
docker compose ps
curl -ik $API/health
```

## ЛР2. REST API для CRUD

Операции GET, POST, PUT и DELETE для товаров реализованы в классах `ProductListView` и `ProductDetailView` в `shop/views.py`, маршруты заданы в `shop/urls.py`. Статус-коды выставляются в `shop/views.py` и в `shop/errors.py`. Пагинацию с параметрами `limit` и `offset` выполняет функция `paginated`. OpenAPI-спецификация строится по декораторам `@extend_schema`, а маршруты документации подключены в `config/urls.py`.

Проверка: Swagger по адресу `/api/docs/`. Выгрузить спецификацию в файл:

```bash
docker compose exec -T web python manage.py spectacular > openapi.yaml
```

## ЛР3. Валидация и обработка ошибок

Формат, тип и диапазон входных данных проверяются в `shop/serializers.py`, бизнес-правила реализованы в `shop/services.py`. Ошибки 4xx и 5xx обрабатываются в `shop/errors.py`. Логирование настроено там же и в словаре `LOGGING` в `config/settings.py`.

Бизнес-правила: название товара уникально; нельзя заказать больше остатка; товары в заказе не повторяются; нельзя удалить товар, который есть в заказах; нельзя отменить заказ дважды.

Все ошибки API имеют один формат:

```json
{"error": {"code": "conflict", "message": "Товар с таким названием уже есть", "details": null, "request_id": "..."}}
```

Проверка (ответ 400 с перечнем неверных полей):

```bash
curl -ik $API/products -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' -d '{"name":"x","price":-1,"stock":-5}'
```

## ЛР4. Архитектура с разделением слоёв

Приложение разделено на слои. Handler (`shop/views.py`) разбирает запрос и формирует ответ, Service (`shop/services.py`) содержит бизнес-правила, Repository (`shop/repositories.py`) выполняет запросы к базе данных. Dependency Injection сделан так: зависимости передаются сервисам в конструктор, а собираются в `shop/container.py`. Конфигурация берётся из переменных окружения (функция `env` в `config/settings.py`, значения задаются в `docker-compose.yml`). Работа с базой данных идёт через ORM, модели описаны в `shop/models.py`.

## ЛР5. Тестирование

Семь unit-тестов бизнес-логики используют моки и не обращаются к базе данных (`shop/tests/test_services.py`). Семнадцать integration-тестов проверяют API (`shop/tests/test_api.py`), ещё один тест проверяет конкурентную покупку на PostgreSQL (`shop/tests/test_concurrency.py`). Настройки тестов находятся в `config/test_settings.py`.

Проверяются обычные, граничные (заказ всего остатка) и ошибочные сценарии.

```bash
docker compose exec web python manage.py test --settings=config.test_settings

# с покрытием кода
docker compose exec web sh -c "COVERAGE_FILE=/tmp/.coverage coverage run --source=shop manage.py test --settings=config.test_settings && COVERAGE_FILE=/tmp/.coverage coverage report"
```

Предупреждения `WARNING` в выводе тестов ожидаемы: тесты намеренно вызывают ошибки.

## ЛР6. Аутентификация и база данных

Аутентификация построена на JWT: настройки `SIMPLE_JWT` и `REST_FRAMEWORK` в `config/settings.py`, маршруты `auth/*` в `shop/urls.py`. Регистрацию и проверку пароля выполняют `RegisterView`, `RegisterSerializer` и `UserService.register`, пароль сохраняется в виде хэша (`UserRepository.create`). Профиль пользователя это модель `Profile`, `ProfileView` и `UserService`. Операции с базой данных собраны в `shop/repositories.py`, пример параметризованного SQL-запроса находится в `ProductRepository.search`. Миграции схемы лежат в `shop/migrations/`.

Проверка:

```bash
curl -ik $API/me -H "Authorization: Bearer $TOKEN"
docker compose exec web python manage.py showmigrations shop
```

## ЛР7. Транзакции и оптимизация

Транзакции используются в `OrderService.create` и `OrderService.cancel`: заказ создаётся или отменяется целиком либо не меняется ничего. Пессимистичная блокировка `SELECT ... FOR UPDATE` реализована в `ProductRepository.lock` и `OrderRepository.lock`, оптимистичная блокировка по полю `version` в `ProductRepository.update`. Индексы объявлены в `Meta.indexes` в `shop/models.py` и добавляются миграцией `0002_indexes.py`. Проблема N+1 решена через `prefetch_related` в `OrderRepository.for_user`, это проверяет тест `test_no_n_plus_one`. Медленные запросы пишутся в лог функцией `log_slow_query` из `shop/middleware.py` (порог задаёт `SLOW_QUERY_MS`) и самой PostgreSQL (`log_min_duration_statement` в `docker-compose.yml`). Планы запросов выводит команда `explain`.

Проверка планов на большом объёме данных:

```bash
docker compose exec web python manage.py seed --count 20000
docker compose exec db psql -U shop -c 'ANALYZE'
docker compose exec web python manage.py explain
```

Команда выводит `EXPLAIN ANALYZE`. Использовать ли индекс, PostgreSQL решает по объёму и распределению данных.

## ЛР8. Nginx и безопасность

Nginx работает как reverse proxy (блок `location /api/` в `nginx/nginx.conf`) и раздаёт статические файлы (блоки `location /` и `location /static/`, страница `static/index.html`). HTTPS и перенаправление с HTTP настроены в `nginx/nginx.conf`, сертификат создаётся скриптом `nginx/gen_certs.sh`. От SQL-инъекций защищают ORM и параметры запроса в `ProductRepository.search`, это проверяет тест `test_sql_injection_is_just_text`. Права доступа проверяются в `ProductService._find_own` (изменение чужого товара даёт 403) и `OrderRepository.for_user` (чужой заказ даёт 404). CORS настраивается переменной `CORS_ALLOWED_ORIGINS` в `config/settings.py`. От XSS на странице защищает вывод данных через `textContent`.

Проверка:

```bash
curl -i http://localhost:8080/api/health                # 301 на HTTPS
curl -ik -X OPTIONS $API/products \
  -H 'Origin: http://localhost:3000' -H 'Access-Control-Request-Method: POST'
curl -k "$API/products?search=%27%20OR%201%3D1%20--"    # пустой результат
```

Сертификат и пароли в проекте учебные. Для настоящего сервера нужны сертификат удостоверяющего центра и собственные секреты.

## ЛР9. Интеграционные проверки и диагностика

Тесты в Docker выполняются на настоящей PostgreSQL, в отдельной тестовой базе, которую создаёт Django. Тестовое окружение описано в `config/test_settings.py`. Тестовые данные готовятся в методе `setUp` в `shop/tests/test_api.py` и командой `seed`. Класс `RequestIdMiddleware` в `shop/middleware.py` присваивает каждому запросу Request ID (Nginx передаёт его в заголовке `X-Request-ID`), и по нему можно найти в логах всё, что относится к запросу.

Проверка (идентификатор из заголовка `X-Request-ID` ответа ищется в логах):

```bash
curl -ik $API/products/999999
docker compose logs web | grep <значение X-Request-ID>
```

## ЛР10. Redis и фоновые задачи

Redis подключён в настройке `CACHES` и запускается сервисом `redis`. Паттерн cache-aside реализован в `ProductService.get` и `shop/cache.py`: кэш живёт 60 секунд и сбрасывается после изменения товара. Фоновая задача `send_order_email` в `shop/tasks.py` отправляет письмо о заказе через очередь RabbitMQ (`config/celery.py`, сервисы `rabbitmq` и `worker`). Задача ставится в очередь только после коммита транзакции (`notify_order_created` в `shop/container.py`). Идемпотентность обеспечивает поле `Order.email_sent_at`, это проверяет тест `test_email_is_sent_once`. Повторы при ошибке заданы параметрами `@shared_task`.

Письма не отправляются наружу, а печатаются в лог обработчика:

```bash
curl -ik $API/orders -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' -d '{"items":[{"product_id":1,"quantity":1}]}'
docker compose logs worker --tail 30

curl -sk $API/products/1
docker compose exec redis redis-cli --scan --pattern '*product*'
```

