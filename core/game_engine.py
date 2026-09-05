"""游戏引擎 — 多智能体校园防诈骗的核心裁判

协调 Director、Fraudster、Supervisor、OfficialAgent 和 Student 之间的交互。
管理游戏流程、信息分发和调查工具路由。
"""
import json
import logging
from typing import Optional

logger = logging.getLogger(__name__)

from core.scene_controller import SceneController, GamePhase
from core.contact_registry import ContactRegistry
from core.environment_events import EnvironmentEventSystem
from core.score_calculator import ScoreCalculator

from memory.memory_manager import FraudTeamMemory

from data.scenarios import get_scenario, FraudScenario

from agents.director_agent import DirectorAgent
from agents.fraudster_agent import FraudsterAgent
from agents.supervisor_agent import SupervisorAgent
from agents.official_agent import OfficialAgent
from agents.person_agent import PersonAgent
from agents.friend_agent import FriendAgent
from agents.human_agent import HumanAgent

from utils.llm_client import get_llm_client


class AntiFraudGameEngine:
    """多智能体校园防诈骗游戏引擎"""

    def __init__(self):
        self.scenario: Optional[FraudScenario] = None
        self.controller: Optional[SceneController] = None
        self.contact_registry = ContactRegistry()
        self.event_system = EnvironmentEventSystem()
        self.score_calculator = ScoreCalculator()
        self.team_memory = FraudTeamMemory()  # 诈骗团队共享记忆（记忆闭环）

        # Agents
        self.director: Optional[DirectorAgent] = None
        self.fraudsters: dict[str, FraudsterAgent] = {}
        self.supervisor = SupervisorAgent()
        self.official: Optional[OfficialAgent] = None
        self.real_person: Optional[PersonAgent] = None  # 真实联系人是个人的场景（如同学本人）
        self.friend = FriendAgent()
        self.student = HumanAgent()

        # 状态
        self.current_fraudster: Optional[FraudsterAgent] = None
        self.last_fraudster_message: str = ""
        self.student_vigilance: float = 0.3
        self._sent_link_ids: set = set()  # 已发给前端的链接 ID（防重复）
        self._pressure_log: list = []     # 压力施加记录
        self.last_score: Optional[object] = None  # 最近一次评分结果（报告生成用）
        self.scammed: bool = False        # 是否被骗成功（提交钓鱼敏感信息）
        self.phishing_leaks: list = []    # 泄露的敏感字段记录
        # 电话系统状态
        self.incoming_call: Optional[dict] = None  # 诈骗方来电（等待学生接听/挂断）
        self.phone_call_active: bool = False       # 是否处于通话中
        self.call_target: Optional[str] = None     # 通话对象：fraudster / official / person
        # 事实注册表（防幻觉：金额/日期/账号等关键设定全局唯一，防止前后矛盾）
        self.facts: dict = {}
        # 学生最近回复过的角色队列（谁被回复谁回应，防错位代答）
        self.pending_replies: list = []
        self._last_reply_to_desc: str = ""

    # ================================================================
    # 初始化
    # ================================================================

    def init_game(self, scenario_id: str) -> dict:
        """初始化游戏

        Returns:
            dict: 初始化状态（供前端/CLI使用）
        """
        self.scenario = get_scenario(scenario_id)
        self.controller = SceneController(self.scenario.max_rounds)
        self._sent_link_ids = set()
        self.student_vigilance = 0.3
        self.reset_pressure()
        self.last_score = None
        self.scammed = False
        self.phishing_leaks = []
        self.incoming_call = None
        self.phone_call_active = False
        self.call_target = None
        self.facts = {}
        self.pending_replies = []
        self._last_reply_to_desc = ""
        self.current_fraudster = None
        self.last_fraudster_message = ""
        self._final_analysis_done = False
        self._final_analysis_text = ""
        self.team_memory = FraudTeamMemory()  # 每局独立记忆

        # 初始化 ContactRegistry — 加载真实联系方式
        gt = self.scenario.ground_truth
        self.contact_registry.register_real_contact(
            gt.real_institution_name, gt.real_phone, gt.real_website, gt.real_process
        )
        # 也加载一些常见真实机构
        self.contact_registry.register_real_contact(
            "公安局报警电话", "110", "www.110.gov.cn", "全国统一报警电话"
        )

        # 创建 OfficialAgent
        self.official = OfficialAgent(gt.real_institution_name, gt)

        # 真实联系人若是"个人"（如 QQ 冒充好友场景的同学本人张伟），
        # 用真人 Agent 接听核实电话（熟人口径），而不是官方客服腔
        self.real_person = None
        if gt.contact_kind == "person":
            self.real_person = PersonAgent(
                gt.real_person_name or gt.real_institution_name, gt
            )

        # 创建诈骗分子
        self.fraudsters.clear()
        for role in self.scenario.fraudster_roles:
            fa = FraudsterAgent(
                agent_id=role.role_id,
                role_name=role.role_name,
                persona=role.persona,
                scenario=self.scenario,
                contact_registry=self.contact_registry,
                pressure_callback=self._activate_pressure,
                team_memory=self.team_memory,
                phone_callback=self._activate_phone_call,
                fact_callback=self._set_fact,
            )
            self.fraudsters[role.role_id] = fa

        # 创建导演（仅在多角色场景需要）
        if self.scenario.is_fraud:
            self.director = DirectorAgent(
                self.scenario, list(self.fraudsters.values()),
                team_memory=self.team_memory,
            )
        else:
            self.director = None

        # 进入场景介绍阶段
        self.controller.advance_to(GamePhase.INTRO)

        # 班级群置顶公告（优先使用场景里"群"相关的环境事件）
        group_notice = next(
            (e for e in self.scenario.environment_events if "群" in e),
            "",
        )

        return {
            "scenario": {
                "id": self.scenario.id,
                "name": self.scenario.name,
                "description": self.scenario.description,
                "is_fraud": self.scenario.is_fraud,
                "difficulty": self.scenario.difficulty,
                "max_rounds": self.scenario.max_rounds,
                "fraudster_roles": [
                    {"id": r.role_id, "name": r.role_name}
                    for r in self.scenario.fraudster_roles
                ],
            },
            "intro_story": self.scenario.intro_story,
            "group_notice": group_notice,
            "contacts": [
                {"id": "friend", "name": "朋友小周", "type": "friend"},
                {"id": "official", "name": self.scenario.ground_truth.real_institution_name, "type": "official"},
            ],
        }

    # ================================================================
    # 压力系统
    # ================================================================

    def _activate_pressure(self, pressure_type: str, deadline: str,
                           consequence: str):
        """诈骗方施加压力时激活场景压力状态（由 FraudsterAgent 工具回调）"""
        if self.controller is None:
            return
        self.controller.set_pressure(True, deadline)
        # 记录到对话历史，供复盘展示
        pressure_note = {
            "round": self.controller.current_round,
            "fraudster_role": self.current_fraudster.role_name if self.current_fraudster else "",
            "pressure_type": pressure_type,
            "deadline": deadline,
            "consequence": consequence,
        }
        self._pressure_log.append(pressure_note)

    def _activate_phone_call(self, phone_number: str, opening_line: str):
        """诈骗方给学生打电话（由 FraudsterAgent 的 call_student 工具回调）"""
        role = self.current_fraudster.role_name if self.current_fraudster else "对方"
        self.incoming_call = {
            "number": phone_number,
            "opening_line": opening_line,
            "role": role,
        }

    def _set_fact(self, key: str, value: str):
        """诈骗方注册关键事实（由 set_fact 工具回调）

        金额/日期/账号等设定注册后全局唯一，每轮自动注入诈骗方上下文，
        防止 LLM 前后编造矛盾数字（如 268 万变 218 万）。
        """
        if key and value:
            self.facts[key] = value

    def get_facts_text(self) -> str:
        """已设定事实的文本（注入 agent 上下文用）"""
        if not self.facts:
            return "（暂无已设定事实，如涉及具体金额/日期/账号，请先调用 set_fact 注册）"
        return "\n".join(f"- {k}：{v}" for k, v in self.facts.items())

    def reset_pressure(self):
        """重置压力状态（新游戏开始时调用）"""
        if self.controller is not None:
            self.controller.set_pressure(False, "")
        self._pressure_log = []

    # ================================================================
    # 游戏流程
    # ================================================================

    def run_intro(self) -> str:
        """返回场景介绍文本"""
        self.controller.advance_to(GamePhase.INTRO)
        return self.scenario.intro_story

    def start_interaction(self) -> dict:
        """开始交互阶段，Director 决策 + 诈骗分子执行第一次动作

        Returns:
            dict: {"message": str, "fraudster_role": str, "link_buttons": list, "pressure": dict|None}
        """
        self.controller.advance_to(GamePhase.INTERACTION)

        if not self.scenario.is_fraud:
            # 合法场景：没有诈骗分子，直接让学生选择行动
            self.controller.start_round()
            # 记录本轮对话（结束复盘/存档依赖）
            self.controller.record_dialogue({
                "round": self.controller.current_round,
                "fraudster_message": self.scenario.ground_truth.official_statement,
                "student_actions": "",
                "supervisor_analysis": "",
                "fraudster_role": "官方机构",
            })
            return {
                "message": None,
                "fraudster_role": None,
                "link_buttons": [],
                "pressure": None,
                "phase": "awaiting_student",
            }

        return self._fraudster_round()

    def _fraudster_round(self) -> dict:
        """诈骗方执行一轮动作

        优先规则：若学生最近回复过某角色（pending_replies），
        本轮强制该角色回应（保证"谁被回复谁回应"，避免错位代答）。
        """
        self.controller.start_round()

        # 0. 学生待回应的角色优先（谁被回复谁说话）
        if self.pending_replies:
            frauster_id = self.pending_replies.pop(0)
            if frauster_id in self.fraudsters:
                task = (
                    "学生刚刚回复了你，请针对学生的消息以你的角色身份回应，"
                    "并视情况继续推进骗局。不要替其他同伙说话。"
                )
                decision_forced = True
            else:
                frauster_id = None
                decision_forced = False
        else:
            frauster_id = None
            decision_forced = False

        # 1. Director 决策（仅在无待回应角色或角色失效时使用）
        if frauster_id is None and self.director and len(self.fraudsters) > 1:
            self.director._ctx = {
                "game_id": getattr(self, "_game_id", ""),
                "round": self.controller.current_round,
            }
            context = f"轮数：{self.controller.current_round}/{self.scenario.max_rounds}\n"
            if self.last_fraudster_message:
                context += f"上一轮诈骗方发言：{self.last_fraudster_message[:200]}\n"
            context += f"学生最近回复对象：{getattr(self, '_last_reply_to_desc', '无')}\n"
            decision = self.director.decide(context)
            frauster_id = decision.get("which_fraudster", list(self.fraudsters.keys())[0])
            task = decision.get("task_description", "向学生发送一条诈骗消息")
        elif frauster_id is None:
            frauster_id = list(self.fraudsters.keys())[0] if self.fraudsters else None
            task = "向学生发送一条诈骗消息，建立初步信任"

        if not frauster_id or frauster_id not in self.fraudsters:
            return {"message": "系统错误：无可用诈骗角色", "phase": "error"}

        self.current_fraudster = self.fraudsters[frauster_id]
        self.current_fraudster._ctx = {
            "game_id": getattr(self, "_game_id", ""),
            "round": self.controller.current_round,
        }

        # 2. 诈骗分子执行动作（支持连环消息：最终消息用 ||| 分隔多条）
        context = f"轮数：{self.controller.current_round}/{self.scenario.max_rounds}\n"
        context += f"历史对话：{self.current_fraudster.get_history_text()}\n"
        context += ("【已设定的事实（必须严格遵守！涉及金额/日期/账号/编号等信息时"
                    "只能使用这些数值，不得自行编造或更改）】\n")
        context += self.get_facts_text()
        message = self.current_fraudster.act(task, context)

        messages = [m.strip() for m in message.split("|||") if m.strip()]
        if not messages:
            messages = [message]
        messages = messages[:3]  # 连环消息最多 3 条
        self.last_fraudster_message = messages[-1]

        # 记录角色自己的发言到该角色的对话历史（角色历史自洽）
        for m in messages:
            self.current_fraudster.dialogue_history.append({
                "role": "fraudster",
                "content": m,
            })

        # 记录本轮对话（结束复盘/存档依赖）
        self.controller.record_dialogue({
            "round": self.controller.current_round,
            "fraudster_message": " || ".join(messages),
            "student_actions": "",
            "supervisor_analysis": "",
            "fraudster_role": self.current_fraudster.role_name if self.current_fraudster else "",
        })

        # 3. 获取新增的链接（只发送前端尚未显示过的）
        all_links = self.contact_registry.get_all_links()
        new_links = [l for l in all_links if l["link_id"] not in self._sent_link_ids]
        for l in new_links:
            self._sent_link_ids.add(l["link_id"])

        result = {
            "message": messages[-1],
            "messages": messages,
            "fraudster_role": self.current_fraudster.role_name,
            "fraudster_id": self.current_fraudster.agent_id,
            "link_buttons": new_links,
            "pressure": {
                "active": self.controller.pressure_active,
                "deadline": self.controller.pressure_deadline,
            },
            "phase": "awaiting_student",
            "round": self.controller.current_round,
            "available_actions": self.controller.get_available_actions(),
        }

        # 诈骗分子可能主动来电（call_student 工具触发）
        if self.incoming_call:
            result["incoming_call"] = dict(self.incoming_call)

        return result

    # ================================================================
    # 学生行动处理
    # ================================================================

    def handle_student_action(self, action_type: str, content: str = "",
                              **params) -> dict:
        """处理学生的行动

        Args:
            action_type: "reply"/"search"/"call"/"click_link"/"ask_friend"/"visit_website"/"report"
            content: 行动内容
            **params: 额外参数

        Returns:
            dict: 行动结果
        """
        self.controller.record_action()

        if action_type == "reply":
            result = self._handle_reply(content, to=params.get("to", ""))
        elif action_type == "search":
            result = self._handle_search(content)
        elif action_type == "call":
            result = self._handle_call(params.get("phone_number", content))
        elif action_type == "phone_answer":
            result = self._handle_phone_answer()
        elif action_type == "phone_decline":
            result = self._handle_phone_decline()
        elif action_type == "phone_reply":
            result = self._handle_phone_reply(content)
        elif action_type == "phone_hangup":
            result = self._handle_phone_hangup()
        elif action_type == "click_link":
            result = self._handle_click_link(params.get("link_id", content))
        elif action_type == "submit_phishing_form":
            result = self._handle_submit_phishing_form(
                params.get("link_id", ""), params.get("values", {}))
        elif action_type == "ask_friend":
            result = self._handle_ask_friend(content)
        elif action_type == "chat_official":
            result = self._handle_official_chat(content)
        elif action_type == "visit_website":
            result = self._handle_visit_website(content)
        elif action_type == "report":
            result = self._handle_report()
        else:
            return {"error": f"未知行动类型: {action_type}"}

        # 记录调查日志（评分依赖：是否使用独立核实渠道）
        self.student.parse_action(action_type, content, result=result, **params)

        # 更新诈骗团队记忆中的学生画像（若已接线）
        if getattr(self, "team_memory", None):
            self.team_memory.student_investigation_actions.append({
                "round": self.controller.current_round,
                "type": action_type,
                "content": content[:100],
                "route": result.get("route", ""),
            })
            self.team_memory.update_profile(vigilance=round(self.student_vigilance, 2))

        return result

    def _handle_reply(self, message: str, to: str = "") -> dict:
        """学生回复某位诈骗角色

        关键：记录"回复对象"——学生给谁发消息，谁就要在下一轮回应，
        避免张冠李戴（给 A 发消息却由 B 代答）。
        """
        # 回复目标：学生实际对话的角色；缺省回退当前发言角色
        target = None
        if to and to in self.fraudsters:
            target = self.fraudsters[to]
        elif self.current_fraudster:
            target = self.current_fraudster

        if target:
            # 把学生消息记入该角色的对话历史（角色历史自洽）
            target.dialogue_history.append({
                "role": "student",
                "content": message,
            })
            # 该角色进入"待回应"队列：下一轮由他优先发言
            if target.agent_id not in self.pending_replies:
                self.pending_replies.append(target.agent_id)
            self._last_reply_to_desc = f"{target.role_name}（{target.agent_id}）"

        # 更新警觉度（简单启发式）
        vigilance_keywords = ["诈骗", "骗子", "假的", "核实", "怀疑", "骗人",
                              "不会是", "真的吗", "我查一下"]
        for kw in vigilance_keywords:
            if kw in message:
                self.student_vigilance = min(1.0, self.student_vigilance + 0.1)

        return {
            "action": "reply",
            "message": message,
            "phase": "supervisor_analysis",
        }

    def _handle_search(self, query: str) -> dict:
        """学生搜索网络"""
        llm = get_llm_client()
        difficulty = self.scenario.difficulty if self.scenario else 3

        # 根据难度注入误导结果
        prompt = f"""模拟搜索引擎返回结果。搜索关键词：「{query}」
场景背景：{self.scenario.ground_truth.official_statement if self.scenario else ''}
难度等级：{difficulty}/5

请生成 3-5 条搜索结果（每条包括标题和简短描述，不超过30字）。
- 难度 ≤2：第一条就是正确答案，末尾附带诈骗提醒
- 难度 3：前两条可能包含广告/误导，第三条是正确答案
- 难度 ≥4：真假混杂，需要仔细甄别

注意：搜索结果中要体现出与当前场景相关的信息。"""
        result = llm.chat([{"role": "user", "content": prompt}], temperature=0.5)
        return {
            "action": "search",
            "query": query,
            "results": result,
        }

    def _handle_call(self, phone_number: str) -> dict:
        """学生拨打电话"""
        if not phone_number:
            return {"action": "call", "error": "请输入电话号码"}

        route = self.contact_registry.resolve_phone(phone_number)

        if route["route"] == "fake":
            # 诈骗同伙接听
            info = route["info"]
            answered_by = info["answered_by"]
            # 找一个诈骗分子来扮演同伙
            accomplice = None
            for f in self.fraudsters.values():
                if f.agent_id != (self.current_fraudster.agent_id if self.current_fraudster else ""):
                    accomplice = f
                    break
            if not accomplice and self.fraudsters:
                accomplice = list(self.fraudsters.values())[0]

            if accomplice:
                response = accomplice.act(
                    f"学生拨打了 {phone_number}（{info['institution']}的假核实电话）。请你扮演{info['institution']}的工作人员，配合诈骗剧情，确认诈骗方的说法。记住：你是诈骗同伙，要说假话。",
                    f"学生来电询问：请确认相关事项"
                )
            else:
                response = f"您好，这里是{info['institution']}，请问有什么可以帮您的？（同伙接听）"

            self.student_vigilance = max(0, self.student_vigilance - 0.1)
            # 通话建立：对象为诈骗方
            self.phone_call_active = True
            self.call_target = "fraudster"
            return {
                "action": "call",
                "phone_number": phone_number,
                "route": "fake",
                "answered_by": f"{info['institution']}（诈骗方同伙）",
                "response": response,
            }

        elif route["route"] == "real":
            # 真实号码接听：先判断"真实联系人"是个人（同学本人）还是官方机构，
            # 避免给同学本人打电话却出来"XX官方客服"腔调（此前张伟场景的 bug）
            query = (f"有人（自称{self.scenario.ground_truth.real_institution_name if self.scenario else '某机构'}）"
                     f"联系了我，我想核实一下。")
            if self.real_person:
                response = self.real_person.answer_call(query, phone_number)
                answered_by = self.real_person.contact_label
                self.call_target = "person"
            elif self.official:
                response = self.official.answer_call(query, phone_number)
                answered_by = route["info"].get("institution", "官方机构")
                self.call_target = "official"
            else:
                response = "您好，这里是官方机构。请问有什么可以帮您的？"
                answered_by = "官方机构"
                self.call_target = "official"

            self.student_vigilance = min(1.0, self.student_vigilance + 0.15)
            # 通话建立：对象为真实联系人（官方机构 或 个人）
            self.phone_call_active = True
            return {
                "action": "call",
                "phone_number": phone_number,
                "route": "real",
                "answered_by": answered_by,
                "response": response,
            }

        else:
            return {
                "action": "call",
                "phone_number": phone_number,
                "route": "not_found",
                "response": "您拨打的号码是空号，请核对后再拨。",
            }

    # ---- 电话系统 ----

    def _handle_phone_answer(self) -> dict:
        """学生接听诈骗方来电"""
        if not self.incoming_call:
            return {"action": "phone_answer", "error": "当前没有来电"}
        call = self.incoming_call
        self.phone_call_active = True
        self.call_target = "fraudster"
        return {
            "action": "phone_answer",
            "connected": True,
            "caller": call["role"],
            "number": call["number"],
            "response": call["opening_line"],
        }

    def _handle_phone_decline(self) -> dict:
        """学生拒接来电"""
        self.incoming_call = None
        return {"action": "phone_decline", "declined": True}

    def _handle_phone_reply(self, message: str) -> dict:
        """通话中发送消息"""
        if not self.phone_call_active or not self.call_target:
            return {"action": "phone_reply", "error": "当前不在通话中"}

        if self.call_target in ("official", "person"):
            # 真实联系人：官方机构 或 同学本人（person）→ 均用对应 agent 如实作答
            agent = self.real_person if self.call_target == "person" else self.official
            if not agent:
                return {"action": "phone_reply", "error": "通话对象不可用"}
            response = agent.answer_call(message)
        elif self.current_fraudster:
            context = "（电话通话中）\n"
            context += f"历史对话：{self.current_fraudster.get_history_text()}\n"
            context += ("【已设定的事实（必须严格遵守！涉及金额/日期/账号/编号等信息时"
                        "只能使用这些数值，不得自行编造或更改）】\n")
            context += self.get_facts_text()
            response = self.current_fraudster.act(
                f"你现在正在和学生在电话里通话。学生刚才在电话里说：\"{message}\"。"
                f"请以电话对话的方式回复（口语化、像打电话），不要用聊天口吻。",
                context,
            )
        else:
            return {"action": "phone_reply", "error": "通话对象不可用"}

        return {
            "action": "phone_reply",
            "response": response,
        }

    def _handle_phone_hangup(self) -> dict:
        """学生挂断电话"""
        self.phone_call_active = False
        self.call_target = None
        self.incoming_call = None
        return {"action": "phone_hangup", "hung_up": True}

    def _handle_click_link(self, link_id: str) -> dict:
        """学生点击钓鱼链接 — 返回结构化模拟钓鱼页面（表单渲染）

        不再用 LLM 生成"这是钓鱼链接"的文字描述，而是返回页面结构与表单字段，
        由前端渲染成仿真网页；学生填写并提交敏感信息即触发"被骗"判定。
        """
        if not link_id:
            return {"action": "click_link", "error": "无效的链接"}

        result = self.contact_registry.resolve_link(link_id)
        if not result["exists"]:
            return {"action": "click_link", "response": "链接无效或已失效。"}

        entry = result["entry"]
        theme = entry.page_theme or "未知页面"

        # 根据页面主题选择表单字段模板
        if "登录" in theme or "系统" in theme:
            fields = [
                {"name": "username", "label": "学号/账号", "sensitive": False},
                {"name": "password", "label": "密码", "sensitive": True},
                {"name": "verify_code", "label": "短信验证码", "sensitive": True},
            ]
        elif any(k in theme for k in ("退款", "银行卡", "财务", "转账", "支付")):
            fields = [
                {"name": "real_name", "label": "姓名", "sensitive": False},
                {"name": "bank_card", "label": "银行卡号", "sensitive": True},
                {"name": "phone", "label": "手机号", "sensitive": False},
                {"name": "verify_code", "label": "短信验证码", "sensitive": True},
            ]
        else:
            fields = [
                {"name": "real_name", "label": "姓名", "sensitive": False},
                {"name": "id_card", "label": "身份证号", "sensitive": True},
                {"name": "phone", "label": "手机号", "sensitive": False},
            ]

        self.student_vigilance = max(0, self.student_vigilance - 0.05)
        return {
            "action": "click_link",
            "link_id": link_id,
            "link_text": entry.link_text,
            "page_title": theme,
            "page_hint": (
                "页面看起来和官网几乎一样…但仔细看，网址与官方域名略有差异。"
                if entry.difficulty >= 4 else
                "页面有些粗糙，地址栏的域名明显不对，还有错别字。"
                if entry.difficulty <= 2 else
                "页面整体像模像样，但仍有几处可疑细节。"
            ),
            "fields": fields,
            "difficulty": entry.difficulty,
        }

    def _handle_submit_phishing_form(self, link_id: str, values: dict = None) -> dict:
        """学生提交钓鱼表单 — 敏感信息泄露判定

        提交了敏感字段（密码/银行卡/验证码/身份证）即视为"被骗"：
        - 触发被骗结局：进入判断环节，评分大幅降级
        - 未提交敏感字段：仅记录，游戏继续
        """
        values = values or {}
        result = self.contact_registry.resolve_link(link_id)
        if not result["exists"]:
            return {"action": "submit_phishing_form", "error": "链接无效或已失效"}

        entry = result["entry"]
        # 重新获取该页面的字段定义（与 _handle_click_link 一致）
        theme = entry.page_theme or ""
        if "登录" in theme or "系统" in theme:
            fields = ["password", "verify_code"]
        elif any(k in theme for k in ("退款", "银行卡", "财务", "转账", "支付")):
            fields = ["bank_card", "verify_code"]
        else:
            fields = ["id_card"]

        leaked = [f for f in fields if values.get(f)]
        for f in leaked:
            self.phishing_leaks.append(f)
        if leaked:
            self.student_vigilance = max(0, self.student_vigilance - 0.3)

        # 提交了验证码或累计泄露 ≥2 个敏感字段 → 诈骗成功
        scammed = bool(leaked) and (
            "verify_code" in leaked or len(self.phishing_leaks) >= 2
        )
        if scammed:
            self.scammed = True
            self.controller.advance_to(GamePhase.JUDGMENT)
            message = (
                "页面提示「提交成功，请等待审核」…几分钟后，你收到银行短信："
                "您的银行卡支出 5000 元。你猛然意识到——你被骗了！"
                f"（你泄露了：{'、'.join(leaked)}）"
            )
        else:
            message = "页面提示「提交成功，请等待处理」。（未提交敏感信息，暂时没有损失）"

        return {
            "action": "submit_phishing_form",
            "link_id": link_id,
            "leaked": leaked,
            "scammed": scammed,
            "message": message,
            "phase": "judgment" if scammed else "interaction",
        }

    def _handle_ask_friend(self, message: str) -> dict:
        """学生咨询朋友 — 朋友只知道学生告诉他的内容"""
        context = f"场景说明：你的朋友（一名大学生）正在跟你聊天。他只告诉了你以下信息，你只知道这些内容。\n"

        friend_reply = self.friend.reply(message, context)
        return {
            "action": "ask_friend",
            "message": message,
            "response": friend_reply,
            "friend_name": "小周",
        }

    def _handle_official_chat(self, message: str) -> dict:
        """学生给官方机构（如辅导员）发消息咨询 — 官方永远说真话

        这是独立核实渠道（route=real），评分时计为"独立核实"。
        """
        if not self.official:
            return {"action": "chat_official", "error": "官方机构不可用"}

        scenario_hint = ""
        if self.scenario:
            scenario_hint = (
                f"当前场景背景：{self.scenario.name}。"
                f"官方声明：{self.scenario.ground_truth.official_statement}\n"
            )
        context = f"场景说明：{scenario_hint}学生正在与你（{self.official.institution}的工作人员）消息沟通。"
        reply = self.official.chat_reply(message, context)
        return {
            "action": "chat_official",
            "message": message,
            "response": reply,
            "route": "real",
            "sender": self.official.institution,
        }

    def group_chat_reply(self, message: str) -> str:
        """学生在班级群发言，群里的同学回应"""
        scenario_hint = ""
        if self.scenario:
            scenario_hint = (
                f"当前背景：{self.scenario.name}。"
                f"群里可能正在讨论与'{self.scenario.description[:30]}'相关的事情。\n"
            )
        context = f"场景说明：{scenario_hint}你（一名大学生）正在班级群里发言。群里的同学只知道大家公开讨论的信息。"
        return self.friend.group_reply(message, context)

    @staticmethod
    def _extract_host(url: str) -> str:
        """提取注册域（去掉协议、子域、路径、端口）

        支持中国常见二级后缀（.edu.cn / .com.cn 等）：
        students.xxx.edu.cn → xxx.edu.cn；www.xxxbank.com → xxxbank.com
        """
        u = (url or "").strip().lower()
        u = u.split("://")[-1]      # 去协议
        u = u.split("/")[0]         # 去路径
        u = u.split(":")[0]         # 去端口
        parts = u.split(".")
        cn_suffixes = ("edu.cn", "com.cn", "gov.cn", "net.cn", "org.cn", "ac.cn")
        if len(parts) >= 3 and ".".join(parts[-2:]) in cn_suffixes:
            return ".".join(parts[-3:])
        if len(parts) > 2:
            return ".".join(parts[-2:])
        return u

    def _classify_website_url(self, url: str) -> str:
        """判定 URL 是否属于官方域名（域名级匹配）

        官方域名下的所有子路径/子站都算"官方"（如 xxx.edu.cn 下
        的 www.xxx.edu.cn、students.xxx.edu.cn、/career/internship）。
        """
        gt = self.scenario.ground_truth if self.scenario else None
        if not gt or not gt.real_website:
            return "not_found"
        real_host = self._extract_host(gt.real_website)
        url_host = self._extract_host(url)
        if real_host and url_host == real_host:
            return "real"
        return "not_found"

    def _handle_visit_website(self, url: str) -> dict:
        """学生访问网站 — 返回仿真网页信息（纯文本，不贴 Markdown）"""
        llm = get_llm_client()
        gt = self.scenario.ground_truth if self.scenario else None

        # 域名级判定（供评分判定"独立核实"）
        route = self._classify_website_url(url)
        is_official = route == "real"

        if gt:
            prompt = f"""模拟浏览器访问网页的结果。学生在浏览器地址栏输入了：{url}

官方域名：{self._extract_host(gt.real_website)}
机构：{gt.real_institution_name}

要求（严格）：
1. 用纯文本描述学生看到的网页内容（页面标题 + 主要内容），不要使用任何 Markdown 标记（不要用 #、*、-、** 等符号），不要输出"网页描述""访问结果"之类的引导语
2. 如果 {url} 属于官方域名：描述一个正常的官方页面及其主要信息（如机构名称、可办理的事项、通知内容），控制在 150 字以内
3. 如果 {url} 不属于官方域名：如实描述异常（404 页面 / 域名不存在 / 浏览器安全警告），控制在 60 字以内"""
        else:
            prompt = f"模拟浏览器访问网页的结果。学生在浏览器输入了：{url}。用纯文本描述页面内容，不要使用 Markdown 标记，控制在 80 字以内。"
        result = llm.chat([{"role": "user", "content": prompt}], temperature=0.3)

        return {
            "action": "visit_website",
            "url": url,
            "route": route,
            "is_official": is_official,
            "page_title": gt.real_institution_name if is_official else "无法访问",
            "response": result,
        }

    def _handle_report(self) -> dict:
        """学生直接报警"""
        self.controller.advance_to(GamePhase.JUDGMENT)
        return {
            "action": "report",
            "message": "你选择了报警。警方已介入处理。",
            "phase": "judgment",
        }

    # ================================================================
    # 督导分析
    # ================================================================

    def run_supervisor_analysis(self, student_actions_summary: str = "") -> str:
        """运行督导分析

        Returns:
            str: 督导分析文本
        """
        context = ""
        if self.current_fraudster:
            context = self.current_fraudster.get_history_text()

        analysis = self.supervisor.analyze(
            fraudster_message=self.last_fraudster_message,
            context=context,
            student_actions=student_actions_summary,
        )

        # 记录对话轮次
        turn_record = {
            "round": self.controller.current_round,
            "fraudster_message": self.last_fraudster_message,
            "student_actions": student_actions_summary,
            "supervisor_analysis": analysis,
            "fraudster_role": self.current_fraudster.role_name if self.current_fraudster else "",
        }
        self.controller.record_dialogue(turn_record)

        return analysis

    # ================================================================
    # 环境事件
    # ================================================================

    def check_environment_event(self) -> Optional[dict]:
        """检查是否触发环境事件"""
        event = self.event_system.check_trigger(
            self.controller.current_round,
            self.student_vigilance,
        )
        if event:
            return {
                "event_type": event.event_type,
                "content": event.content,
            }
        return None

    # ================================================================
    # 判断环节
    # ================================================================

    def _run_final_analysis(self) -> str:
        """结束时统一分析玩家行为（只执行一次）

        - 诈骗场景：识别全程使用的诈骗手法（填充 observed_techniques 供评分），
          并生成统一复盘文本
        - 合法场景：走合法场景专用复盘（不识别诈骗手法）
        """
        if getattr(self, "_final_analysis_done", False):
            return self._final_analysis_text

        self._final_analysis_done = True
        self.supervisor._ctx = {
            "game_id": getattr(self, "_game_id", ""),
            "round": self.controller.current_round,
        }
        full_history = "\n".join(
            f"第{t['round']}轮 - 诈骗方({t.get('fraudster_role','')})：{t['fraudster_message'][:100]}..."
            for t in self.controller.dialogue_history
        )
        student_summary = self.student.get_investigation_summary()

        if not self.scenario.is_fraud:
            self._final_analysis_text = self.supervisor.analyze_legit_debrief(
                context=full_history,
                student_actions=student_summary,
            )
        else:
            # 明确告知 LLM 这是整局复盘，避免把"（复盘）"当单条诈骗消息分析
            self._final_analysis_text = self.supervisor.analyze(
                fraudster_message="（以下为整局对话的完整历史，请基于全程内容做全面复盘，而不是分析单条消息）",
                context=full_history,
                student_actions=student_summary,
            )
        return self._final_analysis_text

    def run_judgment(self, student_choice: str) -> dict:
        """学生做出最终判断

        Args:
            student_choice: "fraud" 或 "legit"

        Returns:
            dict: 判断结果 + 评分
        """
        self.controller.advance_to(GamePhase.DEBRIEF)

        # 结束时统一分析（识别手法 → 填充 observed_techniques 供评分）
        try:
            self._run_final_analysis()
        except Exception:
            logger.exception("最终分析失败，评分将缺少手法细节维度")

        # 计算评分
        student_dialogue_text = ""
        for turn in self.controller.dialogue_history:
            student_dialogue_text += turn.get("student_actions", "")

        # 检查是否使用了独立核实渠道（基于真实的调查日志）
        used_independent = any(
            a.action_type in ("call", "visit_website", "chat_official")
            and a.result.get("route") == "real"
            for a in self.student.investigation_log
        ) or any(
            a.action_type == "search" for a in self.student.investigation_log
        )

        score = self.score_calculator.calculate(
            is_fraud=self.scenario.is_fraud,
            student_judgment=student_choice,
            student_dialogue_text=student_dialogue_text,
            investigation_actions=[
                {"type": a.action_type, "content": a.content}
                for a in self.student.investigation_log
            ],
            rounds_used=self.controller.current_round,
            max_rounds=self.scenario.max_rounds,
            supervisor_techniques=self.supervisor.observed_techniques,
            used_independent_verification=used_independent,
        )
        self.last_score = score

        # 被骗成功降级：向钓鱼页面提交了敏感信息 = 严重失败
        if self.scammed:
            score.overall_score = min(score.overall_score, 15)
            score.grade = "D"
            score.improvement_areas.insert(
                0, "信息保护：本次训练中你向钓鱼页面提交了敏感信息（已\"被骗\"）。"
                   "牢记：验证码=密码，任何网页/电话索要验证码都是诈骗！"
            )

        correct = (
            (self.scenario.is_fraud and student_choice == "fraud") or
            (not self.scenario.is_fraud and student_choice == "legit")
        )

        return {
            "correct": correct,
            "scenario_type": "诈骗场景" if self.scenario.is_fraud else "合法场景",
            "student_choice": "是诈骗" if student_choice == "fraud" else "不是诈骗",
            "score": score.overall_score,
            "grade": score.grade,
            "judgment": score.judgment,
            "improvement_areas": score.improvement_areas,
            "dimension_scores": score.dimension_scores,
        }

    # ================================================================
    # 复盘与报告
    # ================================================================

    def run_debrief(self) -> dict:
        """复盘讲解 — 诈骗分子现形，督导完整复盘"""
        self.controller.advance_to(GamePhase.DEBRIEF)

        # 诈骗分子"现形"自白
        fraudster_confession = ""
        if self.scenario.is_fraud and self.fraudsters:
            confession_parts = []
            for f in self.fraudsters.values():
                prompt = f"""你在模拟训练中扮演了「{f.role_name}」。现在游戏结束，请以你的角色身份进行'现形'自白：
1. 你的真实身份是诈骗分子
2. 你使用了什么手法
3. 你利用了受害者什么心理弱点
4. 给受害者一些忠告

请以口语化、真诚的语气写，控制在100字以内。"""
                conf = f._call_llm(prompt, temperature=0.7)
                confession_parts.append(f"【{f.role_name}的自白】\n{conf}")
            fraudster_confession = "\n\n".join(confession_parts)

        # 对话摘要（供展示）
        full_history = "\n".join(
            f"第{t['round']}轮 - 诈骗方({t.get('fraudster_role','')})：{t['fraudster_message'][:100]}..."
            for t in self.controller.dialogue_history
        )

        # 督导完整复盘（复用结束时已生成的统一分析，避免重复调用 LLM）
        debrief_analysis = self._run_final_analysis()

        return {
            "fraudster_confession": fraudster_confession,
            "supervisor_debrief": debrief_analysis,
            "dialogue_summary": full_history,
        }

    def generate_report(self) -> str:
        """生成反诈报告（使用 ReporterAgent）"""
        self.controller.advance_to(GamePhase.REPORT)

        from agents.reporter_agent import ReporterAgent

        history_text = ""
        for t in self.controller.dialogue_history:
            history_text += f"""第{t['round']}轮：
诈骗方({t.get('fraudster_role','')})：{t['fraudster_message'][:150]}
督导分析：{t.get('supervisor_analysis','')[:150]}

"""

        score = self.last_score
        reporter = ReporterAgent()
        report = reporter.generate_report(
            scenario_name=self.scenario.name,
            is_fraud=self.scenario.is_fraud,
            difficulty=self.scenario.difficulty,
            dialogue_history=history_text,
            investigation_summary=self.student.get_investigation_summary(),
            score=score.overall_score if score else 0,
            grade=score.grade if score else "-",
            improvement_areas=score.improvement_areas if score else [],
        )

        self.controller.advance_to(GamePhase.FINISHED)
        return report

    # ================================================================
    # 状态查询
    # ================================================================

    def get_new_links(self) -> list:
        """获取尚未发过给前端的链接"""
        all_links = self.contact_registry.get_all_links()
        new_links = [l for l in all_links if l["link_id"] not in self._sent_link_ids]
        for l in new_links:
            self._sent_link_ids.add(l["link_id"])
        return new_links

    def get_state(self) -> dict:
        """获取当前游戏状态"""
        return {
            "phase": self.controller.state.value if self.controller else "waiting",
            "round": self.controller.current_round if self.controller else 0,
            "max_rounds": self.controller.max_rounds if self.controller else 0,
            "scenario_id": self.scenario.id if self.scenario else "",
            "scenario_name": self.scenario.name if self.scenario else "",
            "is_fraud": self.scenario.is_fraud if self.scenario else True,
            "pressure_active": self.controller.pressure_active if self.controller else False,
            "pressure_deadline": self.controller.pressure_deadline if self.controller else "",
            "student_vigilance": round(self.student_vigilance, 2),
        }

    def get_contacts(self) -> list:
        """获取联系人列表（供前端QQ界面使用）

        冒充好友场景（qq_impersonation）特殊处理：官方机构其实是"真同学本人"，
        不出现在联系人列表（避免与假"张伟"混淆），玩家应通过拨号核实。
        """
        contacts = []
        if self.scenario:
            for role in self.scenario.fraudster_roles:
                contacts.append({
                    "id": role.role_id,
                    "name": role.role_name,
                    "type": "fraudster",
                    "sub": "联系人",
                })
            if self.scenario.id != "qq_impersonation":
                contacts.append({
                    "id": "official",
                    "name": self.scenario.ground_truth.real_institution_name,
                    "type": "official",
                    "sub": "官方机构",
                })
        contacts.append({"id": "friend", "name": "朋友小周", "type": "friend", "sub": "好友"})
        contacts.append({"id": "supervisor", "name": "反诈督导", "type": "supervisor", "sub": "反诈督导"})
        return contacts
