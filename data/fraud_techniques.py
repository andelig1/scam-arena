"""诈骗手法知识库 — 数据驱动（JSON 配置）

配置位于 data/config/techniques.json，由 tools/export_config.py 导出。
Agent 通过 query_technique_library 工具按需检索。
"""
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

CONFIG_DIR = Path(__file__).parent / "config"
TECHNIQUES_FILE = CONFIG_DIR / "techniques.json"


@dataclass
class FraudTechnique:
    id: str
    name: str
    category: str                 # 大类
    subcategory: str              # 子类
    psychology_principle: str     # 利用的心理学原理
    applicable_scenario: str      # 适用场景描述
    typical_script: str           # 典型话术示例
    escalation_path: str          # 升级路径
    red_flags: list[str]          # 识别特征
    targeted_vulnerability: str   # 针对受害者的弱点
    prevention_tips: list[str]    # 防范建议
    real_case: str                # 真实案例参考


TECHNIQUE_LIBRARY: dict[str, FraudTechnique] = {}


def _register(t: FraudTechnique) -> FraudTechnique:
    TECHNIQUE_LIBRARY[t.id] = t
    return t


_REQUIRED_FIELDS = {
    "id", "name", "category", "subcategory", "psychology_principle",
    "applicable_scenario", "typical_script", "escalation_path",
    "red_flags", "targeted_vulnerability", "prevention_tips", "real_case",
}


def _load_from_json(path: Path = None) -> None:
    """从 JSON 配置加载手法（必填字段校验，fail fast）"""
    path = path or TECHNIQUES_FILE
    if not path.exists():
        raise FileNotFoundError(f"手法配置文件不存在：{path}")

    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError(f"手法配置文件格式错误（应为数组）：{path}")

    for item in data:
        tid = item.get("id", "?")
        missing = _REQUIRED_FIELDS - set(item.keys())
        if missing:
            raise ValueError(f"手法 {tid} 缺少必填字段：{sorted(missing)}")
        _register(FraudTechnique(**item))


# ============================================================
# 查询函数
# ============================================================

def get_technique(technique_id: str) -> Optional[FraudTechnique]:
    """根据 ID 获取诈骗手法"""
    return TECHNIQUE_LIBRARY.get(technique_id)


def get_techniques_by_category(category: str) -> list[FraudTechnique]:
    """按大类获取诈骗手法列表"""
    return [t for t in TECHNIQUE_LIBRARY.values() if t.category == category]


def search_techniques(keyword: str) -> list[FraudTechnique]:
    """按关键词搜索诈骗手法"""
    keyword_lower = keyword.lower()
    results = []
    for t in TECHNIQUE_LIBRARY.values():
        if (keyword_lower in t.name.lower() or
            keyword_lower in t.category.lower() or
            keyword_lower in t.subcategory.lower() or
            keyword_lower in t.psychology_principle.lower()):
            results.append(t)
    return results


def get_all_techniques() -> list[FraudTechnique]:
    return list(TECHNIQUE_LIBRARY.values())


def get_all_categories() -> list[str]:
    categories = set(t.category for t in TECHNIQUE_LIBRARY.values())
    return sorted(categories)


# 模块加载时从 JSON 配置构建手法库
_load_from_json()
