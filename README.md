# RabbitMQ_Redis_Distributed_Email_Processor

A backbone architecture for building distributed, multi-service email processing pipelines. This repo extracts the core message queue and state management logic : RabbitMQ for routing, Redis for task state. So you can drop in your own AI models or processing logic without rebuilding the plumbing.

The original use case was a CRM integration with local LLMs, but the structure is generic enough that the worker services can call any model: local inference, OpenAI, Anthropic, or anything else that fits your use case.

## What this repo is (and is not)

This is not a template. The three worker services (classifier, summarizer, auto_response) contain placeholder logic with simulated processing time.

The RabbitMQ exchange setup, Redis state management, aggregation pattern, and monitoring configuration are real and intended to be used as-is. The service logic is where you bring your own implementation.

## Architecture

![System Architecture](system_architecture.png)

An email hits the FastAPI API, which assigns it a task ID, stores the initial state in REdis and publishes the message to a RabbitMQ fanout exchange. Three worker services consume from their own dedicated queues simultaneously. Each publishes its result to a shared results queue. The aggregator consumes from that queue, updates redis atomatically and writes the final state to Postgres.

```
POST /api/email
      |
  API Gateway
  - assigns task_id
  - writes initial state to Redis
  - publishes to fanout exchange
      |
      +---> email.classifier   --> classifier service
      |
      +---> email.summarizer   --> summarizer service
      |
      +---> email.auto_response --> auto_response service
                                        |
                                  email.results
                                        |
                                   aggregator
                                  - updates Redis (atomic)
                                  - writes to Postgres
```
 
## RabbitMQ Setup

The exchange is declared as a `fanout` type, which means every message published to it is delivered to all bound queues simultaneously. This is why all three services receive the same email, the exchange handles the fan-out.

```python
self.channel.exchange_declare(
    exchange="email.processing",
    exchange_type="fanout",
    durable=True
)
```

Queues are declared as durable so they survive broker restarts. The results queue (`email.results`) is intentionally not bound to the fanout exchange, it is written to directly by worker services via `publish_to_queue`, not via the exchange. This keeps the results flow separate from the intake flow.

### Adding a new worker service

1. Declare a new queue in `setup_exchanges_and_queues`:
```python
self.channel.queue_declare(queue="email.your_service", durable=True)
self.channel.queue_bind(exchange="email.processing", queue="email.your_service")
```

. Add `"your_service"` to the `expected_services` list in the API gateway when creating the task:
```python
"expected_services": ["classifier", "summarizer", "auto_response", "your_service"]
```

3. Create your service class consuming from `email.your_service` and publishing results to `email.results`. You can use `services/summarizer.py` as the reference implementation.

4. Add the service to `docker-compose.yml` following the same pattern as the existing workers.

The aggregator and Redis state tracking will handle the rest automatically — once all expected services report in, the task is marked complete.

### Modifying the exchange type
 
If you want to route selectively rather than broadcast to all services, you can switch to a `direct` or `topic` exchange. With `direct`, you publish with a routing key and only queues bound to that key receive the message. With `topic`, you can use wildcard patterns. Change `exchange_type="fanout"` in `setup_exchanges_and_queues` and add `routing_key` arguments to your bindings and `basic_publish` calls accordingly.
 
## Redis: Task State and Atomic Aggregation

Redis stores the task state as a JSON blob keyed by `task:{task_id}` with a 1-hour TTL. The state includes which services are expected, what results have come in and the current status.

The aggregation logic uses a Lua script to update the task atomically.

```lua
local task = redis.call('get', key)
if task then
    local data = cjson.decode(task)
    data.results[service] = cjson.decode(result)
 
    local completed_count = 0
    for k, v in pairs(data.results) do
        completed_count = completed_count + 1
    end
 
    if completed_count == #data.expected_services then
        data.status = 'completed'
    end
 
    redis.call('setex', key, 3600, cjson.encode(data))
    return cjson.encode(data)
end
```

The reason for using Lua here is that multiple services finish at unpredictable times and all write to the same key. A naive get-modify-set in Python would create a race condition: two services could both read the state before either writes, and one result would silently overwrite the other. Redis executes Lua scripts atomically, no other command runs between the read and write which eliminates that race without needing application-level locks.

If the Lua eval fails (e.g. the Redis version doesn't support it or a serialization error occurs), `update_task_result` falls back to a non-atomic Python get-modify-set. The falback is included because the atomic path failing silently is worse than a slightly less safe update. In production under high concurrency, you should monitor for the fallback path being hit, as it logs an error in that case.

### Extending Redis state

If you need to track additional fields per task (e.g. model version used, token counts, confidence scores), add them to the result dict your service publishes. The Lua script stores whatever is in `data.results[service]`, so there is no schema to update. The `TaskResponse` model in the API layer returns `results` as a free-form dict.

## Connection Pool Metrics
 
`ConnectionPoolMetricsUpdater` runs a background thread that periodically calls `DatabaseService.update_connection_pool_metrics()` to record Postgres connection pool health. It is designed to run alongside any long-running service process.
 
```python
updater = ConnectionPoolMetricsUpdater(interval=60)
updater.start()
# ... your service runs ...
updater.stop()
```

The thread uses a `threading.Event` for its stop signal rather than a plain boolean flag, which means `stop()` wakes the thread immediately rather than waiting for the current sleep interval to expire. The `daemon=True` flag ensures the thread does not block process shutdown if `stop()` is never called.

Interval is configurable at instantiation. 60 seconds is a reasonable default for most setups, but lower it if you are seeing pool exhaustion and need faster visibility.
 
## Monitoring

The repo includes a Prometheus configuration and alert rules that you can use or adapt.

Prometheus scrapes metrics from each service on its own port (API on 8001, classifier on 8002, summarizer on 8003, auto_response on 8004, aggregator on 8005) plus the RabbitMQ management plugin's built-in Prometheus exporter on port 15692.
 
To enable the RabbitMQ exporter:
```bash
docker exec rabbitmq rabbitmq-plugins enable rabbitmq_prometheus
```

### Alert rules
 
Four queue alerts are defined:
 
- `QueueBacklogHigh` — main queue depth over 100 for 5 minutes (warning)
- `QueueBacklogCritical` — main queue depth over 500 for 2 minutes (critical)
- `DLQAccumulation` — dead letter queue over 10 messages for 10 minutes (warning)
- `DLQAccumulationCritical` — dead letter queue over 50 for 5 minutes (critical)
- `DLQGrowthRateHigh` — DLQ grows by more than 5 messages in a 10-minute window (warning, no sustained duration required)

The DLQ growth rate alert fires on rate of increase rather than absolute count, so it catches a service that starts failing consistently before the DLQ reaches a critical threshold.
 
Thresholds are intentionally conservative for a three-service setup. Adjust based on your expected throughput.

## Environment Variables
 
```
REDIS_URL=redis://localhost:6379
RABBITMQ_URL=amqp://admin:admin@localhost:5672
```
 
Database URL and service name are also configured via environment, see `docker-compose.yml` for the full set used in the containerized setup.
 
## Running locally
 
```bash
docker-compose up --build
```
 
All services wait for RabbitMQ, Redis, and Postgres to pass their healthchecks before starting. Initial startup takes 40-60 seconds on first run due to RabbitMQ initialization time.
 
Dependencies are in `requirements.txt`.