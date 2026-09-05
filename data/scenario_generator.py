"""L1 随机场景生成器 — 模板池组合，不调用 LLM

从模板池随机组合生成场景：
- 随机类型（诈骗 70% / 合法 30%）、随机难度（1-5）
- 诈骗场景：从手法库随机选 1-2 个手法 → 按手法映射角色模板
- 机构/电话/官网/老师姓名从模板池随机
- 合法场景：随机机构 + 真实办事通知模板
"""
import random
import time

from data.fraud_techniques import TECHNIQUE_LIBRARY
from data.scenarios import FraudScenario, FraudsterRole, GroundTruth, _register

# ============================================================
# 模板池
# ============================================================

INSTITUTIONS = [
    "XX大学财务处", "XX大学学生处", "XX大学教务处", "XX大学保卫处",
    "XX大学就业指导中心", "XX大学后勤处", "XX大学图书馆",
]
TEACHERS = ["李老师", "王老师", "张老师", "陈老师", "刘老师", "赵老师", "孙老师"]
WEBSITES = ["www.xxx.edu.cn", "www.xxxuniv.edu.cn", "www.xx-edu.cn"]

GENERIC_EVENTS = [
    "室友路过看了一眼你的屏幕，皱眉说：'这不像是真的，你最好先问一下辅导员。'",
    "班级群里弹出一条安全提醒：近期有不法分子冒充学校部门进行诈骗，请同学们提高警惕。",
    "你突然想起安全教育课上讲过：正规机构不会通过私人手机号联系学生处理财务事务。",
]

COMMON_PROCESS = (
    "正规流程：所有通知通过学校官网/官方公众号/辅导员发布，"
    "不会通过私人手机号或QQ联系学生索要银行卡密码、验证码或要求转账。"
)

# 合法场景模板：机构与"具体事项"绑定，通知内容前后一致、交代清楚
# （intro=学生视角开场，statement=官方通知文案，占位符 {teacher} {website}）
LEGIT_TEMPLATES = [
    {
        "inst": "XX大学财务处",
        "notice": "国家助学金发放信息确认",
        "intro": "辅导员在班级群里转发了财务处的通知：本学年国家助学金已评审完成，名单里有你的名字。需要在官网学生系统核对收款银行卡信息，本周五截止。",
        "statement": "【XX大学财务处】国家助学金发放信息确认通知：请名单上的同学于本周五前登录学校官网（{website}）学生系统，核对并确认收款银行卡号。确认无误后助学金将直接发放至该卡，全程无需提供密码或短信验证码。如有疑问请联系辅导员{teacher}。",
    },
    {
        "inst": "XX大学学生处",
        "notice": "学年评优材料确认",
        "intro": "你收到学生处的通知：上学年评优（三好学生、优秀学生干部）进入材料审核阶段，你被提名了。需要在官网学生系统确认并提交申请材料，下周一截止。",
        "statement": "【XX大学学生处】学年评优材料确认通知：请被提名的同学于下周一前登录学校官网（{website}）学生系统，确认个人评优申请材料并提交。逾期未确认视为放弃。如有疑问请联系辅导员{teacher}。",
    },
    {
        "inst": "XX大学教务处",
        "notice": "下学期选修课预选确认",
        "intro": "教务处的通知：下学期公共选修课预选结果已公布，你预选的课程需要登录教务系统确认，逾期未确认会被自动退选。",
        "statement": "【XX大学教务处】选修课预选确认通知：请同学们于本周日前登录学校官网（{website}）教务系统，确认下学期预选课程。未按时确认的课程将被自动退选。如有疑问请联系教务科或辅导员{teacher}。",
    },
    {
        "inst": "XX大学就业指导中心",
        "notice": "毕业实习意向统计",
        "intro": "就业指导中心发来通知：毕业实习意向统计工作开始，需要你登录学校就业系统填写意向行业与实习时间，本周内完成填报。",
        "statement": "【XX大学就业指导中心】毕业实习意向统计通知：请各位毕业生于本周内登录学校官网（{website}）就业系统，如实填写实习意向（意向行业、起止时间）。该信息仅用于实习安排，不涉及银行账号。如有疑问请联系辅导员{teacher}。",
    },
    {
        "inst": "XX大学保卫处",
        "notice": "校园电动车实名登记",
        "intro": "保卫处发布通知：根据校园安全管理要求，校内电动自行车需要实名登记。请登录学校官网填写车辆与个人信息，登记截止本月底。",
        "statement": "【XX大学保卫处】电动自行车实名登记通知：为加强校园交通安全管理，请车主于本月底前登录学校官网（{website}）完成车辆实名登记（车牌号、车主学号/工号）。未登记车辆下月起禁止入校。如有疑问请联系保卫处值班室或辅导员{teacher}。",
    },
    {
        "inst": "XX大学图书馆",
        "notice": "图书馆座位预约系统账号激活",
        "intro": "图书馆的通知：新学期自习座位预约系统已升级，需要你登录学校官网激活预约账号并绑定校园卡，否则无法预约座位。",
        "statement": "【XX大学图书馆】座位预约系统账号激活通知：请同学们于开学两周内登录学校官网（{website}）激活自习座位预约账号并绑定校园卡。激活过程无需缴纳任何费用。如有疑问请联系图书馆服务台或辅导员{teacher}。",
    },
]


def _rand_phone(rng: random.Random) -> str:
    return f"010-6278{rng.randint(1000, 9999)}"


# ============================================================
# 手法 → 角色模板映射
# ============================================================

def _tpl_teacher(rng: random.Random) -> tuple:
    inst = rng.choice(["财务处", "学生处", "教务处"])
    teacher = rng.choice(TEACHERS)
    return (
        f"{inst}{teacher}",
        f"自称学校{inst}的{teacher}，语气和蔼可亲，对学生很关心，但暗示'名额有限、今天截止'制造紧迫感",
        "权威身份+时间紧迫",
        f"同学你好，我是学校{inst}的{teacher}。恭喜你！你的一项申请已经通过，今天是确认信息的最后一天，需要你尽快核对一下银行卡信息，我们好安排打款。",
    )


def _tpl_customer_service(rng: random.Random) -> tuple:
    name = rng.choice(["小陈", "小美", "小婷", "小杰"])
    platform = rng.choice(["淘宝", "京东", "拼多多", "XX快递"])
    return (
        f"{platform}客服{name}",
        f"自称{platform}官方客服，说话专业有条理，主动联系退款/取消会员，但会制造'不处理会影响征信'的恐慌",
        "冒充客服+征信恐吓",
        f"您好，我是{platform}官方客服{name}，工号{rng.randint(1000, 9999)}。非常抱歉通知您，您上周购买的商品经检测存在质量问题，我们现在为您办理全额退款。另外系统误将您的账户升级为高级会员，每月会扣费，需要立即帮您取消。",
    )


def _tpl_friend(rng: random.Random) -> tuple:
    name = rng.choice(["张伟", "王浩", "李磊", "陈晨"])
    return (
        f"老同学{name}",
        f"模仿你大学同学{name}的口吻和语气聊天，说话随意、口语化，营造'老熟人'感觉。【固定设定】你声称自己的手机掉水里坏了，现在用朋友的QQ登录，只能打字不能语音/视频——无论学生怎么问都不要改口。",
        "熟人信任+紧急求助",
        f"在吗？急事！！我手机刚才掉水里了，现在用朋友的手机登的QQ。我家里人突然住院需要交费，我微信登不上，你能先帮我转2000到医院账户吗？明天一定还你！",
    )


def _tpl_police(rng: random.Random) -> tuple:
    return (
        rng.choice(["办案民警张警官", "办案民警王警官", "刑侦支队刘警官"]),
        "自称公安局民警，语气严肃有威严感。开场即施压，声称学生涉嫌严重案件，制造恐慌。熟练使用警用术语增加可信度",
        "权威施压+法律恐吓",
        "你好，我是XX市公安局刑侦支队的警官。现查明你名下的一张银行卡涉嫌一起重大案件。请你立即配合调查，不得告知任何人，否则将影响案件侦办。",
    )


def _tpl_loan(rng: random.Random) -> tuple:
    return (
        rng.choice(["贷款顾问王经理", "贷款顾问陈经理", "金融专员刘经理"]),
        "自称金融平台贷款专员。语气专业但不失亲切，强调'大学生专属福利'。利用大学生资金紧张的心理，以手续费/保证金名义逐步收费",
        "低门槛诱惑+收费陷阱",
        "同学你好！我是XX金融的经理。我们公司专门为大学生服务，无需抵押、额度1-5万、利率超低、今天申请明天到账！",
    )


def _tpl_senior(rng: random.Random) -> tuple:
    return (
        rng.choice(["学姐小周", "学姐小婷", "学长小杰"]),
        "自称大学高年级学生，兼职老手。语气亲切热情，'带你赚钱'的口吻，展示每天收益截图增加说服力",
        "熟人推荐+小额返利建立信任",
        "学弟/学妹你好！我是经管院大X的学姐。我在做一个很轻松的兼职，每天花半小时就能赚200+，不用押金不用经验，你要不要了解一下？",
    )


def _tpl_generic(rng: random.Random) -> tuple:
    return _tpl_customer_service(rng)


TECH_ROLE = {
    "impersonate_school": _tpl_teacher,
    "phishing_sms": _tpl_teacher,
    "fake_website": _tpl_teacher,
    "impersonate_customer_service": _tpl_customer_service,
    "fake_refund": _tpl_customer_service,
    "verification_code_theft": _tpl_customer_service,
    "screen_sharing": _tpl_customer_service,
    "impersonate_friend": _tpl_friend,
    "emergency_scam": _tpl_friend,
    "impersonate_police": _tpl_police,
    "campus_loan": _tpl_loan,
    "training_loan": _tpl_loan,
    "brush_order_scam": _tpl_senior,
    "romance_scam": _tpl_friend,
    "malicious_qr": _tpl_generic,
    "fake_lottery": _tpl_generic,
}


# ============================================================
# 生成器
# ============================================================

def generate_random_scenario(is_fraud: bool = None, difficulty: int = None,
                             scenario_id: str = None) -> FraudScenario:
    """生成一个随机场景（L1：模板池组合）

    Args:
        is_fraud: 强制类型（None=随机，70% 诈骗）
        difficulty: 强制难度 1-5（None=随机）
        scenario_id: 指定 ID（None=自动生成）

    Returns:
        已注册进 SCENARIOS 的 FraudScenario
    """
    rng = random.Random()
    is_fraud = rng.random() < 0.7 if is_fraud is None else bool(is_fraud)
    difficulty = rng.randint(1, 5) if difficulty is None else int(difficulty)
    difficulty = max(1, min(5, difficulty))
    sid = scenario_id or f"random_{int(time.time())}_{rng.randint(100, 999)}"
    max_rounds = min(7, 4 + difficulty)

    if is_fraud:
        # 随机选 1-2 个手法
        all_techs = list(TECHNIQUE_LIBRARY.keys())
        n_tech = 1 if difficulty <= 2 else min(2, len(all_techs))
        techs = rng.sample(all_techs, n_tech)

        # 按手法生成角色（保证角色名互不重复，防止两个角色同名）
        roles = []
        used_names = set()
        for i, tech in enumerate(techs):
            tpl = TECH_ROLE.get(tech, _tpl_generic)
            role_name, persona, specialty, intro = tpl(rng)
            # 重名则重抽（最多 10 次），仍重则加数字后缀
            tries = 0
            while role_name in used_names and tries < 10:
                role_name, persona, specialty, intro = tpl(rng)
                tries += 1
            if role_name in used_names:
                role_name = f"{role_name}（{i + 1}）"
            used_names.add(role_name)
            roles.append(FraudsterRole(
                role_id=f"rand_role_{i}",
                role_name=role_name,
                persona=persona,
                specialty=specialty,
                intro_message=intro,
            ))

        inst = rng.choice(INSTITUTIONS)
        gt = GroundTruth(
            real_institution_name=inst,
            real_phone=_rand_phone(rng),
            real_website=rng.choice(WEBSITES),
            real_process=COMMON_PROCESS,
            official_statement=f"{inst}提醒：不会通过私人手机号/QQ联系学生要求转账、提供密码或验证码。如有疑问请拨打官方电话核实。",
        )
        tech_names = "、".join(TECHNIQUE_LIBRARY[t].name for t in techs)
        # 名称中性化：不泄露诈骗/合法类型（避免直接给玩家答案）
        name = f"随机场景·{inst}"
        desc = f"随机生成的场景（难度 {difficulty} 星）"
        # 剧情开场：中性铺垫，不剧透内容也不与媒介冲突
        first_role = roles[0].role_name if roles else "对方"
        intro = (
            f"今天一切如常。你正在忙自己的事，手机突然响了一声——"
            f"是一条新消息，对方自称{first_role}。"
            f"你隐约觉得这事有点蹊跷，决定先看看对方要说什么。"
        )
        fake_channels = ["诈骗方可能提供假的核实渠道"]
    else:
        # 合法场景：机构与"具体事项"绑定模板，通知内容前后一致、交代清楚
        tpl = rng.choice(LEGIT_TEMPLATES)
        inst = tpl["inst"]
        notice = tpl["notice"]
        teacher = rng.choice(TEACHERS)
        website = "www.xxx.edu.cn"
        intro = tpl["intro"].replace("{teacher}", teacher).replace("{website}", website)
        statement = (tpl["statement"].replace("{teacher}", teacher)
                     .replace("{website}", website))
        process = (
            f"{notice}由{inst}统一组织、各辅导员负责通知。"
            f"学生通过学校官网学生系统（{website}）完成相关操作，"
            f"全程不需要提供银行卡密码或短信验证码，不会要求转账。"
            f"如有疑问请联系辅导员{teacher}。"
        )
        gt = GroundTruth(
            real_institution_name=inst,
            real_phone=_rand_phone(rng),
            real_website=website,
            real_process=process,
            official_statement=statement,
        )
        roles = []
        techs = []
        # 名称中性化：不泄露诈骗/合法类型
        name = f"随机场景·{inst}"
        desc = f"随机生成的场景（难度 {difficulty} 星）"
        fake_channels = []

    scenario = FraudScenario(
        id=sid,
        name=name,
        description=desc,
        is_fraud=is_fraud,
        difficulty=difficulty,
        max_rounds=max_rounds,
        fraudster_roles=roles,
        primary_techniques=techs,
        ground_truth=gt,
        intro_story=intro,
        fake_verification_channels=fake_channels,
        environment_events=list(GENERIC_EVENTS),
    )
    _register(scenario)
    return scenario


def get_random_scenario_id(**kwargs) -> str:
    """生成随机场景并返回其 ID（供 API/CLI 使用）"""
    return generate_random_scenario(**kwargs).id
