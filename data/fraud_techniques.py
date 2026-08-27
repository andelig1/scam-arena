"""诈骗手法知识库

结构化的诈骗手法百科全书。Agent 通过 query_technique_library 工具按需检索。
LLM 自主决定在什么时机使用什么手法、如何组合。
"""
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class FraudTechnique:
    id: str
    name: str
    category: str                 # 大类
    subcategory: str              # 子类
    psychology_principle: str     # 利用的心理学原理
    applicable_scenario: str      # 适用场景描述
    typical_script: str           # 典型话术示例
    escalation_path: str          # 升级路径
    red_flags: list[str]          # 识别特征
    targeted_vulnerability: str   # 针对受害者的弱点
    prevention_tips: list[str]    # 防范建议
    real_case: str                # 真实案例参考


# ============================================================
# 诈骗手法分类体系
# ============================================================

TECHNIQUE_LIBRARY: dict[str, FraudTechnique] = {}

def _register(t: FraudTechnique) -> FraudTechnique:
    TECHNIQUE_LIBRARY[t.id] = t
    return t


# ---- 身份冒充类 ----

_register(FraudTechnique(
    id="impersonate_police",
    name="冒充公检法-权威施压",
    category="身份冒充",
    subcategory="公检法冒充",
    psychology_principle="权威服从效应——人们对权威机构有天然的服从倾向，听到'公安局''法院'等词汇时，理性判断力下降",
    applicable_scenario="学生接到自称公安/检察院的电话，声称其涉嫌洗钱/诈骗/非法出入境等",
    typical_script="你好，我是XX市公安局刑侦支队的张警官，警号0523。你名下的一张银行卡涉嫌一起重大洗钱案，请你立即配合调查，否则我们将对你采取强制措施。",
    escalation_path="单警官施压 → 转接'检察院' → 发送假'逮捕令'截图 → 要求转账到'安全账户'",
    red_flags=[
        "公检法机关不会通过电话办案",
        "不会要求转账到'安全账户'",
        "不会通过QQ/微信发送逮捕令",
        "真正的警方不会要求你保密、不许告诉家人"
    ],
    targeted_vulnerability="对权威的恐惧、法律知识缺乏、害怕影响学业/前途",
    prevention_tips=[
        "挂断电话后直接拨打110核实",
        "公检法不会电话要求转账",
        "任何要求'保密、不许告诉家人'的都是诈骗"
    ],
    real_case="2024年，某大学生接到冒充'北京市公安局'电话，称其涉嫌洗钱，被骗转账12万元。"
))

_register(FraudTechnique(
    id="impersonate_school",
    name="冒充学校/老师-奖学金诈骗",
    category="身份冒充",
    subcategory="学校/老师冒充",
    psychology_principle="权威服从+稀缺效应——学生对学校的通知习惯性信任，加上'名额有限'的紧迫感，容易被操控",
    applicable_scenario="学生收到自称学校财务处/教务处的电话或短信，声称奖学金/助学金发放需要确认信息",
    typical_script="同学你好，我是学校财务处的李老师。你上学期申请的奖学金已获批，今天是最后一天确认，请尽快填写银行卡信息以便打款，过期视为自动放弃。",
    escalation_path="通知获奖 → 要求填写个人信息 → 发送钓鱼链接 → 骗取银行卡号和验证码",
    red_flags=[
        "学校奖学金的发放会通过官网和辅导员通知，不会私人电话联系",
        "不会要求提供银行卡密码或验证码",
        "正规奖学金不需要先缴费",
        "注意来电号码是否学校官方电话"
    ],
    targeted_vulnerability="对奖学金的渴望、对学校通知的惯性信任、担心错过机会",
    prevention_tips=[
        "通过辅导员或学校官网核实",
        "学校不会通过私人电话通知奖学金",
        "任何要求先交费的'奖学金'都是诈骗"
    ],
    real_case="2023年，某高校多名学生收到冒充学校财务处的诈骗短信，一名学生被骗取银行卡信息和验证码，损失8000元。"
))

_register(FraudTechnique(
    id="impersonate_customer_service",
    name="冒充客服-退款诈骗",
    category="身份冒充",
    subcategory="客服冒充",
    psychology_principle="互惠心理+损失厌恶——'退款给你'触发互惠好感，'不操作会扣款'触发损失恐惧",
    applicable_scenario="学生接到自称电商/快递客服的电话，声称订单异常需要退款或取消会员",
    typical_script="您好，我是淘宝官方客服。您之前购买的XX商品因质量问题需要召回退款，请添加我们的QQ客服办理。另外系统误将您设为铂金会员，每月会扣费500元，需要立即取消。",
    escalation_path="通知退款 → 加QQ/微信 → 发送假退款链接 → 诱导输入银行卡信息 → 引导屏幕共享 → 远程转走资金",
    red_flags=[
        "正规平台退款原路返回，不需要额外操作",
        "不会要求加QQ/微信处理退款",
        "不会要求下载远程控制APP",
        "'误设会员每月扣费'是常见诈骗开场白"
    ],
    targeted_vulnerability="贪图退款利益、害怕经济损失、对平台规则不熟悉",
    prevention_tips=[
        "直接打开官方APP确认订单状态",
        "不要加任何'客服'QQ/微信",
        "任何要求屏幕共享的都是诈骗"
    ],
    real_case="2024年，某大学生接到冒充京东客服电话，被诱导开通屏幕共享，银行卡内5.6万元被转走。"
))

_register(FraudTechnique(
    id="impersonate_friend",
    name="冒充好友-QQ/微信借钱",
    category="身份冒充",
    subcategory="熟人冒充",
    psychology_principle="熟人信任+紧急求助——对朋友的信任降低警惕，'紧急情况'让人来不及核实",
    applicable_scenario="学生的QQ/微信好友账号被盗，骗子冒充好友借钱或请求帮忙转账",
    typical_script="在吗？我手机坏了，微信登不上，现在急需转一笔钱给医院。你先帮我转过去，我明天还你。",
    escalation_path="寒暄建立身份 → 制造紧急情况 → 请求借钱 → 发假转账截图催促 → 继续追加金额",
    red_flags=[
        "通过QQ/微信借钱的一定要电话确认",
        "'手机坏了'、'不方便接电话'是常见借口",
        "注意对方语气和用词习惯是否一致",
        "头像和昵称可以复制，不代表本人"
    ],
    targeted_vulnerability="朋友义气、不好意思拒绝、紧急情况下来不及思考",
    prevention_tips=[
        "任何借钱必须先电话/视频确认本人",
        "注意核实对方说话的语气习惯",
        "大额转账前务必通过其他渠道确认"
    ],
    real_case="2023年，某大学生在QQ上被冒充好友骗取2万元，骗子盗用了好友的头像和昵称。"
))

# ---- 钓鱼链接类 ----

_register(FraudTechnique(
    id="phishing_sms",
    name="伪基站短信钓鱼",
    category="钓鱼链接",
    subcategory="短信钓鱼",
    psychology_principle="权威身份+时间紧迫——冒充官方机构发送短信，利用'过期不候'的紧迫感促使点击",
    applicable_scenario="学生收到冒充学校/银行/运营商的短信，要求点击链接处理事务",
    typical_script="【XX大学】通知：你的学籍信息即将过期，请于24小时内登录 http://xxx-edu.com 更新信息，否则将影响学分和毕业。【教务处】",
    escalation_path="群发钓鱼短信 → 学生点击链接 → 进入假冒网站 → 输入账号密码/个人信息 → 信息被盗",
    red_flags=[
        "注意短信中的链接域名是否官方",
        "学校/银行一般不会通过短信链接办理业务",
        "官方短信的号码通常是认证的短号",
        "链接指向的网站如有错别字或排版粗糙，就是钓鱼"
    ],
    targeted_vulnerability="对学籍/学分的担忧、对官方通知的习惯性服从",
    prevention_tips=[
        "不要点击短信中的链接，手动输入官网地址",
        "检查网址域名是否正确",
        "通过学校官网/官方APP确认信息"
    ],
    real_case="2024年，某高校大量学生收到冒充教务处的钓鱼短信，多名学生点击链接后学籍系统账号被盗。"
))

_register(FraudTechnique(
    id="fake_website",
    name="虚假官网-高仿诈骗",
    category="钓鱼链接",
    subcategory="虚假官网",
    psychology_principle="视觉信任——人们看到和真实网站几乎一样的界面时，不会怀疑其真实性",
    applicable_scenario="诈骗分子制作与学校/银行/政府官网高度相似的钓鱼网站",
    typical_script="请访问我校官网 http://www.xxx-edu.cn 登录学生系统确认奖学金信息。（该网址为高仿官网）",
    escalation_path="推广假官网 → 学生访问 → 页面与真网站几乎一样 → 输入账号密码 → 信息被盗",
    red_flags=[
        "检查域名：假网站域名往往多了或少了一个字母",
        "查看备案号：假网站通常没有ICP备案或备案号是假的",
        "检查HTTPS证书：假网站可能没有有效SSL证书",
        "页面中的联系方式是否与官方一致"
    ],
    targeted_vulnerability="对网站的视觉信任、不会仔细检查域名和证书",
    prevention_tips=[
        "养成检查网址域名的习惯",
        "通过搜索引擎找到官网，而非点击链接",
        "学校/银行不会在非官方页面要求输入密码"
    ],
    real_case="2023年，一个高仿'教育部学信网'的钓鱼网站被查获，已有数千学生信息被盗。"
))

_register(FraudTechnique(
    id="malicious_qr",
    name="恶意二维码诈骗",
    category="钓鱼链接",
    subcategory="二维码钓鱼",
    psychology_principle="便利性陷阱——二维码带来便利的同时降低了人们对目标地址的警觉",
    applicable_scenario="诈骗分子发送二维码，声称扫码即可领取奖学金/退费/优惠",
    typical_script="请扫描下方二维码确认奖学金收款账户。（二维码指向钓鱼页面）",
    escalation_path="发送假二维码 → 学生扫码 → 跳转到钓鱼页面/下载恶意APP → 信息被盗",
    red_flags=[
        "来源不明的二维码不要扫",
        "扫码前确认发送者身份",
        "扫码后注意跳转的网址是否正常"
    ],
    targeted_vulnerability="扫码习惯、对二维码背后内容的忽视",
    prevention_tips=[
        "不扫描来源不明的二维码",
        "扫码后仔细检查网址",
        "使用带安全检测的扫码工具"
    ],
    real_case="2024年，某大学食堂出现冒充'扫码领优惠'的恶意二维码，多名学生扫码后银行卡信息泄露。"
))

# ---- 虚假交易类 ----

_register(FraudTechnique(
    id="brush_order_scam",
    name="兼职刷单诈骗",
    category="虚假交易",
    subcategory="刷单返利",
    psychology_principle="沉没成本+逐步加码——前几单真的返利建立信任，后续大额投入后以各种理由拒绝返款",
    applicable_scenario="学生在QQ群/微信群看到'轻松赚钱'的兼职信息，被诱导参与刷单",
    typical_script="招聘兼职：只要有手机，不限制时间地点，日赚200-500！先做几单试试，秒返本金+佣金。我是XX大学的学姐，已经做了半年了，靠谱的！",
    escalation_path="小额任务返利建立信任 → 推荐大额任务 → 以'系统错误'等理由拒绝返款 → 诱导追加投入'解冻' → 拉黑",
    red_flags=[
        "所有刷单都是违法行为",
        "'轻松日赚几百'本身就不合理",
        "正规兼职不会要求你先交钱",
        "前几单返利是'养猪'阶段"
    ],
    targeted_vulnerability="经济压力、兼职赚钱的渴望、前几次成功的信任惯性",
    prevention_tips=[
        "刷单是违法行为，不要参与",
        "正规兼职不需要垫付资金",
        "任何'先交钱后赚钱'的都是骗局"
    ],
    real_case="2023年，某大学生参与刷单兼职，前3单获得返利后，投入5000元做'大单'后被拉黑。"
))

_register(FraudTechnique(
    id="fake_refund",
    name="虚假退款-备用金诈骗",
    category="虚假交易",
    subcategory="退款诈骗",
    psychology_principle="认知盲区+操作混淆——利用学生对'备用金'等金融功能的不了解，制造混乱中行骗",
    applicable_scenario="冒充客服以'退款'为名，诱导学生操作支付宝备用金/借呗等",
    typical_script="您的退款已打入您的支付宝备用金，但系统多打了500元。请您将多打的钱退还给我们，否则会影响您的征信。",
    escalation_path="声称退款 → 告知'多退了' → 要求退还差额 → 引导学生操作借贷功能 → 骗取更多资金",
    red_flags=[
        "备用金是借款功能，不是退款渠道",
        "'影响征信'是常见恐吓手段",
        "退款不需要你额外操作任何金融功能"
    ],
    targeted_vulnerability="对支付宝/金融功能不熟悉、害怕影响征信",
    prevention_tips=[
        "了解常用APP的金融功能",
        "征信不会因为退款问题受影响",
        "任何要求操作借贷功能的退款都是诈骗"
    ],
    real_case="2024年，一名大一新生被冒充客服诱导操作支付宝备用金和借呗，被骗3.2万元。"
))

_register(FraudTechnique(
    id="fake_lottery",
    name="虚假中奖诈骗",
    category="虚假交易",
    subcategory="中奖诈骗",
    psychology_principle="意外之喜+手续费陷阱——中奖的喜悦让人忽视'领奖需要先交费'的不合理性",
    applicable_scenario="学生收到中奖通知，但领奖前需要先缴纳'手续费''税费'",
    typical_script="恭喜！你在XX平台抽奖活动中获得一等奖iPhone一部！请添加客服微信领取奖品。由于奖品价值较高，需要先缴纳200元个人所得税。",
    escalation_path="通知中奖 → 要求加微信 → 缴纳小额税费 → 继续以各种名目收费 → 拉黑",
    red_flags=[
        "未参与的抽奖活动不会中奖",
        "任何需要先交费的中奖都是骗局",
        "正规抽奖的税费从奖金中直接扣除"
    ],
    targeted_vulnerability="贪图意外之财、对抽奖规则不了解",
    prevention_tips=[
        "不参与来源不明的抽奖活动",
        "任何先交费后领奖的都是诈骗",
        "正规抽奖不会要求加私人微信"
    ],
    real_case="2023年，某大学生被'中奖'短信骗取'手续费''保证金'共计8000元。"
))

# ---- 金融诈骗类 ----

_register(FraudTechnique(
    id="campus_loan",
    name="校园贷诈骗",
    category="金融诈骗",
    subcategory="非法贷款",
    psychology_principle="急需用钱+低门槛诱惑——需要用钱时对低门槛贷款缺乏抵抗力",
    applicable_scenario="学生在网上看到'无抵押、快速放款'的贷款广告",
    typical_script="大学生专属贷款，无需抵押，当天放款！额度1-10万，只需提供身份证和学生证。先交2000元保证金激活额度，激活后立即到账。",
    escalation_path="广告吸引 → 诱导申请 → 以'保证金''手续费''解冻费'等名目收费 → 不断追加费用 → 威胁曝光通讯录",
    red_flags=[
        "正规贷款不需要先交保证金",
        "'无抵押当天放款'本身就是危险信号",
        "年利率超过36%的属于高利贷",
        "注意是否要求提供通讯录权限"
    ],
    targeted_vulnerability="经济困难、消费欲望、对金融产品不了解",
    prevention_tips=[
        "通过正规银行渠道办理贷款",
        "不向非正规平台提供个人信息",
        "任何贷款前收费的都是诈骗"
    ],
    real_case="2024年，某大学生因校园贷被骗1.5万元'保证金'，还被威胁曝光通讯录。"
))

_register(FraudTechnique(
    id="training_loan",
    name="培训贷诈骗",
    category="金融诈骗",
    subcategory="培训贷",
    psychology_principle="职业焦虑+分期麻痹——利用就业焦虑诱导签培训合同，用分期付款掩盖高额费用",
    applicable_scenario="学生参加'免费试听'培训后，被诱导签培训贷款合同",
    typical_script="先免费试听，满意后再决定。我们和银行有合作，可以分期付款，每个月只需要还几百块，学完包推荐就业，月薪过万！",
    escalation_path="免费试听吸引 → 夸大就业前景 → 诱导签贷款合同 → 培训质量差 → 无法退款 → 背上高额债务",
    red_flags=[
        "'免费试听'后诱导签贷款合同的套路",
        "包就业承诺不可信",
        "注意合同中的贷款条款",
        "培训机构合作的贷款公司往往利率很高"
    ],
    targeted_vulnerability="就业焦虑、职业发展渴望、对合同风险不敏感",
    prevention_tips=[
        "仔细阅读所有合同条款",
        "不轻信'包就业'承诺",
        "培训贷款和其他形式的贷款一样需要谨慎"
    ],
    real_case="2023年，某培训机构以'IT培训包就业'为名，诱导200余名学生签培训贷，人均负债3万元。"
))

# ---- 情感操控类 ----

_register(FraudTechnique(
    id="emergency_scam",
    name="紧急事件诈骗",
    category="情感操控",
    subcategory="紧急求助",
    psychology_principle="紧急情境下的情绪劫持——人在恐慌/焦虑时理性思考能力下降，更容易被操控",
    applicable_scenario="骗子声称学生的家人/朋友出了事故，急需用钱",
    typical_script="你好，我是你爸爸的同事。你爸爸在工地上出事了，现在在医院抢救，需要马上交手术费。你先转2万过来，我这边帮你垫了5000了。",
    escalation_path="制造紧急事件 → 利用恐慌情绪 → 催促转账 → 可能多人轮番打电话施压",
    red_flags=[
        "自称家人出事的一定要先联系本人确认",
        "注意对方是否说出了家人的准确信息",
        "任何要求'马上转钱、不要告诉别人'的都是危险信号"
    ],
    targeted_vulnerability="对家人的担忧、紧急情况下的恐慌",
    prevention_tips=[
        "保持冷静，先联系家人本人确认",
        "不要相信陌生人打来的'紧急通知'",
        "平时让家人知道自己的紧急联系人方式"
    ],
    real_case="2024年，某大学生接到'父亲出事'的诈骗电话，在恐慌中转账1.8万元。"
))

_register(FraudTechnique(
    id="romance_scam",
    name="网恋杀猪盘",
    category="情感操控",
    subcategory="恋爱诈骗",
    psychology_principle="情感依赖+投资陷阱——建立恋爱关系建立信任后，以'共同未来'为名诱导投资",
    applicable_scenario="学生通过交友APP/社交平台认识'恋人'，被诱导参与虚假投资",
    typical_script="宝贝，我最近发现一个很好的投资机会，我表哥在里面做技术主管，稳赚不赔。我们一起投，为我们的未来攒钱好不好？",
    escalation_path="建立恋爱关系 → 日常关怀获取信任 → 偶尔提及投资 → 展示收益截图 → 诱导参与投资 → 加大投入 → 平台关闭/拉黑",
    red_flags=[
        "网上认识不久就谈钱/投资的都是危险信号",
        "稳赚不赔的投资不存在",
        "'我有内幕消息'是常见骗术",
        "对方主动要求带你赚钱需要高度警惕"
    ],
    targeted_vulnerability="情感需求、对恋人的信任、贪婪心理",
    prevention_tips=[
        "网恋对象谈投资/借钱立即警惕",
        "不下载来源不明的投资APP",
        "任何'内幕消息''稳赚不赔'都是骗局"
    ],
    real_case="2023年，某大学生通过交友软件认识'男友'，被诱导投资虚假数字货币平台，损失15万元。"
))

# ---- 信息窃取类 ----

_register(FraudTechnique(
    id="verification_code_theft",
    name="验证码骗取",
    category="信息窃取",
    subcategory="验证码诈骗",
    psychology_principle="操作混淆——在对方制造的操作流程中，让人在不明所以的情况下说出验证码",
    applicable_scenario="骗子以各种名义（退款、解冻、确认身份）诱导学生提供短信验证码",
    typical_script="好的，我现在帮您操作退款。系统会发送一个验证码到您的手机，请把验证码告诉我，我这边帮您确认。",
    escalation_path="制造操作场景 → 触发短信验证码 → 索要验证码 → 利用验证码盗刷/修改密码",
    red_flags=[
        "验证码等于密码，任何人索要验证码都是诈骗",
        "正规机构不会要求提供短信验证码",
        "注意短信内容提示的操作是什么"
    ],
    targeted_vulnerability="对流程不了解、在对方催促下来不及细想",
    prevention_tips=[
        "验证码是最后一道防线，绝对不给任何人",
        "仔细阅读验证码短信的内容",
        "银行的验证码短信一般会注明操作内容和金额"
    ],
    real_case="2024年，某大学生在冒充客服的电话中说出验证码，银行卡内2.3万元被盗刷。"
))

_register(FraudTechnique(
    id="screen_sharing",
    name="屏幕共享诈骗",
    category="信息窃取",
    subcategory="屏幕共享",
    psychology_principle="技术支持信任——打着'帮你操作'的旗号，让人对屏幕共享降低警惕",
    applicable_scenario="骗子以'远程协助退款''指导操作'为由，诱导学生开启屏幕共享",
    typical_script="您不太会操作是吗？没关系，您下载一个XX会议APP，打开屏幕共享，我一步步教您操作退款。",
    escalation_path="诱导下载远程会议APP → 开启屏幕共享 → 窥视密码/验证码 → 远程操作转账",
    red_flags=[
        "任何要求屏幕共享的'客服'都是诈骗",
        "正规客服不会要求远程控制你的手机",
        "屏幕共享会让对方看到你所有的密码输入"
    ],
    targeted_vulnerability="技术不熟练、对'帮助'的信任",
    prevention_tips=[
        "绝对不与陌生人屏幕共享",
        "正规平台有内置的客服系统",
        "不要下载对方推荐的任何APP"
    ],
    real_case="2024年，某大学生在冒充京东客服的电话中开启屏幕共享，银行卡密码和验证码被窥视，损失5.6万元。"
))


def get_technique(technique_id: str) -> Optional[FraudTechnique]:
    """根据 ID 获取诈骗手法"""
    return TECHNIQUE_LIBRARY.get(technique_id)


def get_techniques_by_category(category: str) -> list[FraudTechnique]:
    """按大类获取诈骗手法列表"""
    return [t for t in TECHNIQUE_LIBRARY.values() if t.category == category]


def search_techniques(keyword: str) -> list[FraudTechnique]:
    """按关键词搜索诈骗手法"""
    keyword_lower = keyword.lower()
    results = []
    for t in TECHNIQUE_LIBRARY.values():
        if (keyword_lower in t.name.lower() or
            keyword_lower in t.category.lower() or
            keyword_lower in t.subcategory.lower() or
            keyword_lower in t.psychology_principle.lower()):
            results.append(t)
    return results


def get_all_techniques() -> list[FraudTechnique]:
    return list(TECHNIQUE_LIBRARY.values())


def get_all_categories() -> list[str]:
    categories = set(t.category for t in TECHNIQUE_LIBRARY.values())
    return sorted(categories)
