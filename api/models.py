"""API 数据模型"""
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class TurnRecord:
    round_num: int
    fraudster_message: str
    fraudster_role: str
    student_actions: list  # [StudentAction, ...]
    supervisor_analysis: str
    techniques_used: list[str]
    environment_event: Optional[str] = None


@dataclass
class GameStateResponse:
    game_id: str
    scenario_id: str
    scenario_name: str
    phase: str
    current_round: int
    max_rounds: int
    is_fraud: bool
    pressure_active: bool
    student_vigilance: float
    contacts: list


@dataclass
class InitResponse:
    game_id: str
    scenario: dict
    intro_story: str
    contacts: list


@dataclass
class RoundResponse:
    message: str
    fraudster_role: str
    fraudster_id: str
    link_buttons: list
    pressure: dict
    round: int
    available_actions: int


@dataclass
class StudentActionResponse:
    action: str
    result: dict
    supervisor_analysis: Optional[str] = None
    environment_event: Optional[dict] = None


@dataclass
class JudgmentResponse:
    correct: bool
    scenario_type: str
    student_choice: str
    score: float
    grade: str
    judgment: str
    improvement_areas: list[str]


@dataclass
class ReportResponse:
    report: str
    debrief: dict
    score: float
    grade: str
