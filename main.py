"""ScamArena（多智能体校园防诈骗）— CLI 入口"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.game_engine import AntiFraudGameEngine
from data.scenarios import get_scenario_list, get_all_scenarios


def print_separator(title: str = ""):
    print("\n" + "=" * 50)
    if title:
        print(f"  {title}")
        print("=" * 50)


def print_scenario_list():
    print_separator("可选场景")
    scenarios = get_scenario_list()
    for i, s in enumerate(scenarios, 1):
        type_icon = s["type"]
        diff_stars = "★" * s["difficulty"] + "☆" * (5 - s["difficulty"])
        print(f"  {i}. {type_icon} {s['name']}  难度：{diff_stars}")
        print(f"     {s['description']}")
        if s["fraudster_count"] > 0:
            print(f"     诈骗角色数：{s['fraudster_count']}")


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

        if engine.scenario.is_fraud:
            print_separator(f"第 {engine.controller.current_round + 1} 轮")
            result = engine.start_interaction()

            if result.get("phase") == "awaiting_student":
                print(f"\n🚨 [{result['fraudster_role']}]：")
                print(f"   {result['message']}")
                for link in result.get("link_buttons", []):
                    print(f"   🔗 [{link['link_text']}] (ID: {link['link_id']})")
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
            elif action == "4":
                link_id = input("输入链接ID: ").strip()
                if link_id:
                    result = engine.handle_student_action("click_link", link_id=link_id)
                    print(f"\n🖱 {result.get('link_text', '')}")
                    print(f"   {result.get('response', '')[:200]}")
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

        if engine.scenario.is_fraud and engine.last_fraudster_message:
            print("\n--- 反诈督导分析 ---")
            analysis = engine.run_supervisor_analysis()
            print(f"\n🛡 {analysis}")

        event = engine.check_environment_event()
        if event:
            print(f"\n💡 {event['content']}")

        if engine.controller.should_enter_judgment():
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
            if 0 <= idx < len(scenarios):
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
