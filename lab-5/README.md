# Лаба 6 — Внутренний GitLab команды: единый вход, nginx-рубеж и раннеры
## Часть 1 — Единый вход в GitLab и Grafana (Keycloak)
### Keycloak - создание сервиса
Начинаю с `docker-compose.yml`, беру образ для сервиса `Keycloak`:
```bash
quay.io/keycloak/keycloak:26.7.4
```
чтобы узнать, какой порт использовать и как настраивать `Keycloak` в браузере вбиваю `keycloak:26.7.4`. В ходе поиска нашла прикольный сайт-гид, котрорый рассказывает все про `Keycloak` https://www.keycloak.org/guides

Устанавливаю порт 
```yml
ports:
  - 127.0.0.1:8080:8080
```

Создаю конфигурационный файл, в котором будет полное доменное имя, по которому будет доступен `Keycloak`
```bash
conf/keycloak.conf
```
Через bind-mount подключаю файл в контейнер. Файл `keycloak.conf` хранится в контейере по следующему пути: 

```yml
- ./conf/keycloak.conf:/opt/keycloak/conf/keycloak.conf:ro
```

По умолчанию Keycloak требует настройки параметра hostname. В Keycloak ходят браузер и другие сервисы. Адрес должен быть одинаковым для всех `http://keycloak:8080`.

В `keycloak.conf` задаю `hostname=http://keycloak:8080`. Имя `keycloak` знают только контейнеры, а Мак нет. Поэтому добавляю в `/etc/hosts` строку `127.0.0.1 keycloak`.

В `Dockerfile` приложения указан скрипт запуска `Keycloak`

```yml
ENTRYPOINT ["/opt/keycloak/bin/kc.sh"]
```

Чтобы он работал необходимо добавить `command` в `docker-compose.yml`, это подкоманда, которая будет говорить, что нужно делать приложению. В документации указано, что есть два режима - разработка и продакшен, которые отличаются своими возможностями. Использую команду `start-dev` для разработки

>start-dev — режим для разработки: работает по http, хранит данные во встроенной базе H2 (файлы в /opt/keycloak/data), проверки мягкие.  <dt/>
start — боевой режим: требует https, обязательный hostname и нормальную внешнюю базу, например PostgreSQL. Без этого просто не запустится.
>

Также добавляю именованный том, чтобы данные при перезапуске сервиса `Keycloak` не пропали:

```yml
volumes:
  - keycloak_data:/opt/keycloak/data
```

Добавляю переменные окружения для входа в `Keycloak` администратору. Создаю файл .env, в котором будут записаны логин и парль, а в `docker-compose.yml` запсисываю их как переменные. 

```yml
      KC_BOOTSTRAP_ADMIN_USERNAME: ${KC_BOOTSTRAP_ADMIN_USERNAME}
      KC_BOOTSTRAP_ADMIN_PASSWORD: ${KC_BOOTSTRAP_ADMIN_PASSWORD}
```

Полученный сервис:

![image1](images/image1.png)

________
### GitLab - создание сервиса
Чтобы понять работу сервиса, какой порт использовать, какие переменные, какая файловая система, я также перехожу в документацию https://docs.gitlab.com/user/ для `GitLab` 

Перехожу в Docker.Hub и беру образ `gitlab/gitlab-ee:19.6.0-ee.0`

Внутри образа GitLab это набор программ (nginx, Puma, Sidekiq, PostgreSQL, Redis, Gitaly),
которыми управляет один конфиг `gitlab.rb`. Поэтому GitLab долго стартует (3–5 минут) и требует 4 ГБ RAM.

Строки `gitlab.rb` передаю через переменную `GITLAB_OMNIBUS_CONFIG`. `external_url` адрес, по которому открывается GitLab. Он сообщает самому GitLab, как его видят снаружи. Это нужно потому, что GitLab сам создаёт ссылки на себя и отдаёт их другим. Плюс по external_url GitLab решает, на каком порту внутри контейнера запустить nginx. `initial_root_password` пароль администратора `root`, берётся из `.env`

Увеличиваю общую память контейнера до 256 МБ (по умолчанию 64 МБ), её использует встроенный мониторинг GitLab,
без этого в логах появляются ошибки.

Использую именованные тома вместо папок на хосте, как в документации, GitLab при старте меняет владельцев своих файлов,
и на маке с bind mount возникают ошибки прав доступа и падает скорость.

Полученный сервис `GitLab`:

![image5](images/image5.png)
__________
### Grafana - создание сервиса
Создаю третий сервис - `Grafana`

![image6](images/image6.png)

______

### Запуск сервисов `Grafana`, `Keycloak`, `GitLab`

Запускаю сервисы: 

![image7](images/image7.png)

Почему-то `GitLab` в состоянии `Exited`. Залезаю в логи, чтобы посмотреть почему он не запускается:

```bash
gitlab-1  | ================================================================================
gitlab-1  | Recipe Compile Error in /opt/gitlab/embedded/cookbooks/cache/cookbooks/gitlab-base/recipes/default.rb
gitlab-1  | ================================================================================
gitlab-1  | 
gitlab-1  | RuntimeError
gitlab-1  | ------------
gitlab-1  | initial_root_password: Length is too short, minimum is 8 characters
```

Ошибка связана с тем, что пароль для администратора `GitLab` меньше 8 символов. Изменяю пароль в файле `.env` и перезапускаю сервис:

![image8](images/image8.png)

Теперь все гуд
_________
### Настройка `Keycloak`

Открываю `Keycloak` по адресу `http://localhost:8080` для создания realm, тестового пользователя, клиентов `GitLab` и `Grafana`.

1. Страница входа

![image2](images/image2.png)

2. Главная страница

![image3](images/image3.png)

3. Создание `realm` 

![image9](images/image9.png)

4. Создание тестового пользователя

![image10](images/image10.png)

Перехожу в `Credentials` и создаю пароль.

5. Создание клиентов

Для пользователя `Gitlab` заплоняю ID, включаю аутентификацию, оставляю Standart Flow для одноразового кода. Заполняю root и home URL, а также Valid redirect URIs, это адрес, куда `Keycloak` будет отправлять одноразовый код (готовый маршрут GitLab для провайдера openid_connect).

Создаю две переменные в `.env`: `GITLAB_OIDC_CLIENT_ID`, `GITLAB_OIDC_CLIENT_SECRET` (сгенерированный). Передаю их в docker-compose

>Когда нажимаешь "Войти через Keycloak", `GitLab` указывает `client_id`, чтобы `Keycloak` понял, для какого приложения начинается вход. Позже, когда сервер `GitLab` обменивает одноразовый код на токены, он использует ещё и `client_secret`, чтобы подтвердить, что запрос действительно от зарегистрированного клиента `gitlab`.
>

Точно также создаю клиента `Grafana`. Добавляю переменные в `.env`: `GRAFANA_OIDC_CLIENT_ID`, `GRAFANA_OIDC_CLIENT_SECRET`. Передаю их в docker-compose.

Найстрока со стороны Keycloak готова, теперь нужно настроить вход со стороны сервисов.

![image11](images/image11.png)

6. Настройка входа со стороны `Grafana` и `Gitlab`

Добавляю переменные в сервис `Grafana`:

```yml
environment:
  GF_SERVER_ROOT_URL: "http://localhost:3000/"
  GF_AUTH_GENERIC_OAUTH_ENABLED: "true"
  GF_AUTH_GENERIC_OAUTH_NAME: "Keycloak"
  GF_AUTH_GENERIC_OAUTH_ALLOW_SIGN_UP: "true"
  GF_AUTH_GENERIC_OAUTH_CLIENT_ID: "${GRAFANA_OIDC_CLIENT_ID}"
  GF_AUTH_GENERIC_OAUTH_CLIENT_SECRET: "${GRAFANA_OIDC_CLIENT_SECRET}"
  GF_AUTH_GENERIC_OAUTH_SCOPES: "openid profile email"
  GF_AUTH_GENERIC_OAUTH_AUTH_URL: "http://localhost:8080/realms/devops/protocol/openid-connect/auth"
  GF_AUTH_GENERIC_OAUTH_TOKEN_URL: "http://keycloak:8080/realms/devops/protocol/openid-connect/token"
  GF_AUTH_GENERIC_OAUTH_API_URL: "http://keycloak:8080/realms/devops/protocol/openid-connect/userinfo"
```

`GF_AUTH_GENERIC_OAUTH_ENABLED`, `GF_AUTH_GENERIC_OAUTH_CLIENT_ID`, `GF_AUTH_GENERIC_OAUTH_CLIENT_SECRET` - включают вход и задают данные клиента `Grafana`. 

`GF_AUTH_GENERIC_OAUTH_AUTH_URL`, `GF_AUTH_GENERIC_OAUTH_TOKEN_URL` - первый открывает страницу входа в браузере, по второму сервер `Grafana` обменивает код на токены.

`GF_AUTH_GENERIC_OAUTH_SCOPES` - 	`openid` запрашивает OIDC-вход, профиль и почту. `Grafana` нужна почта пользователя для входа через Generic OAuth.

`GF_SERVER_ROOT_URL` - Задаёт адрес самой `Grafana`. Из него `Grafana` формирует `callback` http://localhost:3000/login/generic_oauth

`GF_AUTH_GENERIC_OAUTH_API_URL` - Даёт `Grafana` возможность запросить профиль через `UserInfo`

`GF_AUTH_GENERIC_OAUTH_ALLOW_SIGN_UP` - Позволяет `Grafana` создать локальную запись пользователя при первом входе

`GF_AUTH_GENERIC_OAUTH_NAME` - 	Задаёт название провайдера на кнопке входа (необязательно)

Если `Grafana` читает настройки приложения напрямую, то у `Gitlab` по другому. У него есть конфигурационный файл `/etc/gitlab/gitlab.rb` , который находится внутри контейнера, он позволяет передать те же самые настройки одним нмогострочным блоком через `GITLAB_OMNIBUS_CONFIG`, внутри блока используется синтаксис `Ruby`. 

В файл `.env` добавляю переменную `GITLAB_OIDC_ISSUER`, чтобы `Gitlab` знал, какому realm в Keycloak доверять и где искать его настройки входа. Полученный `environment`:

```yml
    environment:
      # Эти три значения Compose берёт из .env и передаёт контейнеру GitLab.
      # :? означает, что Compose выдаст указанную ошибку, если значение пустое или отсутствует.
      GITLAB_OIDC_CLIENT_ID: "${GITLAB_OIDC_CLIENT_ID:?Set GitLab OIDC client ID}"
      GITLAB_OIDC_CLIENT_SECRET: "${GITLAB_OIDC_CLIENT_SECRET:?Set GitLab OIDC client secret}"
      GITLAB_OIDC_ISSUER: "${GITLAB_OIDC_ISSUER:?Set Keycloak issuer URL}"

      # | передаёт весь блок ниже как одну многострочную переменную.
      # Внутри блока настройки GitLab записаны на Ruby.
      GITLAB_OMNIBUS_CONFIG: |
        # Адрес самого GitLab, который ты открываешь в браузере.
        external_url 'http://localhost:8929'

        # Начальный пароль встроенного администратора root в GitLab.
        gitlab_rails['initial_root_password'] = '${GITLAB_ROOT_PASSWORD}'

        # Включает OmniAuth — механизм входа через внешних провайдеров.
        gitlab_rails['omniauth_enabled'] = true

        # Разрешает создать локальную учётную запись при первом входе через OIDC.
        gitlab_rails['omniauth_allow_single_sign_on'] = ['openid_connect']

        # Для лабы пользователь сможет войти без ручного одобрения админом GitLab.
        gitlab_rails['omniauth_block_auto_created_users'] = false

        # Список внешних провайдеров входа. Здесь у нас один — Keycloak через OIDC.
        gitlab_rails['omniauth_providers'] = [
          {
            name: 'openid_connect', # Какой провайдер GitLab должен подключить.
            label: 'Keycloak',     # Название на кнопке входа.
            args: {                # Настройки этого провайдера.
              name: 'openid_connect', # Имя OIDC-стратегии в OmniAuth.

              # openid запрашивает ID-токен, profile и email — данные профиля.
              scope: ['openid', 'profile', 'email'],

              # После входа браузер вернётся в GitLab с одноразовым кодом.
              response_type: 'code',

              # Адрес realm, которому GitLab доверяет как издателю токенов.
              issuer: ENV.fetch('GITLAB_OIDC_ISSUER'),

              discovery: false,
              client_auth_method: 'query',
              pkce: true,
              client_options: {
                identifier: ENV.fetch('GITLAB_OIDC_CLIENT_ID'),
                secret: ENV.fetch('GITLAB_OIDC_CLIENT_SECRET'),
                redirect_uri: 'http://localhost:8929/users/auth/openid_connect/callback',
                scheme: 'http',
                authorization_endpoint: 'http://keycloak:8080/realms/devops/protocol/openid-connect/auth',
                token_endpoint: 'http://keycloak:8080/realms/devops/protocol/openid-connect/token',
                userinfo_endpoint: 'http://keycloak:8080/realms/devops/protocol/openid-connect/userinfo',
                jwks_uri: 'http://keycloak:8080/realms/devops/protocol/openid-connect/certs'
              }
            }
          }
        ]
```



______________
### Как происходит вход на Keycloak с сервисов

**Этап 1**. Вход через `Keycloak`, приложение отправляет браузер на страницу входа `Keycloak`. Бразуер открывает AUTH_URL, в запросе идут `client_id` - какое приложение начало вход, `redirect_id` - куда вернуть браузер, `scope` - какие данные запрашивает приложние (например email). 

**Этап 2**. Пользователь вводит данные на странице `Keycloak`, он же и проверяет пароль.

**Этап 3**. Браузер возвращается на `callback`, `Keycloak` перенаправляет браузер обратно на `Gitlab`. Он открывает адрес `redirect_id` с параметром `code=.....` (одноразовый код). Сам `Keycloak` разрешает возврат по адресу `Valid redirect URIs`, который я добавила клиенту. 

**Этап 4**. Приложение обменивает одноразовый код на токены в `Keycloak`. Сервис отправляет код на `TOKEN_URL`, которое содержит `client_id` и `client_secret`. `Keycloak` проверяет клиента и код, затем возвращает приложению `ID token`, `access token` и, если выдаётся, `refresh token`.

**Этап 5**. Приложение определяет, кто вошел, оно обрабатывает токены. `ID token` содержит подтверждение входа и идентификатор пользователя.

**Этап 6**. Приложение открывает сессию
__________________

### Вход в сервисы через единого пользователя

Перезапускаю сервисы и вхожу в `GitLab` и `Grafana` через единого пользователя.

Открываю `Grafana` по адресу `http://localhost:3000/login`

![image12](images/image12.png)

>При нажатии на кнопку войти по `Keycloak`, браузер перенаправлял меня на адрес localhost:8080, затем я записывала свой логин и пароль для тестового пользователя, нажимала "войти" после чего у меня вылезала ошибка. Я не понимала проблему, поэтому обратилась к гпт, изменила пароль, но войти не получалось. А потом гпт мне сказал, что при нажатии на войти он меня перенаправлял на keycloak:8080. Для браузера keycloak и localhost два разных адреса, даже если они ведут на один порт. На первом шаге браузер получил cookie от localhost, на втором он отправил форму на keycloak без этой cookie, потому что в адресе было другое имя хоста. Запрос до Keycloak дошёл, но Keycloak не смог связать его с начатой попыткой входа. Поэтому чтобы все заработало, надо было изменить настройку Frontend URL в realm на localhost:8080, она подставляет этот адрес в ссылки и формы для браузера. Для открытия формы и ее отправки нужно использовать один и тот же адрес
>

Указываю свой логин и пароль. 

![image13](images/image13.png)

Теперь вхожу в гитлаб по адресу `http://localhost:8929`

![image15](images/image15.png)

![image17](images/image17.png)
__________
## Часть 2 — nginx как рубеж перед GitLab
### Создание сервиса nginx в docker-compose.yml

Добавляю в `docker-compose.yml` сервис `nginx`. Хочу сначала проверить, что страница GitLab открывается через прокси по HTTP.

```yaml
  nginx:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8081:80"
    volumes:
      - ./conf/gitlab-nginx.conf:/etc/nginx/conf.d/default.conf:ro
```

Для проверки открываю порт `8081` на Маке. Запрос с него попадёт на порт `80` в контейнере `nginx`. Через bind-mount подключаю конфиг

Создаю файл `conf/gitlab-nginx.conf` и записываю в него, куда nginx должен отправлять запросы.

```nginx
server {
    listen 80;

    location / {
        proxy_pass http://gitlab:8929;
        proxy_set_header Host localhost:8929;
    }
}
```

`listen 80` задаёт порт внутри контейнера. `proxy_pass` отправляет запрос в `gitlab:8929`. Имя `gitlab` берётся из Compose, по нему nginx находит контейнер в общей сети. В заголовке `Host` передаю `localhost:8929`


### Проверка доступа к GitLab через nginx

Запускаю `nginx`

```bash
docker compose up -d --no-deps nginx
lab-5-nginx-1      nginx:stable-alpine                "/docker-entrypoint.…"   nginx      13 seconds ago   Up 12 seconds             127.0.0.1:8081->80/tcp
```

Проверяю страницу входа GitLab через порт nginx

![image18](images/image18.png)


### TLS-терминация на nginx

Перехожу на `https://localhost`. Создаю самоподписанный сертификат для `localhost` и сохраняю его вместе с ключом в `conf/tls`.

```bash
mkdir -p conf/tls
openssl req -x509 -newkey rsa:2048 -sha256 -nodes -days 365 \
  -subj '/CN=localhost' -addext 'subjectAltName=DNS:localhost' \
  -keyout conf/tls/localhost.key -out conf/tls/localhost.crt
```

В `docker-compose.yml` открываю порты `80` и `443` у внешнего `nginx` и подключаю `conf/tls`. Убираю публикацию порта `8929` у GitLab, чтобы с Мака запросы шли через прокси

```yaml
  nginx:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:80:80"
      - "127.0.0.1:443:443"
    volumes:
      - ./conf/gitlab-nginx.conf:/etc/nginx/conf.d/default.conf:ro
      - ./conf/tls:/etc/nginx/tls:ro
```

В `conf/gitlab-nginx.conf` делаю редирект на HTTPS и подключаю сертификат. nginx принимает HTTPS на `443`, а внутри сети Compose отправляет запрос в GitLab по HTTP на `gitlab:8929`.

```nginx
server {
    listen 80;
    server_name localhost;
    return 301 https://localhost$request_uri;
}
```

В `GITLAB_OMNIBUS_CONFIG` меняю внешний адрес GitLab и оставляю его внутренний nginx на HTTP.

```ruby
external_url 'https://localhost'
letsencrypt['enable'] = false
gitlab_rails['nginx']['listen_port'] = 8929
gitlab_rails['nginx']['listen_https'] = false
```

В настройках `client_options` меняю `redirect_uri`. В Keycloak открываю `devops Clients gitlab`, ставлю `https://localhost` в `Root URL` и `Home URL`, а в `Valid redirect URIs` записываю новый адрес возврата

```
https://localhost/users/auth/openid_connect/callback
```

### Правила доступа

В `conf/gitlab-nginx.conf` закрываю `/admin` для запросов снаружи контейнера nginx. Пускаю только с `127.0.0.1` внутри самого nginx. Так панель управления GitLab доступна только с разрешённого адреса, и обычные пользователи через прокси до неё не доходят.

```nginx
location ~ "^/admin([./;]|$)" {
    allow 127.0.0.1;
    deny all;
    proxy_pass http://gitlab:8929;
}
```

На `POST /users/sign_in` ставлю лимит по IP: `6r/m` и `burst=4`. Хочу ограничить частые попытки ввода пароля. Страницу входа можно открывать как обычно. При превышении лимита nginx возвращает `429`.

```nginx
map $request_method $gitlab_login_key {
    POST    $binary_remote_addr;
    default "";
}

limit_req_zone $gitlab_login_key zone=gitlab_login:1m rate=6r/m;
```

### Проверка HTTPS и ограничений

Применяю настройки и проверяю страницу входа. Для HTTPS передаю свой сертификат через `--cacert`.

```bash
docker compose up -d --no-deps gitlab nginx
curl -sSI http://localhost/users/sign_in
curl --cacert conf/tls/localhost.crt -sSI https://localhost/users/sign_in
```

Проверяю, что по HTTP получаю `301` на HTTPS, а по HTTPS страница входа отвечает `200`

![image19](images/image19.png)

Проверяю `/admin` с Мака и из контейнера nginx. С Мака nginx возвращает `403`. Из контейнера запрос проходит до GitLab. Без входа администратором сам GitLab отвечает `404`. Сверяю с ответом на прямой запрос к GitLab из контейнера.

```bash
curl --cacert conf/tls/localhost.crt -sSI https://localhost/admin
docker compose exec -T nginx curl --cacert /etc/nginx/tls/localhost.crt \
  --resolve localhost:443:127.0.0.1 -sSI https://localhost/admin
docker compose exec -T nginx curl -sSI -H 'Host: localhost' \
  -H 'X-Forwarded-Proto: https' http://gitlab:8929/admin
```

![image20](images/image20.png)

Посылаю восемь пустых `POST` на страницу входа. Первые пять доходят до GitLab и получают `400`. С шестого nginx отвечает `429`, а обычный `GET` страницы входа по-прежнему даёт `200`.

```bash
for i in {1..8}; do
  curl --cacert conf/tls/localhost.crt -sS -o /dev/null \
    -w "Запрос $i: %{http_code}\n" -d '' https://localhost/users/sign_in
done
curl --cacert conf/tls/localhost.crt -sSI https://localhost/users/sign_in
```

![image21](images/image21.png)
