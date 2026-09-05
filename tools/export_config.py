"""配置导出工具 — 把场景/手法从代码序列化为 JSON 配置

运行：python tools/export_config.py
生成：data/config/scenarios.json、data/config/techniques.json
"""
import json
import sys
from dataclasses import asdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from data.fraud_techniques import TECHNIQUE_LIBRARY  # noqa: E402
from data.scenarios import SCENARIOS  # noqa: E402

OUT_DIR = Path(__file__).parent.parent / "data" / "config"


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # 场景
    scenarios = [asdict(s) for s in SCENARIOS.values()]
    (OUT_DIR / "scenarios.json").write_text(
        json.dumps(scenarios, ensure_ascii=False, indent=2), encoding="utf-8")

    # 手法
    techniques = [asdict(t) for t in TECHNIQUE_LIBRARY.values()]
    (OUT_DIR / "techniques.json").write_text(
        json.dumps(techniques, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"导出完成：scenarios.json ({len(scenarios)} 个场景)，"
          f"techniques.json ({len(techniques)} 个手法)")


if __name__ == "__main__":
    main()
