import redis
import json
import os
from typing import Optional
import logging

logger = logging.getLogger(__name__)


class RedisClient:
    def __init__(self):
        redis_url = os.getenv("REDIS_URL", "redis://localhost:6379")
        self.client = redis.from_url(redis_url, decode_responses=True)
        self.client.ping()
        logger.info("Connected to Redis")

    def set_task(self, task_id: str, data: dict, ttl: int = 3600):
        """Store task with TTL"""
        key = f"task:{task_id}"
        self.client.setex(key, ttl, json.dumps(data))

    def get_task(self, task_id: str) -> Optional[dict]:
        key = f"task:{task_id}"
        data = self.client.get(key)
        if data:
            return json.loads(data)
        return None

    def update_task_result(self, task_id: str, service: str, result: dict):
        key = f"task:{task_id}"

        lua_script = """
            local key = KEYS[1]
            local service = ARGV[1]
            local result = ARGV[2]
            
            local task = redis.call('get', key)
            if task then
                local data = cjson.decode(task)
                data.results[service] = cjson.decode(result)
                
                -- Check if all services completed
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
            return nil
        """

        try:
            updated = self.client.eval(lua_script, 1, key, service, json.dumps(result))
            return json.loads(updated) if updated else None
        except Exception as e:
            logger.error(f"Error updating task: {e}")
            # Fallback to non-atomic update
            task = self.get_task(task_id)
            if task:
                task["results"][service] = result
                if len(task["results"]) == len(task["expected_services"]):
                    task["status"] = "completed"
                self.set_task(task_id, task)
                return task
            return None
