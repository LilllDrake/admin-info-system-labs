# Лаба 5 — Развернуть ELK и потрогать Эластик руками
## Часть 1 — Развернуть ELK локально
Я начала читать документацию https://www.elastic.co/docs/deploy-manage/deploy/self-managed/local-development-installation-quickstart, а также https://github.com/elastic/start-local и там сразу нашла блок по локальной разработке Elasticsearch. Запускаю `start-local` скрипт 

```bash
curl -fsSL https://elastic.co/start-local | sh
```

![img1](images/image1.png)

Перехожу в `docker-compose.yml` и меня тут сразу привлекли переменные
________
### Разбор переменных сервиса elasticsearch
____________
![img2](images/image2.png)

`discovery.type=single-node` просто одиночная нода, такая нода всегда является мастером, чтобы убедиться в этом перехожу по адресу `http://localhost:5601`, открываю dev tools и ввожу запрос 

![img3](images/image3.png)

`*` подтверждает, что это мастер нода.

Далее идут переменные безопасности:

```yml
      - ELASTIC_PASSWORD=${ES_LOCAL_PASSWORD}
      - xpack.security.enabled=true
      - xpack.security.http.ssl.enabled=false
```

Пароль пользователя, влкючение логина и пароля, выключение https. 

Елси отправить `curl` на адрес ElasricSearch, то придет error, так как не указаны логин и пароль, а если отправить `curl` с заданием логина и пароля, то все пройдет

```bash
elastic-start-local % curl "http://localhost:9200" 
{"error":{"root_cause":[{"type":"security_exception","reason":"missing authentication credentials for REST request [/]","header":{"WWW-Authenticate":["Basic realm=\"security\", charset=\"UTF-8\"","ApiKey"]}}],"type":"security_exception","reason":"missing authentication credentials for REST request [/]","header":{"WWW-Authenticate":["Basic realm=\"security\", charset=\"UTF-8\"","ApiKey"]}},"status":401}%  
```

```bash
curl -u elastic:****** http://localhost:9200

{
  "name" : "36476229c6cf",
  "cluster_name" : "docker-cluster",
  "cluster_uuid" : "dX5Nv5LwRA62nd9iaetigA",
  "version" : {
    "number" : "9.5.6",
    "build_flavor" : "default",
    "build_type" : "docker",
    "build_hash" : "fd1e8011342a0988e432b999cea4bf884ca120ed",
    "build_date" : "2026-10-28T22:37:54.387301573Z",
    "build_snapshot" : false,
    "lucene_version" : "10.5.2",
    "minimum_wire_compatibility_version" : "8.19.0",
    "minimum_index_compatibility_version" : "8.0.0"
  },
  "tagline" : "You Know, for Search"
}
```

Лицензия и машинное обучение

```yml
- xpack.license.self_generated.type=trial
- xpack.ml.use_auto_machine_memory_percent=true
```

`trial` - все платные функции, бесплатное использование на 30 дней.
Вторая переменная - использование машинного обучения, которое доступно благодаря лицензии

![img4](images/image4.png)

Следующие переменные - память

```yml
      - ES_JAVA_OPTS=${ES_LOCAL_JAVA_OPTS}
      - "_JAVA_OPTIONS=-XX:UseSVE=0"
```

1 - размер heap (не больше 50% памяти, доступной контенйеру)
2 - -XX: — продвинутые флаги JVM, запретить использование векторных инструкций SVE 

Сколько heap получил ES:

![img5](images/image5.png)

ES взял при старте 128 мб, максимально для heap 2 гб, отдельная память для сети и чтения файлов это 2/1 гб

```yml
ES_LOCAL_JAVA_OPTS="-Xms128m -Xmx2g"
```

Следующие переменные - диск

```yml
      - cluster.routing.allocation.disk.watermark.low=${ES_LOCAL_DISK_SPACE_REQUIRED}
      - cluster.routing.allocation.disk.watermark.high=${ES_LOCAL_DISK_SPACE_REQUIRED}
      - cluster.routing.allocation.disk.watermark.flood_stage=${ES_LOCAL_DISK_SPACE_REQUIRED}
```

Это как раз три порога заполнения диска - low, high, flood_stage. Все три одинаковые, вместо лестницы 85, 90, 95, если будет не хватать места для индексов, они будут сразу переходить в состояние read-only. Так написано, так как у нас всего один узел и шарды увозить будет некуда. 

__________

Я в первый раз сталкиваюсь в `docker-compose.yml` со следующими парамерами:

```yml
    ulimits:
      memlock:
        soft: -1
        hard: -1
```
> ulimit (user limits) — ограничения, которые Linux накладывает на каждый процесс: сколько файлов он может открыть одновременно, сколько создать потоков, сколько памяти закрепить. Это защита: один «жадный» процесс не должен съесть ресурсы всей системы.
swap для ES - катастрофа, медленная загрузка
>
>memlock (memory lock) — «закрепить память»: процесс говорит системе «вот эту память никогда не выгружай на диск». Но по умолчанию Linux разрешает закреплять совсем немного. Чтобы ES мог закрепить весь heap, лимит нужно снять, и именно это делают твои строки.
>
>soft (мягкий) — текущий лимит, который действует сейчас. Процесс может сам поднять его, но не выше жёсткого; 
>hard (жёсткий) — потолок. Выше него процесс подняться не может; 
>-1 — «без ограничений» (unlimited).

__________
Также там есть сервис `kibana_settings`, который будет передавать пароль сервису  Kibana,  пользователю `kibana_system`. Чтобы кибана вошла на ES, сервис должен хранить внутри себя его пароль, чтобы при подключении он мог сравнивать, есть ли этот пользователель у него. 

Порядок запуска - ES запускается - API устанавливает пароль - Kibana может войти
_______
Далее идет сервис кибана, где настроен image, зависимость, тома, переменные окружения и проверка здоровья.

`host.docker.internal:host-gateway` даёт Kibana в контейнере адрес Mac, чтобы она могла обращаться к программам, запущенным прямо на нём. На Mac это имя есть и так, строка нужна для совместимости с Linux.

`model-runner.docker.internal:host-gateway` позволяет Kibana подключиться к локальной AI-модели из Docker Model Runner для кнопки AI Agent.

_______
Открываю Kibana в браузере по адресу `http://localhost:5601` 

![img6](images/image6.png)

Проверяю состояние кластера в Dev Tools

![img7](images/image7.png)

Нода имеет состояние green, так как все шарды и реплики (но реплик нет, нечему оставаться неразмещенным) размещены

________
## Часть 2 — Данные, индекс и поиск
Создаю файл с логами с помощью гпт `app-logs.ndjson`. В нем 40 логов за последние сутки: 22 INFO, 9 WARN, 9 ERROR, 6 сервисов. Перехожу в Kibana и создаю там маппинг. 

![img8](images/image8.png)

Проверяю его здоровье и сейчас он в состоянии yellow, так как я разместила шард, у которого нет реплики, а индекс создан с `number_of_replicas: 1` по умолчанию.

![img9](images/image9.png)

Добавляю в настройки шарда, чтобы у него не было реплик

![img10](images/image10.png)

Теперь еще раз проверяю его здоровье

```json
GET _cluster/health

{
  "cluster_name": "docker-cluster",
  "status": "green",
  "timed_out": false,
  "number_of_nodes": 1,
  "number_of_data_nodes": 1,
  "active_primary_shards": 60,
  "active_shards": 60,
  "relocating_shards": 0,
  "initializing_shards": 0,
  "unassigned_shards": 0,
  "unassigned_primary_shards": 0,
  "delayed_unassigned_shards": 0,
  "number_of_pending_tasks": 0,
  "number_of_in_flight_fetch": 0,
  "task_max_waiting_in_queue_millis": 0,
  "active_shards_percent_as_number": 100
}

```

Заливаю логи в индекс:

![img11](images/image11.png)

1. Выполняю полнотекстовый поиск по message

![img12](images/image12.png)

2. Выполняю фильтр по ERROR и по временному диапазону

![img13](images/image13.png)

3. Выполняю поиск по конркутному trace_id

![img14](images/image14.png)

4. Выполняю агрегацию - число логов по level

![img15](images/image15.png)

Строю визуализацию, выбираю время за последние 7 дней чтобы были видны все логи, перетаскиваю level в центр и сохраняю

![img16](images/image16.png)

__________
## Часть 3 — Минимальный ILM + rollover

По умолчанию ILM проверяет индексы раз в 10 минут, поэтому меняю ему настройку на 10 секунд

```json
PUT _cluster/settings
{
  "persistent": {
    "indices.lifecycle.poll_interval": "10s"
  }
}
```

Затем прописываю ILM политику, `rollover` будет срабатывать если индексу исполнился один день или в нем 10 документов. Максимальное количество документов - 10, удаление индекса будет происходит через 10 минут после его rollover.

```json
PUT _ilm/policy/ilm-logs-policy
{
  "policy": {
    "phases": {
      "hot": {
        "actions": {
          "rollover": {
            "max_age": "1d",
            "max_docs": 10
          }
        }
      },
      "delete": {
        "min_age": "10m",
        "actions": {
          "delete": {}
        }
      }
    }
  }
}
```

Создаю шаблон индекса, он будет применяться только к тем индексам, у которых имя начинается на ilm-logs-, и точно такой же маппинг, который был раньше. 

```json
PUT _index_template/ilm-logs-template
{
  "index_patterns": ["ilm-logs-*"],
  "priority": 200,
  "template": {
    "settings": {
      "number_of_shards": 1,
      "number_of_replicas": 0,
      "index.lifecycle.name": "ilm-logs-policy",
      "index.lifecycle.rollover_alias": "ilm-logs"
    },
    "mappings": {
      "properties": {
        "timestamp": { "type": "date" },
        "level":     { "type": "keyword" },
        "service":   { "type": "keyword" },
        "message":   { "type": "text" },
        "trace_id":  { "type": "keyword" }
      }
    }
  }
}
```

Создаю первый индекс ilm-logs-000001 и alias ilm-logs с is_write_index: true: вся запись будет идти через alias.

![img17](images/image16.png)

К индексу автоматически применился шаблон, в настройках видны политика ilm-logs-policy, rollover_alias: ilm-logs и number_of_replicas: 0.

Загружаю тот же файл, но не в индекс напрмяую, а в alias ilm-logs. ES сам направляет документы в индекс, отмеченный для записи (ilm-logs-000001).

```bash
source .env
curl -u "elastic:$ES_LOCAL_PASSWORD" -X POST \
  "http://localhost:9200/ilm-logs/_bulk?refresh=wait_for" \
  -H "Content-Type: application/x-ndjson" \
  --data-binary @app-logs.ndjson | grep -o '"errors":[a-z]*'
```

Теперь в кибана проверяю, выполнился ли rollover

![img18](images/image18.png)

Из-за ограничения в 10 документов произошел rollover и создался новый индекс ilm-logs-000002

Проверяю статус индексов

![img19](images/image19.png)

Проверяю удаление индекса через 10 минут:

![img20](images/image20.png)

_________
## Часть 4 — Мониторинг

Для мониторинга беру прометеус и графану. добавляю 5 сервисов - экспортер, прометеус, грфана, алерменеджер и вебхук, создаю три тома - для прометеуса, для графаны и для алертменеджера. Создаю три файла - создание правил, конфигурация прометеуса, конфигурация алертменеджера. В конфигурации прометеуса беру настройки с прошлых лаб, изменяю только название и адрес на экспортера, у которого он будет забирать метрики, то же самое с файлом артертменеджера - копирую c прошлых лаб содержимое. Файл алерт рулс пока не трогаю и вписываю в него groups: [] чтобы хоть что то пока было

```yml
scrape_configs:
  - job_name: elasticsearch
    metrics_path: /metrics
    static_configs:
      - targets:
          - es-exporter:9114
```
Теперь запускаю docker-compose:

![img21](images/image21.png)

Перехожу на прометеус `http://localhost:9090`, проверяю статус экспортера

![img22](images/image22.png)

Перехожу на графану, выбираю дата сурс и просматриваю полученные метрики от экспортера

![img23](images/image23.png)

Теперь создаю правила, при которых будут срабатывать алерты
1. Хотя бы один первичный шард недоступен
2. Свободно меньше 15% места на диске (в течение 5 минут)
3. Heap JVM занят больше чем на 85% (из 2 ГБ) в течение 5 минут

![img24](images/image24.png)

Перезапускаю сервис и перехожу в графану, для создания дашборда.

1. Беру метрику `elasticsearch_cluster_health_unassigned_shards` чтобы проверять количество неразмещенных шардов. Для панели выбираю тип stat, в thresholds базовый цвет зеленый, а порог ставлю 1.

2. Затем использую формулу, которая будет проверять состояние клстера, 0 - green, 1 - yellow, 2 - red

```js
  sum(elasticsearch_cluster_health_status{color="yellow"}) * 1 + sum(elasticsearch_cluster_health_status{color="red"}) * 2
```

И в графане настраиваю график, выбираю тип - stat, добавляю value mappings, чтобы при изменении на 1 или 2 он окрашивался в желтый либо в красный.  

![img25](images/image25.png)

3. Отображение сколько процентов занимает heap

Беру метрику `elasticsearch_jvm_memory_used_bytes` - она отображает сколько heap занято прямо сейчас в байтах, и беру метрику `elasticsearch_jvm_memory_max_bytes` - отображает максимум heap в байтах. Для определения процента делю сколько занято сейчас на максимум. Еще домножаю на 100, чтобы отображались именно проценты, так будет удобнее читать. 

При создании панели выбираю unit - percent (0-100), указываю минимальный и максимальный, в thresholds беру базовый цвет, добавляю 85 - красный.

4. Свободный диск

Использую формулу : `elasticsearch_filesystem_data_available_bytes / elasticsearch_filesystem_data_size_bytes * 100`, точно также как и в прошлом пункте настраиваю панель. Чем меньше свободного места на диске - тем хуже, поэтому добавляю порог 15 - красный, базовый зеленый.

5. Чтобы определить, работает ли ES вообще, добавляю панель со скоростью записи логов. 

Беру метрику `elasticsearch_indices_indexing_index_total` , добавляю `rate`, чтобы она превратилась в скорость и указываю результат на 1 минуту, чтобы при маленьком количество документов были явно заметны изменения. 

Полученный дашборд:

![img26](images/image26.png)

Теперь перезапускаю docker-compose, так как алерты еще не применились. Проверяю состояние в prometheus

![img27](images/image27.png)

Чтобы проверить работоспособность алертов, начинаю с heap. Heap у меня примерно 30%, поэтому на время меняю ему условие в >20 и рестартую prometheus.

```yml
expr: elasticsearch_jvm_memory_used_bytes{area="heap"} / elasticsearch_jvm_memory_max_bytes{area="heap"} * 100 > 20
```

```bash
docker compose restart prometheus 
```

![img28](images/image28.png)

Блин он переходит в состояние пендинг, но потом обартно в инактив, в файринг он не переходит, я сейчас посомтрела на график в графане, он начинает падать ниже 20 процентов, поэтому условие становится ложным. Ставлю условие в >1

![img29](images/image29.png)

опа

Проверяб логи вебхука

```bash
docker compose logs webhook
webhook-1  |         },
webhook-1  |         "commonAnnotations": {
webhook-1  |             "description": "Heap занят на 31.4% дольше 5 минут",
webhook-1  |             "summary": "Heap JVM почти заполнен"
webhook-1  |         },
webhook-1  |         "externalURL": "http://86bcee79bc16:9093",
webhook-1  |         "version": "4",
webhook-1  |         "groupKey": "{}:{alertname=\"ElasticsearchHeapHigh\"}",
webhook-1  |         "truncatedAlerts": 0
```

Теперь изменяю условие с диском, сейчас он свободен на 91% , ставлю условие < 95

![img30](images/image30.png)

![img31](images/image31.png)

Проверяю логи вебука:

```bash
webhook-1  |         },
webhook-1  |         "commonAnnotations": {
webhook-1  |             "description": "Свободно 91.1% диска дольше 5 минут",
webhook-1  |             "summary": "Мало места на диске Elasticsearch"
webhook-1  |         },
webhook-1  |         "externalURL": "http://86bcee79bc16:9093",
webhook-1  |         "version": "4",
webhook-1  |         "groupKey": "{}:{alertname=\"ElasticsearchDiskSpaceLow\"}",
webhook-1  |         "truncatedAlerts": 0
```

Возвращаю условие. Теперь проверяю шард 

Создаю индекс с первичным шардом и размещаю его на несуществующем узле с репликой 0

```js
PUT red-test
{
  "settings": {
    "number_of_replicas": 0,
    "index.routing.allocation.require._name": "Take-me-for-an-internship"
  }
}
```

![img32](images/image32.png)

![img33](images/image33.png)

```bash
webhook-1  |         "commonAnnotations": {
webhook-1  |             "description": "Хотя бы один первичный шард недоступен дольше 1 минуты",
webhook-1  |             "summary": "Кластер Elasticsearch в статусе red"
webhook-1  |         },
webhook-1  |         "externalURL": "http://86bcee79bc16:9093",
webhook-1  |         "version": "4",
webhook-1  |         "groupKey": "{}:{alertname=\"ElasticsearchClusterRed\"}",
webhook-1  |         "truncatedAlerts": 0
webhook-1  |     }
```

![img34](images/image34.png)

Удаляю этот индекс.

________________
## ВЫВОД

Ну было не очень тяжело, недавно проходила OpenSearch, еще и по курсу ИИ изучала токенизацию, стемминг и lowercase, поэтому быстро втянулась и поняла все процесы и то, как они взаимодействует между друг другом. Только я всегда подсматривала в гпт как составлять json запросы в Kibana. По мониторингу тоже все ок, только я бы хотела научиться самостоятельно разбираться в  метриках и писать alert-rules. С гпт все выглядит очень просто, и вроде бы кажется, что затем получится написать этот файл самой, но как только сажусь за это сразу возникают вопросы, а с чего начать? какие конкретно метрики мне нужны? как их правильно настроить и где их взять? Вроде бы понятно, что стоит брать те метрики, которые важны для нас и проблемы которых не сможет исправить сама система, а только человек, но пока нет понимания, от чего отталкиваться, насколько хорошо нужно разбираться в программе и сколько нужно практики, чтобы нужные метрики сразу приходили в голову, как писать формулы? Что еще умеет делать графана? 

Еще я поняла, что нет ничего лучше для понимания, чем рисование схем, поэтому вот

![img35](images/image35.png)








