"""配置管理 - 从 .env 加载环境变量"""
import os
from pathlib import Path
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).parent.parent

_env_file = ROOT_DIR / ".env"
if _env_file.exists():
    load_dotenv(_env_file)


class LLMConfig:
    DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
    DEEPSEEK_API_BASE = os.getenv("DEEPSEEK_API_BASE", "https://api.deepseek.com/v1")

    @classmethod
    def get_deepseek_key(cls) -> str:
        if not cls.DEEPSEEK_API_KEY:
            raise ValueError("DEEPSEEK_API_KEY not found in .env")
        return cls.DEEPSEEK_API_KEY


class GameConfig:
    LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.7"))
    DEFAULT_SCENARIO = os.getenv("DEFAULT_SCENARIO", "fake_scholarship")
    MAX_PRESSURE_ACTIONS = 3  # 压力状态下学生可用行动数上限


def persist_env_value(key: str, value: str, env_path: Path = None) -> None:
    """把键值写回 .env 文件（保留其他行；不存在则追加）"""
    env_path = env_path or ROOT_DIR / ".env"
    lines = []
    if env_path.exists():
        lines = env_path.read_text(encoding="utf-8").splitlines()

    found = False
    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith(key + "="):
            lines[i] = f"{key}={value}"
            found = True
            break
    if not found:
        lines.append(f"{key}={value}")

    env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
