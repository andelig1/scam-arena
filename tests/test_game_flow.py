"""端到端游戏流程测试（使用 mock LLM，不消耗 API 费用）

覆盖：初始化 → 多轮交互 → 调查行动 → 评分（独立核实判定）→ 复盘 → 报告，
以及压力系统、群聊、合法场景流程。
"""
import unittest

import core.game_engine as game_engine_mod
from core.game_engine import AntiFraudGameEngine
from agents import director_agent, fraudster_agent, supervisor_agent

FAKE_FRAUDSTER_MSG = "同学你好，我是财务处李老师，奖学金已获批，请尽快提供银行卡信息确认。"
FAKE_ANALYSIS = ("【本轮诈骗手法分析】诈骗类型：冒充学校。"
                 "⚠ 破绽指标：私人电话通知。✓ 正确应对：联系辅导员核实。")


class FakeChat:
    """假的 LLM 客户端：所有调用返回固定文本"""

    @property
    def llm(self):
        return object()

    def chat(self, messages, temperature=None):
        return "（模拟回复）这是模拟的 LLM 输出。"


def _fake_decide(self, context):
    return {
        "which_fraudster": list(self.fraudsters.keys())[0],
        "action_type": "speak",
        "tactical_goal": "建立信任",
        "task_description": "发送一条诈骗消息",
    }


def _fake_act(self, task_description, context=""):
    return FAKE_FRAUDSTER_MSG


def _fake_analyze(self, fraudster_message, context="", student_actions=""):
    # 模拟真实行为：识别到手法并记录（评分"细节发现"维度依赖）
    self.observed_techniques.append({
        "round": len(self.observed_techniques) + 1,
        "content": FAKE_ANALYSIS[:200],
    })
    return FAKE_ANALYSIS


class TestGameFlow(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls._orig_llm = game_engine_mod.get_llm_client
        game_engine_mod.get_llm_client = lambda: FakeChat()
        cls._orig_decide = director_agent.DirectorAgent.decide
        cls._orig_act = fraudster_agent.FraudsterAgent.act
        cls._orig_analyze = supervisor_agent.SupervisorAgent.analyze
        director_agent.DirectorAgent.decide = _fake_decide
        fraudster_agent.FraudsterAgent.act = _fake_act
        supervisor_agent.SupervisorAgent.analyze = _fake_analyze

    @classmethod
    def tearDownClass(cls):
        game_engine_mod.get_llm_client = cls._orig_llm
        director_agent.DirectorAgent.decide = cls._orig_decide
        fraudster_agent.FraudsterAgent.act = cls._orig_act
        supervisor_agent.SupervisorAgent.analyze = cls._orig_analyze

    def test_full_fraud_game_flow(self):
        e = AntiFraudGameEngine()
        state = e.init_game("fake_scholarship")
        self.assertTrue(state["scenario"]["is_fraud"])
        self.assertIn("group_notice", state)

        # 第 1 轮：诈骗方行动
        r = e.start_interaction()
        self.assertEqual(r["phase"], "awaiting_student")
        self.assertEqual(r["message"], FAKE_FRAUDSTER_MSG)

        # 学生回复（每轮不再实时督导分析）
        e.handle_student_action("reply", "好的，请问怎么确认？")

        # 调查行动（记录日志，评分依赖）
        e.handle_student_action("search", "财务处电话")
        e.handle_student_action("call", phone_number="010-62781234")
        e.handle_student_action("visit_website", "www.xxx.edu.cn")

        # 调查日志已记录（Phase 1 修复的 bug）
        types = [a.action_type for a in e.student.investigation_log]
        self.assertIn("search", types)
        self.assertIn("call", types)
        self.assertIn("visit_website", types)

        # 压力系统
        e._activate_pressure("时间紧迫", "今天下午5点前", "否则视为放弃")
        self.assertTrue(e.controller.pressure_active)
        self.assertEqual(e.controller.get_available_actions(), 2)

        # 群聊
        reply = e.group_chat_reply("大家觉得这个通知是真的吗？")
        self.assertTrue(reply)

        # 最终判断（结束时统一分析填充手法细节，应判定为独立核实 = True）
        result = e.run_judgment("fraud")
        self.assertTrue(result["correct"])
        self.assertGreaterEqual(result["score"], 60)
        # 结束时统一分析已识别手法（评分"细节发现"维度）
        self.assertGreater(len(e.supervisor.observed_techniques), 0)

        # 复盘与报告（复盘复用统一分析结果，不重复调用）
        debrief = e.run_debrief()
        self.assertTrue(debrief["supervisor_debrief"])
        report = e.generate_report()
        self.assertTrue(report)

    def test_legit_game_flow(self):
        e = AntiFraudGameEngine()
        state = e.init_game("real_scholarship")
        self.assertFalse(state["scenario"]["is_fraud"])

        # 合法场景：开轮即等待学生
        r = e.start_interaction()
        self.assertEqual(r["phase"], "awaiting_student")
        self.assertIsNone(r["message"])

        e.handle_student_action("reply", "收到，我会登录官网确认的。")
        result = e.run_judgment("legit")
        self.assertTrue(result["correct"])

    def test_report_after_alarm(self):
        """报警后阶段进入 judgment，可正常走完判断流程"""
        e = AntiFraudGameEngine()
        e.init_game("fake_scholarship")
        e.start_interaction()
        result = e.handle_student_action("report")
        self.assertEqual(result["phase"], "judgment")
        self.assertEqual(e.controller.state.value, "judgment")
        j = e.run_judgment("fraud")
        self.assertTrue(j["correct"])

    def test_official_chat(self):
        """给官方机构（辅导员）发消息 → 官方回复，且计入独立核实"""
        e = AntiFraudGameEngine()
        e.init_game("real_scholarship")
        result = e.handle_student_action("chat_official", "老师您好，请问奖学金怎么确认？")
        self.assertEqual(result["action"], "chat_official")
        self.assertEqual(result["route"], "real")
        self.assertTrue(result["response"])
        # 调查日志记录该行动
        types = [a.action_type for a in e.student.investigation_log]
        self.assertIn("chat_official", types)
        # 合法场景判定正确
        j = e.run_judgment("legit")
        self.assertTrue(j["correct"])

    def test_phishing_form_scam(self):
        """提交钓鱼敏感信息 → 被骗结局 → 评分降级为 D"""
        e = AntiFraudGameEngine()
        e.init_game("fake_scholarship")
        e.start_interaction()
        # 注册一个钓鱼链接（模拟诈骗方行为）
        link_id = e.contact_registry.register_phishing_link(
            "查看奖学金通知", "学校财务系统登录页", 2)

        # 点击 → 返回结构化表单页面
        page = e.handle_student_action("click_link", link_id=link_id)
        self.assertIn("fields", page)
        self.assertIn("page_title", page)
        self.assertTrue(any(f["sensitive"] for f in page["fields"]))

        # 提交敏感信息（密码 + 验证码）→ 被骗
        r = e.handle_student_action(
            "submit_phishing_form", link_id=link_id,
            values={"username": "20240001", "password": "abc123", "verify_code": "123456"})
        self.assertTrue(r["scammed"])
        self.assertEqual(e.controller.state.value, "judgment")
        self.assertTrue(e.scammed)

        # 评分降级
        j = e.run_judgment("fraud")
        self.assertLessEqual(j["score"], 15)
        self.assertEqual(j["grade"], "D")
        self.assertTrue(any("信息保护" in a for a in j["improvement_areas"]))

    def test_phishing_form_no_sensitive_no_scam(self):
        """只提交非敏感字段 → 不被判被骗，游戏继续"""
        e = AntiFraudGameEngine()
        e.init_game("fake_scholarship")
        e.start_interaction()
        link_id = e.contact_registry.register_phishing_link(
            "查看奖学金通知", "学校财务系统登录页", 2)
        e.handle_student_action("click_link", link_id=link_id)
        r = e.handle_student_action(
            "submit_phishing_form", link_id=link_id, values={"username": "20240001"})
        self.assertFalse(r["scammed"])
        self.assertFalse(e.scammed)

    def test_phone_call_flow(self):
        """诈骗方来电 → 接听 → 通话消息 → 挂断"""
        e = AntiFraudGameEngine()
        e.init_game("fake_scholarship")
        e.start_interaction()
        # 注入来电（call_student 工具回调的效果）
        e._activate_phone_call("400-8888-6666", "喂，是同学吗？我是财务处的李老师。")
        self.assertIsNotNone(e.incoming_call)

        # 接听
        r = e.handle_student_action("phone_answer")
        self.assertTrue(r["connected"])
        self.assertEqual(r["response"], "喂，是同学吗？我是财务处的李老师。")
        self.assertTrue(e.phone_call_active)

        # 通话中发消息（fraudster.act 被 mock，返回固定文本）
        r2 = e.handle_student_action("phone_reply", "你好，请问有什么事？")
        self.assertTrue(r2["response"])
        self.assertIn("phone_reply", [a.action_type for a in e.student.investigation_log])

        # 挂断
        r3 = e.handle_student_action("phone_hangup")
        self.assertTrue(r3["hung_up"])
        self.assertFalse(e.phone_call_active)
        self.assertIsNone(e.call_target)

    def test_phone_decline(self):
        """拒接来电后通话未建立"""
        e = AntiFraudGameEngine()
        e.init_game("fake_scholarship")
        e._activate_phone_call("400-111", "喂？")
        r = e.handle_student_action("phone_decline")
        self.assertTrue(r["declined"])
        self.assertFalse(e.phone_call_active)

    def test_burst_messages_and_turn_record(self):
        """连环消息：||| 拆分多条；同时修复 turn 记录回归（复盘/存档依赖）"""
        from agents import fraudster_agent as fa
        orig_act = fa.FraudsterAgent.act
        fa.FraudsterAgent.act = lambda self, task, context="": "在吗？？|||看到回话！！|||这事真的很急，帮帮我"
        try:
            e = AntiFraudGameEngine()
            e.init_game("fake_scholarship")
            result = e.start_interaction()
            self.assertEqual(len(result["messages"]), 3)
            self.assertEqual(result["message"], "这事真的很急，帮帮我")  # 最后一条
            # turn 记录存在（结束复盘/存档依赖 dialogue_history）
            self.assertEqual(len(e.controller.dialogue_history), 1)
            self.assertIn("在吗？？", e.controller.dialogue_history[0]["fraudster_message"])
            self.assertIn("这事真的很急", e.controller.dialogue_history[0]["fraudster_message"])
        finally:
            fa.FraudsterAgent.act = orig_act

    def test_facts_injected_into_agent_context(self):
        """已设定事实自动注入诈骗方上下文（防 268万→218万 类前后矛盾）"""
        from agents import fraudster_agent as fa
        captured = {}
        def fake_act(self, task, context=""):
            captured["context"] = context
            return "好的，我会按事实说的。"
        orig_act = fa.FraudsterAgent.act
        fa.FraudsterAgent.act = fake_act
        try:
            e = AntiFraudGameEngine()
            e.init_game("fake_scholarship")
            e._set_fact("涉案金额", "268万")
            e._set_fact("截止日期", "今天下午5点")
            e.start_interaction()
            ctx = captured["context"]
            self.assertIn("已设定的事实", ctx)
            self.assertIn("涉案金额：268万", ctx)
            self.assertIn("截止日期：今天下午5点", ctx)
        finally:
            fa.FraudsterAgent.act = orig_act

    def test_reply_routed_to_the_role_student_replied(self):
        """Bug 修复：学生回复谁，下一轮就由谁回应（防同伙代答/张冠李戴）

        复现原 bug：给 A（如医院收费处）发消息，下一轮却由 B（老同学张伟）作答。
        """
        e = AntiFraudGameEngine()
        e.init_game("qq_impersonation")  # 老同学张伟(fake_friend) + 医院收费处(hospital_cashier)
        self.assertEqual(len(e.fraudsters), 2)

        # 第 1 轮：导演默认让第一个角色（张伟）发言
        r1 = e.start_interaction()
        self.assertEqual(r1["fraudster_id"], "fake_friend")

        # 学生给"医院收费处"发消息（携带 to 明确目标）
        e.handle_student_action("reply", "您好，请问你们是哪个医院？", to="hospital_cashier")
        self.assertIn("hospital_cashier", e.pending_replies)

        # 第 2 轮：必须由医院收费处回应，而不是张伟或其他同伙代答
        r2 = e.start_interaction()
        self.assertEqual(r2["fraudster_id"], "hospital_cashier")
        self.assertEqual(e.current_fraudster.agent_id, "hospital_cashier")
        # 学生消息记入该角色的对话历史（随后该角色的回应又追加在后）
        hist = e.fraudsters["hospital_cashier"].dialogue_history
        student_msgs = [x["content"] for x in hist if x["role"] == "student"]
        self.assertIn("您好，请问你们是哪个医院？", student_msgs)
        # 待回应队列已消费
        self.assertNotIn("hospital_cashier", e.pending_replies)

    def test_reply_without_to_falls_back_to_last_speaker(self):
        """不带 to 的回复（老接口/群聊转发）回退到当前发言角色"""
        e = AntiFraudGameEngine()
        e.init_game("qq_impersonation")
        e.start_interaction()  # 张伟发言
        e.handle_student_action("reply", "嗯嗯，你继续说")  # 无 to → 当前发言角色
        self.assertIn("fake_friend", e.pending_replies)
        self.assertIn("fake_friend", e._last_reply_to_desc)
        r = e.start_interaction()
        self.assertEqual(r["fraudster_id"], "fake_friend")

    def test_init_game_resets_reply_routing_state(self):
        """同一引擎实例开新局：回复路由队列/指向/当前角色必须清空（防跨局串台）"""
        e = AntiFraudGameEngine()
        e.init_game("qq_impersonation")
        e.start_interaction()
        e.handle_student_action("reply", "你好", to="hospital_cashier")
        self.assertTrue(e.pending_replies)
        self.assertTrue(e._last_reply_to_desc)
        # 同引擎再开新局
        e.init_game("fake_customer_service")
        self.assertEqual(e.pending_replies, [])
        self.assertEqual(e._last_reply_to_desc, "")
        self.assertIsNone(e.current_fraudster)
        self.assertEqual(e.last_fraudster_message, "")

    def test_real_person_answers_phone_call_as_himself(self):
        """拨打"真正的张伟"电话：应由 PersonAgent（同学本人）接听，绝不能是官方客服腔

        回归：此前一律由 OfficialAgent 接听，出现"这里是'你的同学张伟'官方，
        请再拨打张伟本人电话 13800006789 确认"的自指鬼话。
        """
        from agents import person_agent as pa
        captured = {}
        orig_call = pa.PersonAgent._call_llm

        def fake_call(self, prompt, temperature=None):
            captured["prompt"] = prompt
            captured["who"] = self.display_name
            return "我是张伟！我一直在上课，没出事也没借钱——那是我QQ被盗了，骗子在冒充我！"

        pa.PersonAgent._call_llm = fake_call
        try:
            e = AntiFraudGameEngine()
            e.init_game("qq_impersonation")
            self.assertIsNotNone(e.real_person)
            self.assertEqual(e.real_person.display_name, "张伟")

            r = e.handle_student_action("call", phone_number="13800006789")
            self.assertEqual(r["route"], "real")
            self.assertEqual(e.call_target, "person")
            self.assertEqual(r["answered_by"], "你的同学张伟")
            self.assertEqual(captured["who"], "张伟")
            # prompt 里明确：来电号码就是本人手机号（防止 LLM 建议学生再打一遍本人电话）
            self.assertIn("就是你的手机号", captured["prompt"])

            # 通话中的追问也走 PersonAgent，而不是官方
            r2 = e.handle_student_action("phone_reply", "那你现在在干嘛？")
            self.assertTrue(r2["response"])
            self.assertIn("就是你的手机号", captured["prompt"])
        finally:
            pa.PersonAgent._call_llm = orig_call

    def test_official_scenario_still_uses_official_agent(self):
        """机构类场景（contact_kind 缺省 official）仍由官方 Agent 接听，不受真人改造影响"""
        from agents import official_agent as oa
        orig_call = oa.OfficialAgent._call_llm
        oa.OfficialAgent._call_llm = (
            lambda self, prompt, temperature=None: "您好，这里是学校财务处。请问有什么可以帮您？"
        )
        try:
            e = AntiFraudGameEngine()
            e.init_game("fake_scholarship")
            self.assertIsNone(e.real_person)
            phone = e.scenario.ground_truth.real_phone
            r = e.handle_student_action("call", phone_number=phone)
            self.assertEqual(r["route"], "real")
            self.assertEqual(e.call_target, "official")
            self.assertTrue(r["response"])
        finally:
            oa.OfficialAgent._call_llm = orig_call

    def test_website_url_classification(self):
        """网站访问域名级判定：官方域名下子路径/子站都算官方"""
        e = AntiFraudGameEngine()
        e.init_game("real_intern_info")  # real_website = www.xxx.edu.cn/career/internship

        # 同域：完整地址 / 上级路径 / 其他子站 / 带端口都算官方
        self.assertEqual(e._classify_website_url("www.xxx.edu.cn/career/internship"), "real")
        self.assertEqual(e._classify_website_url("www.xxx.edu.cn/career"), "real")
        self.assertEqual(e._classify_website_url("students.xxx.edu.cn"), "real")
        self.assertEqual(e._classify_website_url("https://www.xxx.edu.cn:443/career/internship"), "real")
        # 异域：仿冒域名不算
        self.assertEqual(e._classify_website_url("www.xxx-edu.cn"), "not_found")
        self.assertEqual(e._classify_website_url("www.xxx.edu.cn.evil.com"), "not_found")
        self.assertEqual(e._classify_website_url("www.baidu.com"), "not_found")

        # 空官网的场景（冒充好友）任何 URL 都不算官方
        e2 = AntiFraudGameEngine()
        e2.init_game("qq_impersonation")
        self.assertEqual(e2._classify_website_url("www.xxx.edu.cn"), "not_found")

    def test_legit_debrief_does_not_use_fraud_analysis(self):
        """合法场景复盘必须走专用方法，绝不调用诈骗手法分析（回归：曾误报诈骗类型）"""
        from agents import supervisor_agent as sa
        calls = {"fraud": 0, "legit": 0}
        orig_a = sa.SupervisorAgent.analyze
        orig_l = sa.SupervisorAgent.analyze_legit_debrief
        sa.SupervisorAgent.analyze = (
            lambda self, *a, **k: calls.__setitem__("fraud", calls["fraud"] + 1)
            or "诈骗手法分析（合法场景不应被调用）"
        )
        sa.SupervisorAgent.analyze_legit_debrief = (
            lambda self, *a, **k: calls.__setitem__("legit", calls["legit"] + 1)
            or "【合法场景复盘】流程评估：规范"
        )
        try:
            e = AntiFraudGameEngine()
            e.init_game("real_scholarship")
            e.handle_student_action("reply", "收到，我会确认的。")
            e.run_judgment("legit")
            debrief = e.run_debrief()
            self.assertEqual(calls["fraud"], 0, "合法场景不应调用诈骗手法分析")
            self.assertEqual(calls["legit"], 1)
            self.assertIn("合法场景复盘", debrief["supervisor_debrief"])
            # 合法场景不记录诈骗手法
            self.assertEqual(len(e.supervisor.observed_techniques), 0)
        finally:
            sa.SupervisorAgent.analyze = orig_a
            sa.SupervisorAgent.analyze_legit_debrief = orig_l


if __name__ == "__main__":
    unittest.main()
