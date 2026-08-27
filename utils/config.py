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
