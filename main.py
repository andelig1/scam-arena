"""ScamArena（多智能体校园防诈骗）— CLI 入口"""
import logging
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.game_engine import AntiFraudGameEngine
from data.scenarios import get_scenario_list, get_all_scenarios

# ---- 日志配置 ----
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("cli")


def print_separator(title: str = ""):
    print("\n" + "=" * 50)
    if title:
        print(f"  {title}")
        print("=" * 50)


def print_scenario_list():
    print_separator("可选场景")
    scenarios = get_scenario_list()
    for i, s in enumerate(scenarios, 1):
        type_icon = "🔴 诈骗" if s["is_fraud"] else "🟢 合法"
        diff_stars = "★" * s["difficulty"] + "☆" * (5 - s["difficulty"])
        print(f"  {i}. {type_icon} {s['name']}  难度：{diff_stars}")
        print(f"     {s['description']}")
        if s["fraudster_count"] > 0:
            print(f"     诈骗角色数：{s['fraudster_count']}")
    print(f"  {len(scenarios) + 1}. 🎲 随机场景（诈骗/合法、角色、手法随机组合）")


def run_judgment_flow(engine: AntiFraudGameEngine):
    """执行最终判断 → 评分 → 复盘 → 报告（CLI 共用流程）"""
    print_separator("请做出最终判断")
    choice = input("1.是诈骗  2.不是诈骗: ").strip()
    judgment = "fraud" if choice == "1" else "legit"
    result = engine.run_judgment(judgment)

    print(f"\n{'✅ 正确！' if result['correct'] else '❌ 错误！'}")
    print(f"评分：{result['score']}/100（{result['grade']}）")
    for imp in result.get('improvement_areas', []):
        print(f"  - {imp}")

    debrief = engine.run_debrief()
    if debrief.get("fraudster_confession"):
        print(f"\n{debrief['fraudster_confession']}")
    print(f"\n🛡 全面复盘：\n{debrief['supervisor_debrief']}")

    report = engine.generate_report()
    print_separator("反诈报告")
    print(f"\n{report}")


def phone_loop(engine: AntiFraudGameEngine):
    """CLI 通话循环：输入消息继续通话，输入"挂断"结束"""
    print("📞 已接通，输入消息继续通话（输入'挂断'结束通话）")
    while True:
        m = input("📞 你说: ").strip()
        if m in ("挂断", "hangup"):
            engine.handle_student_action("phone_hangup")
            print("📞 通话已结束")
            return
        if not m:
            continue
        r = engine.handle_student_action("phone_reply", content=m)
        if r.get("error"):
            print(f"⚠ {r['error']}")
            return
        print(f"📞 对方: {r.get('response', '')}")


def handle_incoming_call(engine: AntiFraudGameEngine, incoming_call: dict):
    """处理诈骗方来电"""
    print(f"\n📞 来电：{incoming_call.get('role', '对方')}（{incoming_call.get('number', '未知号码')}）")
    ans = input("1.接听  2.挂断: ").strip()
    if ans == "1":
        r = engine.handle_student_action("phone_answer")
        if r.get("response"):
            print(f"📞 对方: {r['response']}")
        phone_loop(engine)
    else:
        engine.handle_student_action("phone_decline")
        print("📞 已拒接来电")


def run_game(engine: AntiFraudGameEngine, scenario_id: str):
    print_separator("游戏初始化中...")
    state = engine.init_game(scenario_id)
    print(f"\n场景：{state['scenario']['name']}")
    print(f"类型：{'🔴 诈骗场景' if state['scenario']['is_fraud'] else '🟢 合法场景'}")
    print(f"\n📖 {state['intro_story']}")
    input("\n按 Enter 开始互动...")

    while True:
        phase = engine.controller.state.value
        if phase == "finished":
            break

        # 报警后直接进入判断环节
        if phase == "judgment":
            run_judgment_flow(engine)
            break

        if engine.scenario.is_fraud:
            print_separator(f"第 {engine.controller.current_round + 1} 轮")
            result = engine.start_interaction()

            if result.get("phase") == "awaiting_student":
                # 连环消息：一轮可能连发多条
                msgs = result.get("messages") or [result["message"]]
                print(f"\n🚨 [{result['fraudster_role']}]：")
                for m in msgs:
                    print(f"   {m}")
                for link in result.get("link_buttons", []):
                    print(f"   🔗 [{link['link_text']}] (ID: {link['link_id']})")
                pressure = result.get("pressure") or {}
                if pressure.get("active"):
                    print(f"\n⏰ 时间压力：{pressure.get('deadline', '请尽快处理！')}")
                # 诈骗方主动来电
                if result.get("incoming_call"):
                    handle_incoming_call(engine, result["incoming_call"])
        else:
            print_separator(f"第 {engine.controller.current_round + 1} 轮")
            engine.controller.start_round()
            print("\n📋 这是合法通知，你可以回复消息进行确认或提问。")

        while engine.controller.can_student_act():
            remaining = engine.controller.get_available_actions() - engine.controller.student_actions_this_round
            print(f"\n--- 你的行动 (剩余 {remaining} 次) ---")
            print("可选：1.回复  2.搜索  3.打电话  4.点链接  5.问朋友  6.查官网  7.报警")
            action = input("请选择 (直接回车=结束本轮): ").strip()

            if not action:
                break

            if action == "1":
                msg = input("输入回复: ").strip()
                if msg:
                    result = engine.handle_student_action("reply", msg)
                    print(f"\n😎 你：{msg}")
            elif action == "2":
                query = input("搜索关键词: ").strip()
                if query:
                    result = engine.handle_student_action("search", query)
                    print(f"\n🔍 搜索结果：\n{result.get('results', '无结果')}")
            elif action == "3":
                number = input("输入电话号码: ").strip()
                if number:
                    result = engine.handle_student_action("call", phone_number=number)
                    print(f"\n📞 拨打 {number} — {result.get('answered_by', '未知')}")
                    print(f"   {result.get('response', '')[:200]}")
                    if result.get("route") in ("fake", "real"):
                        phone_loop(engine)
            elif action == "4":
                link_id = input("输入链接ID: ").strip()
                if link_id:
                    result = engine.handle_student_action("click_link", link_id=link_id)
                    print(f"\n🌐 {result.get('page_title', '')}")
                    for f in result.get("fields", []):
                        mark = "（敏感）" if f["sensitive"] else ""
                        print(f"   [{f['name']}] {f['label']}{mark}")
                    print("   输入格式：提交:字段名=值&字段名=值 （如 提交:verify_code=123456；直接回车=不提交）")
                    submit = input("> ").strip()
                    if submit.startswith("提交:"):
                        values = {}
                        for part in submit[3:].split("&"):
                            if "=" in part:
                                k, v = part.split("=", 1)
                                values[k.strip()] = v.strip()
                        if values:
                            res2 = engine.handle_student_action(
                                "submit_phishing_form", link_id=link_id, values=values)
                            print(f"\n{res2.get('message', '')}")
                            if res2.get("scammed"):
                                print("💔 你被骗了！本局按失败处理。")
            elif action == "5":
                msg = input("给朋友的消息: ").strip()
                if msg:
                    result = engine.handle_student_action("ask_friend", msg)
                    print(f"\n💬 [{result['friend_name']}]：{result['response']}")
            elif action == "6":
                url = input("输入网址: ").strip()
                if url:
                    result = engine.handle_student_action("visit_website", url)
                    print(f"\n🌐 {result.get('response', '')[:200]}")
            elif action == "7":
                result = engine.handle_student_action("report")
                print(f"\n🚨 {result['message']}")
                break

        # 说明：督导分析已改为对局结束时统一进行（见 run_judgment_flow），每轮不再实时打印

        event = engine.check_environment_event()
        if event:
            print(f"\n💡 {event['content']}")

        if engine.controller.should_enter_judgment():
            run_judgment_flow(engine)
            break

    print_separator("游戏结束")


def main():
    print("=" * 50)
    print("  ScamArena 多智能体校园防诈骗互动训练")
    print("=" * 50)

    engine = AntiFraudGameEngine()

    while True:
        print_scenario_list()
        print("\n  0. 退出游戏")
        choice = input("\n请选择场景编号: ").strip()

        if choice == "0":
            print("再见！")
            break

        try:
            idx = int(choice) - 1
            scenarios = get_all_scenarios()
            if idx == len(scenarios):
                # 随机场景（L1 生成器）
                from data.scenario_generator import generate_random_scenario
                sc = generate_random_scenario()
                print(f"\n🎲 已生成随机场景：{sc.name}（{'诈骗' if sc.is_fraud else '合法'}，难度 {sc.difficulty}）")
                run_game(engine, sc.id)
                engine = AntiFraudGameEngine()
            elif 0 <= idx < len(scenarios):
                run_game(engine, scenarios[idx].id)
                engine = AntiFraudGameEngine()
            else:
                print("无效编号！")
        except ValueError:
            print("请输入数字！")
        except Exception as e:
            print(f"错误：{e}")
            import traceback
            traceback.print_exc()


if __name__ == "__main__":
    main()
