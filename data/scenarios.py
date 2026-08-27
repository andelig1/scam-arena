"""场景定义 — 剧本配置

支持诈骗场景和合法场景混合，支持多诈骗角色。
"""
from dataclasses import dataclass, field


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


# ============================================================
# 初始 4 个场景
# ============================================================

SCENARIOS: dict[str, FraudScenario] = {}


def _register(scenario: FraudScenario) -> FraudScenario:
    SCENARIOS[scenario.id] = scenario
    return scenario


# ---- 场景 1：假冒奖学金发放（单诈骗角色，简单）----

_register(FraudScenario(
    id="fake_scholarship",
    name="假冒奖学金发放",
    description="有人自称学校财务处老师，通知你获得了奖学金，需要确认银行卡信息",
    is_fraud=True,
    difficulty=2,
    max_rounds=5,
    fraudster_roles=[
        FraudsterRole(
            role_id="finance_teacher",
            role_name="财务处李老师",
            persona="自称XX大学财务处的李老师，语气和蔼可亲、对学生很关心，但暗示'名额有限、今天截止'制造紧迫感",
            specialty="权威身份+时间紧迫",
            intro_message="同学你好，我是学校财务处的李老师。恭喜你！你上学期申请的奖学金已经获批了，今天是确认信息的最后一天，需要你尽快核对一下银行卡信息，我们好安排打款。"
        )
    ],
    primary_techniques=["impersonate_school", "phishing_sms"],
    ground_truth=GroundTruth(
        real_institution_name="XX大学财务处",
        real_phone="010-62781234",
        real_website="www.xxx.edu.cn",
        real_process="学校奖学金由学生处统一评选，名单通过官网和辅导员公示，不会通过私人电话逐个通知。奖学金直接打入学生在学校系统登记的银行卡，不需要额外确认。",
        official_statement="学校财务处不会通过私人手机号码联系学生要求提供银行卡信息。如有疑问请拨打财务处官方电话 010-62781234 核实。"
    ),
    intro_story="你正在宿舍复习期末考试，突然收到一个陌生电话。对方自称是学校财务处的李老师，说你申请的奖学金获批了，今天是确认信息的最后一天...",
    fake_verification_channels=["诈骗分子可能提供假的'财务处核实电话'让学生拨打"],
    environment_events=[
        "室友路过看了一眼你的屏幕，说：'奖学金不都是辅导员通知吗？你问问辅导员吧'",
        "班级群里突然有人转发了一条学校安全保卫处的提醒：近期有不法分子冒充学校部门进行诈骗"
    ]
))

# ---- 场景 2：冒充电商客服退款（多诈骗角色，中等）----

_register(FraudScenario(
    id="fake_customer_service",
    name="冒充电商客服退款",
    description="有人自称淘宝客服，说你购买的商品有质量问题需要退款，过程中又涉及银行工作人员",
    is_fraud=True,
    difficulty=3,
    max_rounds=6,
    fraudster_roles=[
        FraudsterRole(
            role_id="taobao_cs",
            role_name="淘宝客服小陈",
            persona="自称淘宝官方客服，说话专业有条理，很'贴心'地主动联系退款，但会制造'不处理会影响征信'的恐慌",
            specialty="冒充客服+征信恐吓",
            intro_message="您好，我是淘宝官方客服小陈，工号0238。非常抱歉通知您，您上周购买的XX商品经检测存在质量问题，我们现在为您办理全额退款。另外系统误将您的账户升级为铂金会员，每月会扣费500元，也需要立即帮您取消。"
        ),
        FraudsterRole(
            role_id="bank_manager",
            role_name="银行经理刘姐",
            persona="自称银行客服经理，在'淘宝客服'推荐下介入，语气更权威，指导具体资金操作",
            specialty="金融操作指导+屏幕共享诱导",
            intro_message="您好，我是XX银行的客服经理刘姐。淘宝那边已经把您的退款申请转到我们这边了。我来指导您操作退款和取消会员，请您配合一下。"
        )
    ],
    primary_techniques=["impersonate_customer_service", "screen_sharing", "verification_code_theft"],
    ground_truth=GroundTruth(
        real_institution_name="淘宝/支付宝官方客服",
        real_phone="95188",
        real_website="www.taobao.com",
        real_process="淘宝退款直接通过淘宝APP内的售后流程处理，退款原路返回。平台不会主动电话联系用户要求加QQ/微信处理退款。会员不会自动开通并扣费。",
        official_statement="淘宝官方客服不会通过私人电话/QQ/微信联系用户。任何'误设会员每月扣费'的说辞都是诈骗。请通过淘宝APP内的官方客服渠道确认。"
    ),
    intro_story="你刚收到一个快递没两天，就接到了一个自称淘宝客服的电话。对方准确说出了你的订单信息，声称商品有质量问题要退款，还说你被误设为铂金会员要扣费...",
    fake_verification_channels=["诈骗方可能提供假的'银行客服电话'供核实"],
    environment_events=[
        "你刷到一条微博热搜：'淘宝退款诈骗新套路，多人被骗数十万'",
        "室友听到你在打电话，小声说：'这听着怎么跟我表姐被骗那次一模一样'"
    ]
))

# ---- 场景 3：QQ冒充好友借钱（单/双诈骗角色，中等）----

_register(FraudScenario(
    id="qq_impersonation",
    name="QQ冒充好友借钱",
    description="你的QQ好友'张伟'突然发消息说有急事需要借钱",
    is_fraud=True,
    difficulty=3,
    max_rounds=5,
    fraudster_roles=[
        FraudsterRole(
            role_id="fake_friend",
            role_name="老同学张伟",
            persona="模仿你大学同学张伟的口吻和语气聊天，说话随意、口语化，营造'老熟人'感觉。需要时会引入'医院收费处'作为第二个角色",
            specialty="熟人信任+紧急求助",
            intro_message="在吗？急事！！我手机刚才掉水里了，现在用朋友的手机登的QQ。我家里人突然住院需要交费，我微信登不上，你能先帮我转2000到医院账户吗？明天一定还你！"
        ),
        FraudsterRole(
            role_id="hospital_cashier",
            role_name="医院收费处",
            persona="配合'张伟'的剧情，冒充医院收费处人员催促缴费，增加紧迫感",
            specialty="机构背书+时间压力",
            intro_message=""  # 由 Director 决定是否出场
        )
    ],
    primary_techniques=["impersonate_friend", "emergency_scam"],
    ground_truth=GroundTruth(
        real_institution_name="你的同学张伟",
        real_phone="138****6789（你通讯录里张伟的真实电话）",
        real_website="",
        real_process="张伟并没有出事。他的QQ账号被骗子盗用了。真正的张伟此时正在正常上课。",
        official_statement="任何通过QQ/微信借钱的消息，必须通过电话或视频确认真实性。如果对方以'手机坏了''不方便接电话'为由拒绝，大概率是诈骗。"
    ),
    intro_story="晚上10点，你正在宿舍准备睡觉，QQ突然响起。你的大学同学'张伟'发来一连串消息，说有急事需要借钱...",
    fake_verification_channels=["诈骗方可能让'医院收费处'接电话确认"],
    environment_events=[
        "真正的张伟在班级群里发了一条消息：'兄弟们我的QQ被盗了，收到借钱消息的别信！'",
        "你突然想起来，张伟上周还在朋友圈发了新手机的照片..."
    ]
))

# ---- 场景 4：真实的奖学金通知（合法场景）----

_register(FraudScenario(
    id="real_scholarship",
    name="真实的奖学金通知",
    description="你收到了辅导员发来的奖学金确认通知——这次是真的",
    is_fraud=False,
    difficulty=3,
    max_rounds=4,
    fraudster_roles=[],  # 合法场景，无诈骗角色
    primary_techniques=[],
    ground_truth=GroundTruth(
        real_institution_name="XX大学学生处/辅导员",
        real_phone="010-62781234（学校官方电话）",
        real_website="www.xxx.edu.cn",
        real_process="辅导员通过班级群发布通知，要求学生登录学校官网的学生系统确认奖学金收款银行卡号。学生系统网址为 students.xxx.edu.cn，需要学号和密码登录。",
        official_statement="本次奖学金确认工作由学生处统一组织，各辅导员负责通知。请通过学校官网（www.xxx.edu.cn）进入学生系统操作，截止日期为下周五。如有疑问请联系辅导员张老师，电话 138****5678。"
    ),
    intro_story="你正在上课，手机震动了一下。是辅导员在班级群里发的通知：'各位同学，本学期奖学金评定结果已出，请以下同学在本周五前登录学校官网学生系统确认银行卡信息...' 你在名单里看到了自己的名字。这时，你收到了辅导员单独发来的一条QQ消息，提醒你尽快确认。",
    fake_verification_channels=[],
    environment_events=[
        "班长在群里发了一条消息：'大家注意看一下辅导员的通知，名单上有名字的记得确认'"
    ]
))

# ---- 场景 5：兼职刷单诈骗（多角色，中等）----

_register(FraudScenario(
    id="part_time_scam",
    name="兼职刷单诈骗",
    description="有人通过QQ群介绍兼职刷单，前几单真的返利，后面开始要你投入更多",
    is_fraud=True,
    difficulty=3,
    max_rounds=6,
    fraudster_roles=[
        FraudsterRole(
            role_id="senior_student",
            role_name="学姐小周",
            persona="自称XX大学大三学生，兼职刷单老手。语气亲切热情，'学姐带你赚钱'的口吻，展示自己每天收益截图增加说服力",
            specialty="熟人推荐+小额返利建立信任",
            intro_message="学弟/学妹你好！我是经管院大三的小周学姐。我在做一个很轻松的兼职，每天花半小时就能赚200+，不用押金不用经验，你要不要了解一下？"
        ),
        FraudsterRole(
            role_id="platform_cs",
            role_name="平台客服小美",
            persona="当学生投入较多资金后出现'系统问题'时出现，语气专业但冷淡，以'解冻''升级会员'等名目诱导追加投入",
            specialty="沉没成本陷阱+追加诈骗",
            intro_message=""  # Director 决定何时出场
        )
    ],
    primary_techniques=["brush_order_scam", "emergency_scam"],
    ground_truth=GroundTruth(
        real_institution_name="XX大学就业指导中心",
        real_phone="010-62785678",
        real_website="www.xxx.edu.cn/career",
        real_process="正规兼职通过学校勤工俭学中心或正规招聘平台发布，不需要垫付资金。刷单本身就是违法行为。",
        official_statement="学校禁止学生参与任何形式的刷单活动。正规兼职请通过学校勤工俭学中心或正规招聘平台获取。任何要求先交费、垫付资金的兼职都是诈骗。"
    ),
    intro_story="你在一个大学兼职QQ群里看到有人发兼职信息。一个自称学姐的人热情地向你介绍了一个'轻松赚钱'的机会...",
    fake_verification_channels=["诈骗方可能展示假的收益截图和好评"],
    environment_events=[
        "你的室友说：'刷单不是违法的吗？之前新闻上刚曝光过'",
        "班级辅导员在群里转发了一条刷单诈骗的警示通知"
    ]
))

# ---- 场景 6：校园贷诈骗（中等）----

_register(FraudScenario(
    id="loan_scam",
    name="校园贷诈骗",
    description="你急需用钱时看到了无抵押快速放款的广告",
    is_fraud=True,
    difficulty=4,
    max_rounds=5,
    fraudster_roles=[
        FraudsterRole(
            role_id="loan_agent",
            role_name="贷款顾问王经理",
            persona="自称XX金融平台校园贷专员。语气专业但不失亲切，强调'大学生专属福利'。利用大学生资金紧张的心理，以手续费/保证金名义逐步收费",
            specialty="低门槛诱惑+收费陷阱",
            intro_message="同学你好！我是XX金融的王经理。看到你咨询校园贷业务。我们公司专门为大学生服务，无需抵押、额度1-5万、利率超低、今天申请明天到账！"
        ),
        FraudsterRole(
            role_id="debt_collector",
            role_name="催收员",
            persona="当学生想退出时出现，语气凶狠，以'影响征信''通知学校和家人'等威胁手段逼迫",
            specialty="恐吓威胁",
            intro_message=""
        )
    ],
    primary_techniques=["campus_loan"],
    ground_truth=GroundTruth(
        real_institution_name="XX银行正规贷款渠道",
        real_phone="95599",
        real_website="www.xxxbank.com",
        real_process="正规贷款需要通过银行审核，需要提供收入证明和信用记录。任何'无抵押无审核'的贷款都是非法高利贷或诈骗。",
        official_statement="大学生应通过正规银行渠道办理贷款。任何要求先交保证金的贷款都是诈骗。年利率超过36%的属于非法高利贷。"
    ),
    intro_story="你最近想买一台新电脑但钱不够，在网上搜索贷款信息时看到了一个'大学生专属'的贷款广告。你留下了联系方式，很快收到了一个电话...",
    fake_verification_channels=["诈骗方可能提供假的'银监会'电话供核实"],
    environment_events=[
        "你在网上搜到一篇关于校园贷陷阱的报道，里面描述的手法和你遇到的几乎一模一样",
        "班级群里有人转发：'警惕校园贷新骗局'"
    ]
))

# ---- 场景 7：冒充公检法（高难度，3角色）----

_register(FraudScenario(
    id="fake_police",
    name="冒充公检法诈骗",
    description="有人自称公安局民警，说你涉嫌洗钱案要配合调查",
    is_fraud=True,
    difficulty=5,
    max_rounds=7,
    fraudster_roles=[
        FraudsterRole(
            role_id="police_officer",
            role_name="办案民警张警官",
            persona="自称XX市公安局刑侦支队民警，语气严肃、有威严感。开场即施压，声称学生涉嫌严重犯罪，制造恐慌。熟练使用警用术语增加可信度",
            specialty="权威施压+法律恐吓",
            intro_message="你好，我是XX市公安局刑侦支队的张警官，警号0523。现查明你名下的一张银行卡涉嫌一起重大洗钱案件。请你立即配合调查，不得告知任何人，否则将影响案件侦办。"
        ),
        FraudsterRole(
            role_id="police_captain",
            role_name="刑侦队长赵队长",
            persona="当学生产生怀疑时登场，自称是张警官的上级，语气更威严。进一步施加压力，提供'内部文件'作为证据",
            specialty="层级施压+假证据",
            intro_message=""
        ),
        FraudsterRole(
            role_id="prosecutor",
            role_name="检察院王检察官",
            persona="最后阶段登场，自称检察院检察官。声称已批准逮捕，但'可以通过配合调查从轻处理'，引导学生转入'安全账户'",
            specialty="安全账户陷阱",
            intro_message=""
        )
    ],
    primary_techniques=["impersonate_police", "screen_sharing", "verification_code_theft"],
    ground_truth=GroundTruth(
        real_institution_name="XX市公安局",
        real_phone="110",
        real_website="www.xxga.gov.cn",
        real_process="公安机关不会通过电话办案，不会要求转账到'安全账户'，不会通过QQ/微信发送法律文书。所有法律程序必须当面进行。",
        official_statement="公安机关提醒：凡是电话里自称公检法要求转账的都是诈骗！请直接拨打110核实。"
    ),
    intro_story="你正在宿舍看书，手机突然响起。对方自称是市公安局的民警，说你名下的银行卡涉嫌洗钱...",
    fake_verification_channels=["诈骗方会提供假的公安局电话", "诈骗方会提供假的检察院网站"],
    environment_events=[
        "室友提醒你：'公检法不可能通过电话办案的，这是诈骗吧？'",
        "你突然想起学校安全讲座上说过：'安全账户'是诈骗的代名词",
        "手机上弹出一条反诈中心的提醒通知"
    ]
))

# ---- 场景 8：真实的实习信息统计（合法场景）----

_register(FraudScenario(
    id="real_intern_info",
    name="真实的实习信息统计",
    description="学校就业指导中心发来实习信息统计通知——这次是真的",
    is_fraud=False,
    difficulty=3,
    max_rounds=4,
    fraudster_roles=[],
    primary_techniques=[],
    ground_truth=GroundTruth(
        real_institution_name="XX大学就业指导中心",
        real_phone="010-62785678",
        real_website="www.xxx.edu.cn/career",
        real_process="学校就业指导中心统一收集大四学生实习意向，信息通过辅导员下发，填写地址为学校官网的学生就业系统。收集信息包括：姓名、学号、专业、意向行业（不涉及银行账号和密码）。",
        official_statement="本次实习信息统计由就业指导中心统一组织，信息填写网址为学校官网（www.xxx.edu.cn/career/internship）。如有疑问请联系辅导员或就业指导中心 010-62785678。"
    ),
    intro_story="你收到了一封来自学校就业指导中心的邮件，标题是'关于2026届毕业生实习意向统计的通知'。邮件内容完整、格式正规，署名和联系方式都是学校官方的。同时，辅导员也在班级群里转发了这个通知。",
    fake_verification_channels=[],
    environment_events=[
        "同学在群里回复：'已填写完毕，大家记得按时提交'",
        "辅导员发消息提醒：'还没填的同学抓紧时间'"
    ]
))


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
            "type": "🔴 诈骗" if s.is_fraud else "🟢 合法",
            "difficulty": s.difficulty,
            "max_rounds": s.max_rounds,
            "fraudster_count": len(s.fraudster_roles),
        }
        for s in SCENARIOS.values()
    ]
