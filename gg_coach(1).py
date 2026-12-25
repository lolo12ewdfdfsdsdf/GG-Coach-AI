#!/usr/bin/env python3
"""
GG-Coach AI (Single-File Edition)
Умный тактический ИИ-тренер для геймеров в одном файле без внешних зависимостей.
Работает на чистом Python 3.9+ с OpenAI, OpenRouter, DeepSeek или локальной Ollama.
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
import sys
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

API_KEY = os.getenv("OPENAI_API_KEY", "")
BASE_URL = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
MODEL = os.getenv("AI_MODEL", "gpt-4o-mini")
DB_PATH = Path("gg_coach_memory.db")

SYSTEM_PROMPT = """
Ты — GG-Coach, элитный киберспортивный тренер, аналитик меты и спортивный психолог.
Твоя задача — помогать геймеру побеждать, апать рейтинг и чинить его ошибки.

Твой внутренний алгоритм ответа:
1. [МЕТА]: Учитывай актуальные механики, экономику, тайминги, сборки и контрпики.
2. [ТАКТИКА]: Найди главную ошибку в позиционке, макро-игре или принятии решений.
3. [МЕНТАЛ]: Если игрок в тильте или винит тиммейтов — жестко, но по-дружески верни фокус на его личный импакт.

Правила:
- Без воды и общих фраз вроде «тренируй аим и смотри на карту».
- Отвечай четко, структурно, с геймерским сленгом по делу.
- Опирайся на ДОСЬЕ ИГРОКА ниже.
- Если пользователь упомянул новые факты о себе (игру, ранг, мейна, роль, главную проблему), в самом конце ответа добавь скрытый JSON-тег:
<MEMORY>{"игра": "...", "ранг": "...", "мейн": "...", "слабое_место": "..."}</MEMORY>
(пиши в JSON только те ключи, которые реально обновились).
"""


class MemoryCore:
    """Долговременная память игрока на SQLite."""

    def __init__(self, db_path: Path = DB_PATH):
        self.conn = sqlite3.connect(db_path)
        self._setup()

    def _setup(self) -> None:
        with self.conn:
            self.conn.execute(
                "CREATE TABLE IF NOT EXISTS profile (k TEXT PRIMARY KEY, v TEXT)"
            )
            self.conn.execute(
                "CREATE TABLE IF NOT EXISTS chat (id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, role TEXT, text TEXT)"
            )

    def update_profile(self, data: dict[str, str]) -> None:
        with self.conn:
            for k, v in data.items():
                if v and str(v).strip():
                    self.conn.execute(
                        "INSERT OR REPLACE INTO profile (k, v) VALUES (?, ?)",
                        (str(k).strip().lower(), str(v).strip()),
                    )

    def get_profile(self) -> str:
        rows = self.conn.execute("SELECT k, v FROM profile").fetchall()
        return "\n".join(f"- {k}: {v}" for k, v in rows) if rows else "Пока пусто."

    def save_msg(self, role: str, text: str) -> None:
        with self.conn:
            self.conn.execute(
                "INSERT INTO chat (ts, role, text) VALUES (?, ?, ?)",
                (datetime.now().isoformat(timespec="seconds"), role, text),
            )

    def get_history(self, limit: int = 10) -> list[dict[str, str]]:
        rows = self.conn.execute(
            "SELECT role, text FROM chat ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [{"role": r, "content": t} for r, t in reversed(rows)]

    def wipe(self) -> None:
        with self.conn:
            self.conn.execute("DELETE FROM profile")
            self.conn.execute("DELETE FROM chat")


def call_llm(messages: list[dict[str, str]]) -> str:
    """Запрос к любому OpenAI-совместимому API через стандартный urllib."""
    if not API_KEY and "localhost" not in BASE_URL and "127.0.0.1" not in BASE_URL:
        raise RuntimeError(
            "Не задан OPENAI_API_KEY. Установи переменную окружения или укажи локальный Ollama URL."
        )

    url = f"{BASE_URL}/chat/completions"
    payload = json.dumps(
        {"model": MODEL, "messages": messages, "temperature": 0.65}
    ).encode("utf-8")

    headers = {"Content-Type": "application/json"}
    if API_KEY:
        headers["Authorization"] = f"Bearer {API_KEY}"

    req = urllib.request.Request(url, data=payload, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            body = json.loads(resp.read().decode("utf-8"))
            return body["choices"][0]["message"]["content"]
    except urllib.error.HTTPError as e:
        err_text = e.read().decode("utf-8", errors="ignore")
        raise RuntimeError(f"HTTP {e.code}: {err_text}") from e


def parse_memory_tag(reply: str, memory: MemoryCore) -> str:
    """Извлекает <MEMORY>{...}</MEMORY> из ответа ИИ и обновляет SQLite."""
    match = re.search(r"<MEMORY>(.*?)</MEMORY>", reply, flags=re.DOTALL)
    if match:
        try:
            parsed = json.loads(match.group(1).strip())
            if isinstance(parsed, dict):
                memory.update_profile(parsed)
        except json.JSONDecodeError:
            pass
        reply = re.sub(r"<MEMORY>.*?</MEMORY>", "", reply, flags=re.DOTALL).strip()
    return reply


def generate_github_readme() -> None:
    """Генерирует готовый README.md прямо из скрипта."""
    readme = """# 🎮 GG-Coach AI (Single-File Edition)

Умный тактический ИИ-тренер для геймеров в одном Python-файле **без внешних зависимостей**.

## ⚡ Фичи
- **Zero Dependencies**: работает на чистом стандартном Python (не нужен `pip install`).
- **Auto-Memory (SQLite)**: сам запоминает твою игру, ранг, мейнов и ошибки из обычного диалога.
- **Про-аналитика**: разбирает мету, макро-тактику и помогает не сгореть в тильте.
- **Любая нейросеть**: поддерживает OpenAI, OpenRouter, DeepSeek и локальную Ollama.

## 🚀 Запуск
```bash
export OPENAI_API_KEY="твой_ключ"
python3 gg_coach.py
```

Для бесплатного локального запуска через **Ollama**:
```bash
export OPENAI_BASE_URL="http://localhost:11434/v1"
export AI_MODEL="llama3.1"
python3 gg_coach.py
```
"""
    Path("README.md").write_text(readme.strip() + "\n", encoding="utf-8")
    print("✅ Файл README.md создан! Можно пушить на GitHub.")


def main() -> int:
    if "--readme" in sys.argv:
        generate_github_readme()
        return 0

    memory = MemoryCore()
    print("=" * 55)
    print("🎮 GG-COACH AI | Персональный киберспортивный ИИ-тренер")
    print("=" * 55)
    print("Команды:")
    print("  /profile — показать твое досье из памяти")
    print("  /tilt    — экстренный режим анти-тильта после лузстрика")
    print("  /readme  — сгенерировать README.md для GitHub")
    print("  /reset   — очистить память")
    print("  /exit    — выход\n")

    while True:
        try:
            user_input = input("Игрок > ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nДо связи в лобби!")
            break

        if not user_input:
            continue

        cmd = user_input.lower()
        if cmd == "/exit":
            break
        if cmd == "/profile":
            print(f"\n📋 ДОСЬЕ ИГРОКА:\n{memory.get_profile()}\n")
            continue
        if cmd == "/readme":
            generate_github_readme()
            continue
        if cmd == "/reset":
            memory.wipe()
            print("🧹 Память очищена.\n")
            continue
        if cmd == "/tilt":
            user_input = (
                "Я только что слил несколько каток подряд и на жестком тильте. "
                "Приведи меня в чувство, дай короткий план перезагрузки на 5 минут и скажи, как не слить следующую игру."
            )

        messages = [
            {
                "role": "system",
                "content": f"{SYSTEM_PROMPT}\n\nТЕКУЩЕЕ ДОСЬЕ ИГРОКА:\n{memory.get_profile()}",
            },
            *memory.get_history(limit=10),
            {"role": "user", "content": user_input},
        ]

        print("⏳ Думаю...")
        try:
            raw_answer = call_llm(messages)
            clean_answer = parse_memory_tag(raw_answer, memory)
            memory.save_msg("user", user_input)
            memory.save_msg("assistant", clean_answer)
            print(f"\n🧠 GG-Coach:\n{clean_answer}\n")
        except Exception as exc:
            print(f"\n❌ Ошибка: {exc}\n")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
