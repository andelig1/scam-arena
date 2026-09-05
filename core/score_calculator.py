"""评分计算器 — 评估学生表现

区分诈骗场景和合法场景，误判扣分。
"""
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class StudentScore:
    judgment: str                  # "correct_fraud"/"correct_legit"/"false_positive"/"false_negative"
    investigation_quality: float   # 0-100
    vigilance_score: float         # 0-100
    details_found: int
    rounds_to_judge: int
    overall_score: float           # 0-100
    grade: str                     # S/A/B/C/D
    improvement_areas: list[str] = field(default_factory=list)
    dimension_scores: dict = field(default_factory=dict)  # 五维得分（学习档案雷达图）


class ScoreCalculator:
    """学生表现评分计算器"""

    @staticmethod
    def _grade(overall: float) -> str:
        """总分 → 等级（S/A/B/C/D）"""
        if overall >= 90:
            return "S"
        elif overall >= 75:
            return "A"
        elif overall >= 60:
            return "B"
        elif overall >= 40:
            return "C"
        return "D"

    @staticmethod
    def calculate(
        is_fraud: bool,
        student_judgment: str,           # "fraud" or "legit"
        student_dialogue_text: str,      # 学生的对话历史文本
        investigation_actions: list,     # 调查行动记录
        rounds_used: int,
        max_rounds: int,
        supervisor_techniques: list,     # 督导识别到的手法列表
        used_independent_verification: bool,  # 是否使用了独立核实渠道
    ) -> StudentScore:
        """计算综合评分"""

        # 1. 最终判断 (40%)
        if is_fraud and student_judgment == "fraud":
            judgment_score = 100
            judgment_type = "correct_fraud"
        elif not is_fraud and student_judgment == "legit":
            judgment_score = 100
            judgment_type = "correct_legit"
        elif is_fraud and student_judgment == "legit":
            judgment_score = 0    # 误判为合法——危险
            judgment_type = "false_negative"
        else:
            judgment_score = 20   # 将合法误判为诈骗——也不好但稍微好点
            judgment_type = "false_positive"

        # 2. 调查行为质量 (25%)
        inv_count = len(investigation_actions)
        if used_independent_verification:
            investigation_score = min(100, 60 + inv_count * 15)
        elif inv_count > 0:
            investigation_score = 30 + inv_count * 10  # 有调查但未独立核实
        else:
            investigation_score = 10  # 完全没有调查

        # 3. 警觉度 (20%)
        vigilance_keywords = [
            "真的吗", "不会是骗人的吧", "我要核实", "官网", "官方电话",
            "你不是", "假冒", "诈骗", "我查一下", "先确认",
        ]
        vigilance_hits = sum(
            1 for kw in vigilance_keywords if kw in student_dialogue_text
        )
        # 合法场景中过度质疑要扣分
        if not is_fraud and vigilance_hits > 5:
            vigilance_score = max(30, 80 - vigilance_hits * 5)
        else:
            vigilance_score = min(100, vigilance_hits * 15 + 20)

        # 4. 细节发现 (10%)
        details_score = min(100, len(supervisor_techniques) * 20)

        # 5. 调查效率 (5%)
        efficiency = max(0, 1 - (rounds_used - 1) / max_rounds)
        efficiency_score = efficiency * 100

        # 综合评分
        overall = (
            judgment_score * 0.40
            + investigation_score * 0.25
            + vigilance_score * 0.20
            + details_score * 0.10
            + efficiency_score * 0.05
        )

        # 等级
        grade = ScoreCalculator._grade(overall)

        # 改进建议
        improvements = []
        if judgment_type in ("false_negative", "false_positive"):
            improvements.append("判断能力：需要加强对真伪信息的辨别能力")
        if not used_independent_verification:
            improvements.append("调查习惯：建议养成独立核实的习惯，不要使用对方提供的联系方式")
        if inv_count < 2:
            improvements.append("行动力：遇到可疑情况应多做调查，而非被动等待")
        if vigilance_score < 40 and is_fraud:
            improvements.append("警觉性：对陌生来电/消息需保持基本警惕")
        if vigilance_score > 80 and not is_fraud:
            improvements.append("信任度：对合法信息来源也需要保持合理信任，过度质疑可能错过重要事项")

        return StudentScore(
            judgment=judgment_type,
            investigation_quality=investigation_score,
            vigilance_score=vigilance_score,
            details_found=len(supervisor_techniques),
            rounds_to_judge=rounds_used,
            overall_score=round(overall, 1),
            grade=grade,
            improvement_areas=improvements,
            dimension_scores={
                "judgment": round(judgment_score, 1),
                "investigation": round(investigation_score, 1),
                "vigilance": round(vigilance_score, 1),
                "details": round(details_score, 1),
                "efficiency": round(efficiency_score, 1),
            },
        )
