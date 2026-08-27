"""游戏引擎 — 多智能体校园防诈骗的核心裁判

协调 Director、Fraudster、Supervisor、OfficialAgent 和 Student 之间的交互。
管理游戏流程、信息分发和调查工具路由。
"""
import json
from typing import Optional

from core.scene_controller import SceneController, GamePhase
from core.contact_registry import ContactRegistry
from core.environment_events import EnvironmentEventSystem
from core.score_calculator import ScoreCalculator

from data.scenarios import get_scenario, FraudScenario

from agents.director_agent import DirectorAgent
from agents.fraudster_agent import FraudsterAgent
from agents.supervisor_agent import SupervisorAgent
from agents.official_agent import OfficialAgent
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

        # Agents
        self.director: Optional[DirectorAgent] = None
        self.fraudsters: dict[str, FraudsterAgent] = {}
        self.supervisor = SupervisorAgent()
        self.official: Optional[OfficialAgent] = None
        self.friend = FriendAgent()
        self.student = HumanAgent()

        # 状态
        self.current_fraudster: Optional[FraudsterAgent] = None
        self.last_fraudster_message: str = ""
        self.student_vigilance: float = 0.3
        self._sent_link_ids: set = set()  # 已发给前端的链接 ID（防重复）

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

        # 创建诈骗分子
        self.fraudsters.clear()
        for role in self.scenario.fraudster_roles:
            fa = FraudsterAgent(
                agent_id=role.role_id,
                role_name=role.role_name,
                persona=role.persona,
                scenario=self.scenario,
                contact_registry=self.contact_registry,
            )
            self.fraudsters[role.role_id] = fa

        # 创建导演（仅在多角色场景需要）
        if self.scenario.is_fraud:
            self.director = DirectorAgent(self.scenario, list(self.fraudsters.values()))
        else:
            self.director = None

        # 进入场景介绍阶段
        self.controller.advance_to(GamePhase.INTRO)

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
            "contacts": [
                {"id": "friend", "name": "朋友小周", "type": "friend"},
                {"id": "official", "name": self.scenario.ground_truth.real_institution_name, "type": "official"},
            ],
        }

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
            return {
                "message": None,
                "fraudster_role": None,
                "link_buttons": [],
                "pressure": None,
                "phase": "awaiting_student",
            }

        return self._fraudster_round()

    def _fraudster_round(self) -> dict:
        """诈骗方执行一轮动作"""
        self.controller.start_round()

        # 1. Director 决策（如果有导演）
        if self.director and len(self.fraudsters) > 1:
            context = f"轮数：{self.controller.current_round}/{self.scenario.max_rounds}\n"
            if self.last_fraudster_message:
                context += f"上一轮诈骗方发言：{self.last_fraudster_message[:200]}\n"
            decision = self.director.decide(context)
            frauster_id = decision.get("which_fraudster", list(self.fraudsters.keys())[0])
            task = decision.get("task_description", "向学生发送一条诈骗消息")
        else:
            frauster_id = list(self.fraudsters.keys())[0] if self.fraudsters else None
            task = "向学生发送一条诈骗消息，建立初步信任"

        if not frauster_id or frauster_id not in self.fraudsters:
            return {"message": "系统错误：无可用诈骗角色", "phase": "error"}

        self.current_fraudster = self.fraudsters[frauster_id]

        # 2. 诈骗分子执行动作
        context = f"轮数：{self.controller.current_round}/{self.scenario.max_rounds}\n"
        context += f"历史对话：{self.current_fraudster.get_history_text()}"
        message = self.current_fraudster.act(task, context)

        self.last_fraudster_message = message

        # 3. 获取新增的链接（只发送前端尚未显示过的）
        all_links = self.contact_registry.get_all_links()
        new_links = [l for l in all_links if l["link_id"] not in self._sent_link_ids]
        for l in new_links:
            self._sent_link_ids.add(l["link_id"])

        return {
            "message": message,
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
            return self._handle_reply(content)
        elif action_type == "search":
            return self._handle_search(content)
        elif action_type == "call":
            return self._handle_call(params.get("phone_number", content))
        elif action_type == "click_link":
            return self._handle_click_link(params.get("link_id", content))
        elif action_type == "ask_friend":
            return self._handle_ask_friend(content)
        elif action_type == "visit_website":
            return self._handle_visit_website(content)
        elif action_type == "report":
            return self._handle_report()
        else:
            return {"error": f"未知行动类型: {action_type}"}

    def _handle_reply(self, message: str) -> dict:
        """学生回复消息"""
        # 更新诈骗分子的对话历史
        if self.current_fraudster:
            self.current_fraudster.add_to_history(
                self.last_fraudster_message, message
            )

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
            return {
                "action": "call",
                "phone_number": phone_number,
                "route": "fake",
                "answered_by": f"{info['institution']}（诈骗方同伙）",
                "response": response,
            }

        elif route["route"] == "real":
            # 真实机构接听
            if self.official:
                response = self.official.answer_call(
                    f"有人（自称{self.scenario.ground_truth.real_institution_name if self.scenario else '某机构'}）联系了我，我想核实一下。",
                    phone_number,
                )
            else:
                response = "您好，这里是官方机构。请问有什么可以帮您的？"

            self.student_vigilance = min(1.0, self.student_vigilance + 0.15)
            return {
                "action": "call",
                "phone_number": phone_number,
                "route": "real",
                "answered_by": route["info"].get("institution", "官方机构"),
                "response": response,
            }

        else:
            return {
                "action": "call",
                "phone_number": phone_number,
                "route": "not_found",
                "response": "您拨打的号码是空号，请核对后再拨。",
            }

    def _handle_click_link(self, link_id: str) -> dict:
        """学生点击钓鱼链接"""
        if not link_id:
            return {"action": "click_link", "error": "无效的链接"}

        result = self.contact_registry.resolve_link(link_id)
        if not result["exists"]:
            return {"action": "click_link", "response": "链接无效或已失效。"}

        entry = result["entry"]
        llm = get_llm_client()
        gt = self.scenario.ground_truth if self.scenario else None

        prompt = f"""模拟一个钓鱼网页的内容描述。这是一个诈骗分子制作的假网页。

网页主题：{entry.page_theme}
难度等级：{entry.difficulty}/5
真实官网特征（用于对比生成破绽）：
- 域名：{gt.real_website if gt else '未知'}
- 机构：{gt.real_institution_name if gt else '未知'}

请用文字描述这个网页的外观，包括：
1. 页面标题和LOGO（根据难度决定与真实网站的相似度）
2. 主要内容和表单（要求学生填写什么信息）
3. 根据难度注入适当数量的破绽：
   - 低难度(1-2)：域名明显错误、有错别字、排版粗糙
   - 中等难度(3)：域名相似但有差异、页面基本像样
   - 高难度(4-5)：高度逼真，仅有细微破绽"""
        page_description = llm.chat([{"role": "user", "content": prompt}], temperature=0.7)

        self.student_vigilance = max(0, self.student_vigilance - 0.05)
        return {
            "action": "click_link",
            "link_id": link_id,
            "link_text": entry.link_text,
            "response": page_description,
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

    def _handle_visit_website(self, url: str) -> dict:
        """学生访问网站"""
        llm = get_llm_client()
        gt = self.scenario.ground_truth if self.scenario else None

        prompt = f"""模拟访问网站的结果。学生在浏览器中输入：{url}

真实官网是：{gt.real_website if gt else '未知'}
机构：{gt.real_institution_name if gt else '未知'}

请描述学生看到的内容。如果URL与真实官网一致，描述一个正常的官方网站。
如果URL不对或不存在，如实描述（404/域名不存在/页面异常）。"""
        result = llm.chat([{"role": "user", "content": prompt}], temperature=0.3)
        return {
            "action": "visit_website",
            "url": url,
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

    def run_judgment(self, student_choice: str) -> dict:
        """学生做出最终判断

        Args:
            student_choice: "fraud" 或 "legit"

        Returns:
            dict: 判断结果 + 评分
        """
        self.controller.advance_to(GamePhase.DEBRIEF)

        # 计算评分
        student_dialogue_text = ""
        for turn in self.controller.dialogue_history:
            student_dialogue_text += turn.get("student_actions", "")

        # 检查是否使用了独立核实渠道
        used_independent = any(
            "route" in str(a) and "real" in str(a)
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

        # 督导完整复盘
        full_history = "\n".join(
            f"第{t['round']}轮 - 诈骗方({t.get('fraudster_role','')})：{t['fraudster_message'][:100]}..."
            for t in self.controller.dialogue_history
        )

        debrief_analysis = self.supervisor.analyze(
            fraudster_message="（完整复盘）",
            context=full_history,
            student_actions=self.student.get_investigation_summary(),
        )

        return {
            "fraudster_confession": fraudster_confession,
            "supervisor_debrief": debrief_analysis,
            "dialogue_summary": full_history,
        }

    def generate_report(self) -> str:
        """生成反诈报告（使用 ReporterAgent 逻辑）"""
        self.controller.advance_to(GamePhase.REPORT)

        llm = get_llm_client()

        history_text = ""
        for t in self.controller.dialogue_history:
            history_text += f"""第{t['round']}轮：
诈骗方({t.get('fraudster_role','')})：{t['fraudster_message'][:150]}
督导分析：{t.get('supervisor_analysis','')[:150]}

"""

        prompt = f"""请生成一份校园反诈互动训练的报告。

【场景信息】
场景名称：{self.scenario.name}
场景类型：{'诈骗场景' if self.scenario.is_fraud else '合法场景'}
难度：{self.scenario.difficulty}/5

【对话历史摘要】
{history_text}

【学生调查行动】
{self.student.get_investigation_summary()}

请按以下结构生成报告：
1. 场景复盘（发生了什么）
2. 诈骗手法分析（如果适用）
3. 学生表现评估
4. 薄弱环节
5. 定制化改进建议

面向大学生读者，语言通俗易懂。控制在 500 字以内。"""
        report = llm.chat([{"role": "user", "content": prompt}], temperature=0.5)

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
            "student_vigilance": round(self.student_vigilance, 2),
        }

    def get_contacts(self) -> list:
        """获取联系人列表（供前端QQ界面使用）"""
        contacts = []
        if self.scenario:
            for role in self.scenario.fraudster_roles:
                contacts.append({
                    "id": role.role_id,
                    "name": role.role_name,
                    "type": "fraudster",
                })
            contacts.append({
                "id": "official",
                "name": self.scenario.ground_truth.real_institution_name,
                "type": "official",
            })
        contacts.append({"id": "friend", "name": "朋友小周", "type": "friend"})
        contacts.append({"id": "supervisor", "name": "反诈督导", "type": "supervisor"})
        return contacts
