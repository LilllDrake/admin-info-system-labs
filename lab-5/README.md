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

### Создание `conf/gitlab-nginx.conf` с HTTP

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

### Создание `conf/gitlab-nginx.conf` с HTTPS

Создаю каталог `conf/tls`,генерирую ключ с сертификатом и помещаю их в файлы `localhost.crt` и `localhost.key`: 

```bash
mkdir -p conf/tls
openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
  -keyout conf/tls/localhost.key \
  -out conf/tls/localhost.crt \
  -subj "/CN=localhost"
```

Монтирую каталог в контейнер `nginx` 

```yml
./conf/tls:/etc/nginx/tls:ro
```

Монтирую файл `conf/gitlab-nginx.conf` в контейнер как `/etc/nginx/conf.d/default.conf`. Сейчас у меня в файле `conf/gitlab-nginx.conf` только один блок `server` который настраивает `HTTP`. Добавляю строчки кода, теперь `nginx` отвечает кодом 301 и перенаправляет браузер на ту же страницу по `HTTPS`. 

Для HTTPS добавляю отдельный блок на порту 443 и указываю в нём пути к сертификату и ключу внутри контейнера nginx. Браузер подключается к nginx по HTTPS, а nginx передаёт запрос GitLab по HTTP на gitlab:8929 внутри сети Docker. Через заголовок X-Forwarded-Proto nginx сообщает GitLab, что браузер подключился по HTTPS.

```conf
server {
    listen 443 ssl;
    server_name localhost;

    ssl_certificate /etc/nginx/tls/localhost.crt;
    ssl_certificate_key /etc/nginx/tls/localhost.key;

    proxy_set_header Host localhost;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $remote_addr;
    proxy_set_header X-Forwarded-Proto https;
    proxy_set_header X-Forwarded-Port 443;
    proxy_set_header X-Forwarded-Ssl on;
```


Ограничиваю доступ к `/admin` по IP. Я разрешила доступ к админке только с адреса `127.0.0.1`, как его видит `nginx`. Для остальных адресов `nginx` возвращает `403`. Так я ограничила доступ к странице, где находятся настройки всей системы.

Затем я добавила ограничение на лимит отправки формы входа. `nginx` считать запросы `POST` к `/users/sign_in` для каждого IP. Я задала темп шесть запросов в минуту с возможностью пропустить до четырёх дополнительных запросов при коротком всплеске. При превышении лимита `nginx` отвечает `429 Too Many Requests`. Это будет ограничивать действия злоумышленников.

```
map $request_method $gitlab_login_key {
    POST    $binary_remote_addr;
    default "";
}

limit_req_zone $gitlab_login_key zone=gitlab_login:1m rate=6r/m;

    location ~ "^/admin([./;]|$)" {
        allow 127.0.0.1;
        deny all;
        proxy_pass http://gitlab:8929;
    }

    location ~ "^/users/sign_in([./;]|$)" {
        limit_req zone=gitlab_login burst=4 nodelay;
        limit_req_status 429;
        proxy_pass http://gitlab:8929;
    }
```

Проверяю, что `nginx` возвращает редирект 

```bash
curl -sSI 'http://localhost/users/sign_in?test=1'
HTTP/1.1 301 Moved Permanently
Server: nginx/1.30.9
Date: Mon, 14 Dec 2026 19:58:45 GMT
Content-Type: text/html
Content-Length: 169
Connection: keep-alive
Location: https://localhost/users/sign_in?test=1
```

Теперь отправляю `curl` чтобы проверить что работает `gitlab` по `https` и при отправке добавляю путь к сертификату

```bash
curl --cacert tls/localhost.crt -sSI 'https://localhost/users/sign_in?test=1'
HTTP/1.1 502 Bad Gateway
Server: nginx/1.30.9
Date: Mon, 14 Dec 2026 20:01:31 GMT
Content-Type: text/html
Content-Length: 157
Connection: keep-alive
```

уэээээ че за бэд гетвэй

Я начала копаться в логах, он там показал, что ему что-то не нравится в пароле, а потом еще и оказалось что у меня гитлаб в состоянии `exited`

Я сменила пароль админа для гитлаб и запустила сервис заново

```bash
curl --cacert tls/localhost.crt -sSI 'https://localhost/users/sign_in?test=1'
HTTP/1.1 200 OK
Server: nginx/1.30.9
Date: Mon, 14 Dec 2026 20:08:21 GMT
```

Теперь проверяю что могу зайти в гитлаб по `https://localhost`

![image19](images/image19.png)

Для проверки ограничения отправления запросов довожу `gitlab` своими попытками входа

![image20](images/image20.png)

Для проверки админки захожу на вм, кладу туда копию сертификата, добавляю в сервис нжинкс `- "192.168.1.103:8443:443"` на время и проверяю че скажет гитлаб

![image21](images/image21.png)

воооот на `/users/sign_in` получила `200 OK`, а на `/admin` получла `403 Forbidden`. Cтраница входа доступна с ВМ, а доступ к админке `nginx` ограничивает по `IP`

## Часть 3 — CI/CD: статические и динамические раннеры

Необходимо создать статический раннер в Docker Compose и, я решила, что буду создавать динамические задачи в Minikube. Прежду всего нужен какой то сервис, его я генерирую с помощью гптшки. 

```bash
ls
Dockerfile      app.py          test_app.py
```

Добавила файл `test_app.py`, который будет запускаться раннером. В нем находятся тесты для проверки приложения, они проверяют, что /health возвращает `200 OK` и `{"status": "ok"}`. Второй проверяет, что запрос к несуществующему пути `/unknown` возвращает `404 Not Found`.

Захожу в гитлаб `https://localhost` 

Пипец... почему то я не могла войти как единый пользователь, `kyecloak` показывал ошибку. Я зашла на сервис и у меня куда-то пропал риалм че за фигня

Пришлось создавать все по новой😭😭😭😭😭

После создания проверяю что все поднимается и работает:

```bash
docker compose up -d gitlab grafana
docker compose ps gitlab grafana
NAME               IMAGE                              COMMAND                  SERVICE    CREATED          STATUS                            PORTS
lab-5-gitlab-1     gitlab/gitlab-ee:19.6.0-ee.0       "/assets/init-contai…"   gitlab     8 seconds ago    Up 6 seconds (health: starting)   22/tcp, 80/tcp, 443/tcp
lab-5-grafana-1    grafana/grafana:13.2.1             "/run.sh"                grafana    8 seconds ago    Up 6 seconds                      127.0.0.1:3000->3000/tcp
lab-5-keycloak-1   quay.io/keycloak/keycloak:26.7.4   "/opt/keycloak/bin/k…"   keycloak   24 hours ago     Up 15 minutes                     127.0.0.1:8080->8080/tcp
lab-5-nginx-1      nginx:stable-alpine                "/docker-entrypoint.…"   nginx      15 minutes ago   Up 15 minutes                     127.0.0.1:80->80/tcp, 127.0.0.1:443->443/tcp
```

гспд

![image22](images/image22.png)

Буду пушить репу в гитлаб по HTTPS, для этого добавляю в гитлаб `access token` 

> Ошибка с которой я столкнулась
 В терминале после пуша я увидела ошибку HTTP 413, я заглянула в логи нжинкс и там увидела, что он отклонил запрос из-за размера. оказывается, что гит пытался отправить пакет на 9,87 мб, потому что у nginx действовал лимит только 1 мб. Поэтому я добавила client_max_body_size 32m в .conf в блок HTTPS, применила настройки и повторила отправку, и только после этого в GitLab появилась ветка main с файлами.

```bash
git -c credential.helper= -c credential.username=lildrake \
  -c http.sslCAInfo="$PWD/lab-5/conf/tls/localhost.crt" \
  subtree push --prefix=lab-5 https://localhost/lildrake/lab-5.git main
git push using:  https://localhost/lildrake/lab-5.git main
Enumerating objects: 47, done.
Counting objects: 100% (47/47), done.
Delta compression using up to 8 threads
Compressing objects: 100% (45/45), done.
Writing objects: 100% (47/47), 9.87 MiB | 15.17 MiB/s, done.
Total 47 (delta 9), reused 0 (delta 0), pack-reused 0 (from 0)
remote: Resolving deltas: 100% (9/9), done.
To https://localhost/lildrake/lab-5.git
```

🤭🤭🤭🤭🤭🤭🤭
![image23](images/image23.png)

### Распределение задач по раннерам

Для проверок сервиса я выбрала `Kubernetes executor` в `Minikube`. Задача `unit_tests` запускает тесты приложения, а `smoke_test` запускает
`app.py` отдельным процессом и проверяет HTTP-ответ на `/health`. У задач нет зависимости друг от друга, поэтому я поместила их в одну
стадию и назначила обеим тег `dynamic-k8s`. Ожидаю, что при двух доступных слотах `Kubernetes` создаст два пода и удалит их после работы.

Сборку и публикацию я назначила статическому Docker-раннеру с тегом `static-docker`. На каждый коммит нужна одна сборка после обеих проверок.
Постоянный раннер использует `Docker Desktop`, запускает контейнер задачи и публикует образ в `GitLab Container Registry`. Тег образа совпадает с SHA коммита, чтобы по нему можно было определить версию исходников. 

### Делаю GitLab доступным для раннеров

Необходимо сделать так, чтобы раннеры могли забрать задачу и скачать репозиторий. У каждого контейнера свой `localhost`, поэтому внутри сети я даю nginx имя `gitlab-ci.lab5-ci.svc.cluster.local`. Использую сеть `lab-5_default`, которую Docker Compose уже создал для этой лабораторной

В `docker-compose.yml` добавляю блок в сервис `nginx`:

```yml

    networks:
      default:
        aliases:
          - gitlab-ci.lab5-ci.svc.cluster.local
```

По алиасу `Docker` найдёт `nginx` в этой сети

В `conf/gitlab-nginx.conf` нахожу блок с `listen 443 ssl;` и заменяю в нём две строки:

```conf
    server_name localhost gitlab-ci.lab5-ci.svc.cluster.local;
    ssl_certificate /etc/nginx/tls/gitlab-ci.crt;
```

`server_name` добавляет второе имя к уже работающему HTTPS. В `ssl_certificate` указываю сертификат для обоих имён. Строка `ssl_certificate_key` по-прежнему указывает на `localhost.key`, потому что для подписи использую этот ключ.

создаю сертификат для двух имён

```bash
openssl req -new -x509 -sha256 -days 365 \
  -key conf/tls/localhost.key \
  -out conf/tls/gitlab-ci.crt \
  -subj '/CN=localhost' \
  -addext "subjectAltName=DNS:localhost,DNS:${LAB5_CI_HOST}" # имя для браузера и имя для CI
```

### Включение Container Registry

собранный образ должен храниться в самом `GitLab`. Добавляю строки:

```yml
        registry_external_url 'https://gitlab-ci.lab5-ci.svc.cluster.local:5050'
        registry_nginx['listen_https'] = false
        registry['token_realm'] = 'https://gitlab-ci.lab5-ci.svc.cluster.local'
```

- `registry_external_url` включает Registry и задаёт его адрес. Порт **5050** нужен для отправки Docker-образа. По этому адресу к Registry обратится задача сборки.

- `listen_https = false` задаёт HTTP между двумя контейнерами. HTTPS принимает внешний nginx, как уже сделано для GitLab на порту `443`.

- `token_realm` задаёт адрес GitLab, у которого Docker запросит токен для Registry. Этот запрос идёт на обычный HTTPS-порт `443`

В конец `conf/gitlab-nginx.conf` добавляю отдельный блок для Registry

```conf
server {
    listen 5050 ssl;
    server_name gitlab-ci.lab5-ci.svc.cluster.local;

    ssl_certificate /etc/nginx/tls/gitlab-ci.crt;
    ssl_certificate_key /etc/nginx/tls/localhost.key;

    client_max_body_size 0;

    location / {
        proxy_http_version 1.1;
        proxy_request_buffering off;
        proxy_set_header Host $http_host;
        proxy_set_header X-Forwarded-Proto https;
        proxy_pass http://gitlab:5050;
    }
}
```

`listen 5050 ssl` будет принимать запрос от задачи сборки. `proxy_pass` будет отправлять его на порт `5050` внутри контейнера `gitlab`. У этих контейнеров разные адреса, поэтому оба могут использовать один номер порта. `client_max_body_size 0` убирает лимит размера запроса на этом порту, чтобы nginx пропускал слои Docker-образа.`proxy_request_buffering off` позволяет передавать слои дальше по мере загрузки

запускаю сервисы

```bash
[+] up 4/4
 ✔ Container lab-5-grafana-1  Running                                                                                                                             0.0s
 ✔ Container lab-5-keycloak-1 Running                                                                                                                             0.0s
 ✔ Container lab-5-gitlab-1   Recreated                                                                                                                           1.5s
 ✔ Container lab-5-nginx-1    Recreated                                                                                                                           0.6s
lildrake@MacBook-Air-Evelina lab-5 % docker compose ps
NAME               IMAGE                              COMMAND                  SERVICE    CREATED          STATUS                             PORTS
lab-5-gitlab-1     gitlab/gitlab-ee:19.6.0-ee.0       "/assets/init-contai…"   gitlab     13 seconds ago   Up 11 seconds (health: starting)   22/tcp, 80/tcp, 443/tcp
lab-5-grafana-1    grafana/grafana:13.2.1             "/run.sh"                grafana    44 hours ago     Up About an hour                   127.0.0.1:3000->3000/tcp
lab-5-keycloak-1   quay.io/keycloak/keycloak:26.7.4   "/opt/keycloak/bin/k…"   keycloak   2 days ago       Up About an hour                   127.0.0.1:8080->8080/tcp
lab-5-nginx-1      nginx:stable-alpine                "/docker-entrypoint.…"   nginx      13 seconds ago   Up 11 seconds                      127.0.0.1:80->80/tcp, 127.0.0.1:443->443/tcp
lildrake@MacBook-Air-Evelina lab-5 % 
```

### Запуск статического раннера

Делаю так, чтобы один постоянный раннер забирал задачу сборки. В `docker-compose.yml` добавляю этот сервис

```yml
  gitlab-runner:
    image: gitlab/gitlab-runner:v19.6.0
    restart: unless-stopped
    volumes:
      - ./conf/tls/static-runner:/etc/gitlab-runner
      - ./conf/tls/gitlab-ci.crt:/ci/gitlab-ci.crt:ro
      - /var/run/docker.sock:/var/run/docker.sock
```

Использую версию раннера `19.6.0`, как у `GitLab`. `restart: unless-stopped` запускает контейнер снова при перезапуске `Docker`, первый том сохраняет настройки раннера, а второй передаёт ему сертификат `GitLab`. Через `Docker` `socket` раннер создаёт контейнеры задач

Создаю в `GitLab` раннер с тегом `static-docker` и копирую его токен, cоздаю папку `conf/tls/static-runner` для настроек раннера, kопирую сертификат `gitlab-ci.crt` в `registry-certs` под именем `ca.crt`, чтобы `Docker` доверял `Container Registry`.

Запускаю временный контейнер командой `docker compose run --rm` и регистрирую раннер по токену. Сертификат подключён к контейнеру через volumes, чтобы раннер мог проверить HTTPS-соединение с `GitLab`. После регистрации временный контейнер удаляется, а `config.toml` остаётся в папке `conf/tls/static-runner`

![image24](images/image24.png)

теперь запускаю постоянный контейнер, который будет забирать задачи

```bash
docker compose up -d gitlab-runner
[+] up 1/1
 ✔ Container lab-5-gitlab-runner-1 Created  
```

![image25](images/image25.png)

оппппаааааа

### Подключение раннера в Minikube

Делаю так, чтобы каждая проверка запускалась в своём поде, а обе проверки могли идти одновременно. Сначала запускаю `Minikube` в существующей сети Docker. В моей сети `172.18.0.2` уже занят Keycloak, поэтому задаю свободный адрес `172.18.0.20` через `--static-ip`.

```bash
minikube start -p lab5-ci --driver=docker --network=lab-5_default \
  --static-ip=172.18.0.20 --cpus=2 --memory=3000 --keep-context \
  --base-image=gcr.io/k8s-minikube/kicbase:v0.0.50
```

Проверяю узел

```bash
kubectl --context lab5-ci get nodes
NAME      STATUS   ROLES           AGE   VERSION
lab5-ci   Ready    control-plane   40s   v1.35.1
```

создаю namespace для раннера

```bash
kubectl --context lab5-ci create namespace lab5-ci
namespace/lab5-ci created
```

Теперь подам нужен маршрут до `nginx`. Для этого получаю его `IP` из `Docker` и создаю `Service` в `Kubernetes`

```yml
LAB5_NGINX_IP=$(docker inspect \
  -f '{{(index .NetworkSettings.Networks "lab-5_default").IPAddress}}' \
  "$(docker compose ps -q nginx)")

kubectl --context lab5-ci -n lab5-ci apply -f - <<YAML
apiVersion: v1
kind: Service
metadata:
  name: gitlab-ci
spec:
  ports:
    - name: https
      port: 443
---
apiVersion: discovery.k8s.io/v1
kind: EndpointSlice
metadata:
  name: gitlab-ci-nginx
  labels:
    kubernetes.io/service-name: gitlab-ci
addressType: IPv4
ports:
  - name: https
    port: 443
endpoints:
  - addresses: ["$LAB5_NGINX_IP"]
YAML
```

`EndpointSlice` говорит, на какой IP отправить запрос к сервису. Если Docker выдаст nginx новый IP после пересоздания контейнера, повторяю этот блок

В GitLab снова открываю `Create project runner`. Ставлю тег `dynamic-k8s`, пишу описание `lab-5 Kubernetes` и копирую новый токен. Создаю в `Minikube` два секрета - с токеном и с сертификатом `GitLab`.

![image26](images/image26.png)

Устанавливаю GitLab Runner через Helm. `concurrent: 2` даёт два слота для задач. `rbac.create: true` даёт менеджеру права создавать и удалять поды в namespace. `certsSecretName` и `runners.secret` указывают на два только что созданных секрета

```bash
helm upgrade --install lab5-k8s gitlab/gitlab-runner

gitlabUrl: https://gitlab-ci.lab5-ci.svc.cluster.local
certsSecretName: gitlab-cert
concurrent: 2
rbac:
  create: true
runners:
  secret: gitlab-runner-token
  config: |
    [[runners]]
      clone_url = "https://gitlab-ci.lab5-ci.svc.cluster.local"
      [runners.kubernetes]
        namespace = "lab5-ci"
        image = "python:3.13-slim"
```

![image27](images/image27.png)

### пайплайн

GitLab должен запустить две проверки параллельно, дождаться их успеха и собрать образ. В папке `lab-5` создаю `.gitlab-ci.yml`. `unit_tests` запускает уже написанные проверки `/health` и `/unknown`. `smoke_test` запускает `app.py` как отдельный процесс и проверяет, что приложение действительно слушает порт `8000`. У обеих задач стадия `test`, поэтому GitLab может запустить их одновременно. У сборки стадия `publish`, она ждёт обе проверки. `docker build … app/` использует существующий `app/Dockerfile`, а `CI_COMMIT_SHA` даёт каждому образу тег его коммита. Данные для входа в Registry передаёт GitLab через `CI_REGISTRY_USER` и `CI_REGISTRY_PASSWORD`.

```conf
stages:
  - test
  - publish

unit_tests:
  stage: test
  image: python:3.13-slim
  tags: [dynamic-k8s]
  script:
    - python -m unittest discover -s app -v

smoke_test:
  stage: test
  image: python:3.13-slim
  tags: [dynamic-k8s]
  script:
    - |
      python app/app.py &
      app_pid=$!
      trap 'kill "$app_pid" 2>/dev/null || true' EXIT
      python - <<'PY'
      import json
      import time
      from urllib.error import URLError
      from urllib.request import urlopen

      for attempt in range(10):
          try:
              with urlopen("http://127.0.0.1:8000/health", timeout=1) as response:
                  assert response.status == 200
                  assert json.load(response) == {"status": "ok"}
              print("GET /health: 200 OK")
              break
          except URLError:
              if attempt == 9:
                  raise
              time.sleep(1)
      PY

build_and_publish:
  stage: publish
  image: docker:27.5.1-cli
  tags: [static-docker]
  services:
    - docker:27.5.1-dind
  variables:
    DOCKER_HOST: unix:///runner/services/docker/docker.sock
  script:
    - printf '%s' "$CI_REGISTRY_PASSWORD" | docker login "$CI_REGISTRY" -u "$CI_REGISTRY_USER" --password-stdin
    - image_tag="$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA"
    - docker build -t "$image_tag" app/
    - docker push "$image_tag"
```

### Проверка результата

Запускаю наблюдение до отправки `kubectl --context lab5-ci -n lab5-ci get pods -w`

Пушу пайплайн в гитлаб... ииии он падает с ошибкой

```bash
ERROR: Job failed: prepare environment: waiting for pod running: pulling image "registry.gitlab.com/gitlab-org/gitlab-runner/gitlab-runner-helper:x86_64-v19.7.0" for container init-permissions: image pull failed: no matching manifest for linux/arm64/v8 in the manifest list entries. Check https://docs.gitlab.com/runner/shells/#shell-profile-loading for more information
```

>Тут раннер попытался скачать образ, а докер сказал что он ноу мэтчинг . Я проверила архитектуру миникуба и он показал арм64, поэтому я добавляю в настройках кубернетис кластера через хела строчку helper_image_autoset_arch_and_os = true, чтобы он конкретно выбирал образ под свою архитектуру

после этого делаю ретрай 

![image28](images/image28.png)

Проверяю, что в Container Registry появился образ с тегом

![image29](images/image29.png)

Чтобы проверить параллельность подов я открываю наблюдение с событиями и заново запускаю пайплайн

```bash
lildrake@MacBook-Air-Evelina lab-5 % kubectl --context lab5-ci -n lab5-ci get pods -w --output-watch-events
EVENT      NAME                                      READY   STATUS    RESTARTS       AGE
ADDED      lab5-k8s-gitlab-runner-86d8b5c89c-bn2kr   1/1     Running   5 (124m ago)   128m
ADDED      runner-bjrjexddu-project-1-concurrent-0-654bez1p   0/2     Pending   0              0s
MODIFIED   runner-bjrjexddu-project-1-concurrent-0-654bez1p   0/2     Pending   0              0s
MODIFIED   runner-bjrjexddu-project-1-concurrent-0-654bez1p   0/2     Init:0/1   0              0s
ADDED      runner-bjrjexddu-project-1-concurrent-1-9gkq9tcb   0/2     Pending    0              0s
MODIFIED   runner-bjrjexddu-project-1-concurrent-1-9gkq9tcb   0/2     Pending    0              0s
MODIFIED   runner-bjrjexddu-project-1-concurrent-1-9gkq9tcb   0/2     Init:0/1   0              0s
MODIFIED   runner-bjrjexddu-project-1-concurrent-0-654bez1p   0/2     PodInitializing   0              2s
MODIFIED   runner-bjrjexddu-project-1-concurrent-1-9gkq9tcb   0/2     PodInitializing   0              1s
MODIFIED   runner-bjrjexddu-project-1-concurrent-1-9gkq9tcb   2/2     Running           0              2s
MODIFIED   runner-bjrjexddu-project-1-concurrent-0-654bez1p   2/2     Running           0              3s
MODIFIED   runner-bjrjexddu-project-1-concurrent-1-9gkq9tcb   2/2     Terminating       0              6s
MODIFIED   runner-bjrjexddu-project-1-concurrent-1-9gkq9tcb   2/2     Terminating       0              6s
MODIFIED   runner-bjrjexddu-project-1-concurrent-0-654bez1p   2/2     Terminating       0              7s
MODIFIED   runner-bjrjexddu-project-1-concurrent-0-654bez1p   2/2     Terminating       0              7s
```

> ну это пипец я в этой части практически на каждом шагу сталкивалась с ошибками, из-за тупого гпт шла вообще не в ту сторону, в итоге еще сильнее себя закапывала... Люди заменят ии

## Часть 4 — Мониторинг

Возьму на мониторинг кейклок, так как он умеет отдавать метрики `prometheus.yml`, а также от него зависят `GitLab` и `Grafana`, сразу добавляю в `environment` кейклока `KC_METRICS_ENABLED: "true"`, он будет включать `/metrics` на служебном порту 9000.

Добавляю сервисы prometheus, `alertmanager` и `webhook`. Настройка такая же, как и у прошлых лаб, только теперь в качестве цели для сбора метрик указываю `keycloak:9000`. `Keycloak` умеет отдавать метрики в формате `Prometheus`. `Prometheus` собирает и хранит эти метрики, `Alertmanager` получает срабатывающие алерты, а webhook использую для проверки доставки уведомлений.

Добавляю файл `alert-rules.yml`, `alertmanager.yml`, `prometheus.yml`, 

Заполняю `alertmanager.yml`

```yml
route:
  receiver: local-webhook
  group_by:
    - alertname
  group_wait: 5s
  group_interval: 10s
  repeat_interval: 1m

receivers:
  - name: local-webhook
    webhook_configs:
      - url: http://webhook:8080/
        send_resolved: true
```

и `prometheus.yml`

```yml
global:
  scrape_interval: 10s
  evaluation_interval: 5s

rule_files:
  - /etc/prometheus/alert-rules.yml

alerting:
  alertmanagers:
    - static_configs:
        - targets:
            - alertmanager:9093

scrape_configs:
  - job_name: keycloak
    metrics_path: /metrics
    static_configs:
      - targets:
          - keycloak:9000
```

Запускаю сервисы
```bash
docker compose ps
NAME                    IMAGE                              COMMAND                  SERVICE         CREATED          STATUS                             PORTS
lab-5-alertmanager-1    prom/alertmanager:v0.33.1          "/bin/alertmanager -…"   alertmanager    30 seconds ago   Up 30 seconds                      127.0.0.1:9093->9093/tcp
lab-5-gitlab-1          gitlab/gitlab-ee:19.6.0-ee.0       "/assets/init-contai…"   gitlab          5 days ago       Up 30 seconds (health: starting)   22/tcp, 80/tcp, 443/tcp
lab-5-gitlab-runner-1   gitlab/gitlab-runner:v19.6.0       "/usr/bin/dumb-init …"   gitlab-runner   5 days ago       Up 2 minutes                       
lab-5-grafana-1         grafana/grafana:13.2.1             "/run.sh"                grafana         7 days ago       Up 30 seconds                      127.0.0.1:3000->3000/tcp
lab-5-keycloak-1        quay.io/keycloak/keycloak:26.7.4   "/opt/keycloak/bin/k…"   keycloak        31 seconds ago   Up 30 seconds                      127.0.0.1:8080->8080/tcp
lab-5-nginx-1           nginx:stable-alpine                "/docker-entrypoint.…"   nginx           5 days ago       Up 30 seconds                      127.0.0.1:80->80/tcp, 127.0.0.1:443->443/tcp
lab-5-prometheus-1      prom/prometheus:v3.13.2            "/bin/prometheus --c…"   prometheus      31 seconds ago   Up 30 seconds                      127.0.0.1:9090->9090/tcp
lab-5-webhook-1         mendhak/http-https-echo:31         "docker-entrypoint.s…"   webhook         31 seconds ago   Up 30 seconds                      8080/tcp, 8443/tcp
```

Проверяю, что `Prometheus` может подключиться к `Keycloak` и получить его метрики. Для этого перехожу в `Targets` и смотрю состояние `keycloak:9000`

![image30](images/image30.png)

### Выбор метрик

Перехожу в документацию `Keycloak`, там есть раздел по метрикам и их описание, а также там был раздел `Monitoring performance with Service Level Indicators`, который помог определить, какие показатели важны для мониторинга. 

Ну беру самую базовую метрику, это доступность `Keycloak`, которую создает сам `Prometheus`.

Условие для алерта - значение равно 0 в течение минуты. Если выбрать < 1 минуты, то алерт может сработать, когда `Keycloak` будет просто перезапускаться, поэтому это минимальное (мне кажется) время для проверки доступности

```
up{job="keycloak"}
```

Вторую метрику я решила взять - это количество серверных ошибок, мне показалось, что это важно, потому что если пользователь будет отправлять запросы, но при этом они будут возвращать ошибки при их обработке, то надо с этим чета делать

Условие алерта - три и более серверные ошибки за пять минут. Одна ошибка например может быть случайной, но если произошло три ошибки за короткий промежуток, то это повод проверить сервис

В документации метрика записана как `http_server_requests_seconds_count`, изменяю ее на: 

```
sum(increase(http_server_requests_seconds_count{job="keycloak",status=~"5.."}[5m])) or vector(0)
``` 

Третья метрика - среднее время обработки запросов, я беру его, так как если сервер например перегружен, то пользователи будут долго ждать входа

Условие алерта - среднее время обработки выше 0,5 секунды в течение двух минут при наличии трафика. Условие проверяю в течение двух минут, чтобы заметить устойчивое повышение средней задержки. Дополнительно требую, чтобы за последние пять минут было обработано хотя бы пять запросов, а это даёт небольшую выборку для оценки производительности

```
sum(rate(http_server_requests_seconds_sum{job="keycloak"}[5m]))
/
sum(rate(http_server_requests_seconds_count{job="keycloak"}[5m]))
```

Теперь перехожу в `Grafana`, создаю дашборд, красиво его настраиваю и передаю метрики. 

> вот блен у меня в графане роль viewer... добавляю в docker-compose переменную, которая делает меня админом
> GF_AUTH_GENERIC_OAUTH_ROLE_ATTRIBUTE_PATH: "preferred_username == 'lildrake' && 'Admin' || 'Viewer'", графана будет проверять
> кто заходит, и назначать моему пользователю роль админа. перезапускаю сервис

![image31](images/image31.png)

Теперь иду настраивать алерты в `alert-rules.yml`

```yml
groups:
  - name: keycloak
    rules:
      - alert: KeycloakUnavailable
        expr: up{job="keycloak"} == 0
        for: 1m

      - alert: KeycloakServerErrors
        expr: sum(increase(http_server_requests_seconds_count{job="keycloak",status=~"5.."}[5m])) >= 3

      - alert: KeycloakSlowResponses
        expr: |
          (
            sum(rate(http_server_requests_seconds_sum{job="keycloak"}[5m]))
            /
            sum(rate(http_server_requests_seconds_count{job="keycloak"}[5m]))
          ) > 0.5
          and
          sum(increase(http_server_requests_seconds_count{job="keycloak"}[5m])) >= 5
        for: 2m
```

Проверяю работу алерта

```bash
docker compose stop keycloak
```

![image32](images/image32.png)


_________
## Вывод

Реально чет тяжко мне было при выполнении этой лабы. Начало с созданием сервисов и nginx, а также конец с мониторингом еще нормально было, но вот этап с пайплайном меня выбил. 

Мне сейчас прям нравится разбираться и читать документации, так как появляется полное представление о сервисе. Сразу становится ясно, что ему нужно, какие у него переменные, настройки, как он работает внутри. Юзать постоянно гптху скучно - сразу готовые ответы, в результате чего ты так и остаешься на этапе "а с чего начать писать докер композ?". Раньше я вообще ничего не понимала, с чего начать писать сервис, что мне делать, а сейчас мне оч нрав, что у меня знания начинают прям наслаиваться друг на друга, в плане того, что если не лезть в документацию а просто почитать описание какого-то нового сервиса, сразу понимаешь или догадываешься, что ему будет нужно. 

Даж несмотря на то, что было тяжко, я все равно словила какой-то вайбик во время выполнения работы, мне особенно понравилось тыкаться и работать в гитлабе. Все равно конечно какие-то пробелы в понимании есть, но теперь у меня новый гештальт - полностью изучить гитлаб и научиться самостоятельно писать пайплайны. Не знаю мне просто почему-то нравится то, как выглядят пайплайны и слово оч смешное.. пайплайн.. ахрхапрх 






