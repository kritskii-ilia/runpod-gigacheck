# RunPod Serverless: GigaCheck-Classifier-Multi (batch)

## Рекомендуемые настройки endpoint в RunPod
- **Worker Type:** Flex (`Active Workers = 0`, `Min Workers = 0`) — иначе будет списываться 24/7!
- **Max Workers:** `1` (чтобы все файлы шли в одну очередь и не плодились лишние холодные старты).
- **Idle Timeout:** `5` секунд.
- **GPU:** `L4 (24 GB)` (~`$0.74/ч` ≈ `$0.000206/сек`) или `RTX 4090 (24 GB)`.
- **Network Volume:** НЕ подключать (веса уже зашиты в Docker-образ, экономия `~$1.2/мес`).

## Формат запроса (пачкой)
```json
{
  "input": {
    "jobs": [
      {"job_id": "chk-1", "windows": [["w1", "текст окна..."], ["w2", "текст окна..."]]},
      {"job_id": "chk-2", "windows": [["w1", "текст окна..."]]}
    ]
  }
}
```
