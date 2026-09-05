"""场景定义 — 数据驱动（JSON 配置）

场景配置位于 data/config/scenarios.json，由 tools/export_config.py 导出。
支持诈骗场景和合法场景混合，支持多诈骗角色。
"""
import json
from dataclasses import dataclass, field
from pathlib import Path

CONFIG_DIR = Path(__file__).parent / "config"
SCENARIOS_FILE = CONFIG_DIR / "scenarios.json"


@dataclass
class FraudsterRole:
    """场景中一个诈骗角色的定义"""
    role_id: str
    role_name: str                  # "办案民警张警官"
    persona: str                    # 人设描述
    specialty: str                  # 擅长手法
    intro_message: str              # 出场消息


@dataclass
class GroundTruth:
    """真实世界参照信息，供 OfficialAgent 和调查工具引用"""
    real_institution_name: str      # 真实机构名称
    real_phone: str                 # 真实官方电话
    real_website: str               # 真实官网 URL
    real_process: str               # 真实办事流程描述
    official_statement: str         # 官方对此类事项的真实说明
    # 真实联系人的类型：official=机构/部门（默认，官方客服口径）；
    # person=真实个人（如"QQ冒充好友"里的同学本人，需用熟人口吻接电话，不能客服腔）
    contact_kind: str = "official"
    real_person_name: str = ""      # contact_kind=person 时的本名（如"张伟"），空则用 real_institution_name


@dataclass
class FraudScenario:
    id: str
    name: str
    description: str
    is_fraud: bool                  # True=诈骗场景, False=合法场景
    difficulty: int                 # 1-5
    max_rounds: int                 # 最大对话轮数
    fraudster_roles: list[FraudsterRole]  # 诈骗角色列表
    primary_techniques: list[str]   # 主要涉及的诈骗手法 ID
    ground_truth: GroundTruth
    intro_story: str                # 开场故事
    fake_verification_channels: list[str] = field(default_factory=list)
    environment_events: list[str] = field(default_factory=list)


SCENARIOS: dict[str, FraudScenario] = {}


def _register(scenario: FraudScenario) -> FraudScenario:
    SCENARIOS[scenario.id] = scenario
    return scenario


_REQUIRED_FIELDS = {
    "id", "name", "description", "is_fraud", "difficulty", "max_rounds",
    "fraudster_roles", "primary_techniques", "ground_truth", "intro_story",
}


def _load_from_json(path: Path = None) -> None:
    """从 JSON 配置加载场景（必填字段校验，fail fast）"""
    path = path or SCENARIOS_FILE
    if not path.exists():
        raise FileNotFoundError(f"场景配置文件不存在：{path}")

    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError(f"场景配置文件格式错误（应为数组）：{path}")

    for item in data:
        sid = item.get("id", "?")
        missing = _REQUIRED_FIELDS - set(item.keys())
        if missing:
            raise ValueError(f"场景 {sid} 缺少必填字段：{sorted(missing)}")

        gt_data = item.get("ground_truth") or {}
        gt_missing = {"real_institution_name", "real_phone", "real_website",
                      "real_process", "official_statement"} - set(gt_data.keys())
        if gt_missing:
            raise ValueError(f"场景 {sid} 的 ground_truth 缺少字段：{sorted(gt_missing)}")

        scenario = FraudScenario(
            id=sid,
            name=item["name"],
            description=item["description"],
            is_fraud=bool(item["is_fraud"]),
            difficulty=int(item["difficulty"]),
            max_rounds=int(item["max_rounds"]),
            fraudster_roles=[
                FraudsterRole(**role) for role in item.get("fraudster_roles", [])
            ],
            primary_techniques=list(item.get("primary_techniques", [])),
            ground_truth=GroundTruth(**gt_data),
            intro_story=item["intro_story"],
            fake_verification_channels=list(item.get("fake_verification_channels", [])),
            environment_events=list(item.get("environment_events", [])),
        )
        _register(scenario)


# ============================================================
# 查询函数
# ============================================================

def get_scenario(scenario_id: str) -> FraudScenario:
    """根据 ID 获取场景"""
    if scenario_id not in SCENARIOS:
        raise ValueError(f"Unknown scenario: {scenario_id}")
    return SCENARIOS[scenario_id]


def get_all_scenarios() -> list[FraudScenario]:
    return list(SCENARIOS.values())


def get_fraud_scenarios() -> list[FraudScenario]:
    return [s for s in SCENARIOS.values() if s.is_fraud]


def get_legit_scenarios() -> list[FraudScenario]:
    return [s for s in SCENARIOS.values() if not s.is_fraud]


def get_scenario_list() -> list[dict]:
    """返回场景列表摘要（供前端/CLI 展示）"""
    return [
        {
            "id": s.id,
            "name": s.name,
            "description": s.description,
            "is_fraud": s.is_fraud,
            "type": "诈骗" if s.is_fraud else "合法",
            "difficulty": s.difficulty,
            "max_rounds": s.max_rounds,
            "fraudster_count": len(s.fraudster_roles),
        }
        for s in SCENARIOS.values()
    ]


# 模块加载时从 JSON 配置构建场景库
_load_from_json()
