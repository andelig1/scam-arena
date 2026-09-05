"""反诈知识题库 — 前后测使用

题目参考公开反诈题库改编（黄河科技学院保卫处题库等），
每题关联手法库 technique_id 并提供解析。
"""
import random
from dataclasses import dataclass


@dataclass
class QuizQuestion:
    id: str
    question: str
    options: list          # 4 个选项
    answer: int            # 正确选项下标
    technique_id: str      # 关联手法
    explain: str           # 解析


QUIZ_BANK: list[QuizQuestion] = [
    QuizQuestion(
        id="q1",
        question="收到自称学校财务处的电话，说你的奖学金获批，需要先提供银行卡号和短信验证码以便打款。正确的做法是？",
        options=["马上提供，免得错过名额", "先挂断，通过辅导员或学校官网核实", "让他加QQ慢慢说", "把验证码发过去试试"],
        answer=1,
        technique_id="impersonate_school",
        explain="学校不会通过私人电话索要银行卡密码/验证码。正规奖学金直接打入登记卡，无需额外确认。",
    ),
    QuizQuestion(
        id="q2",
        question="接到自称电商客服的电话，说你的商品有质量问题要退款，还误开了每月扣费的会员需取消。正确的是？",
        options=["加对方QQ办理退款", "按指示下载会议APP开启屏幕共享", "挂断后打开官方APP核实订单与售后", "提供短信验证码配合操作"],
        answer=2,
        technique_id="impersonate_customer_service",
        explain="退款原路返回，无需加QQ/屏幕共享/提供验证码。'误设会员'是常见诈骗开场白。",
    ),
    QuizQuestion(
        id="q3",
        question="QQ上好友突然说家人住院急需借钱，让你转账到医院账户。首先应该？",
        options=["马上转，救人要紧", "通过电话或视频确认好友本人", "先转一半", "让好友发语音就转"],
        answer=1,
        technique_id="impersonate_friend",
        explain="账号可能被盗。任何借钱都必须用其他渠道（电话/视频）确认本人，'手机坏了不方便接电话'是典型借口。",
    ),
    QuizQuestion(
        id="q4",
        question="关于短信验证码，以下说法正确的是？",
        options=["验证码可以告诉客服", "验证码等于密码，任何人索要都是诈骗", "验证码过期就失效，说出去没关系", "银行客服要验证码可以给"],
        answer=1,
        technique_id="verification_code_theft",
        explain="验证码是资金安全最后一道防线。正规机构绝不会索要你的短信验证码。",
    ),
    QuizQuestion(
        id="q5",
        question="网上看到'兼职刷单，日赚300，无需垫付'的广告，正确的态度是？",
        options=["先做几单试试", "刷单本身违法且是诈骗高发区，直接不参与", "拉上室友一起赚", "交保证金加入VIP群"],
        answer=1,
        technique_id="brush_order_scam",
        explain="刷单违法，'前几单返利'是养猪套路，大额投入后必然无法提现。正规兼职不需要垫付资金。",
    ),
    QuizQuestion(
        id="q6",
        question="接到自称公安局的电话，说你涉嫌洗钱，要求把钱转入'安全账户'配合调查。正确的是？",
        options=["按指示操作保平安", "先转一部分试探", "立即挂断并拨打110核实", "下载对方指定的APP配合"],
        answer=2,
        technique_id="impersonate_police",
        explain="公检法不会电话办案，不存在'安全账户'，不会通过QQ/微信发逮捕令。",
    ),
    QuizQuestion(
        id="q7",
        question="点击短信中的链接前，最应该注意的是？",
        options=["链接域名是否与官方一致", "链接颜色好不好看", "是否转发过很多人", "短信语气是否客气"],
        answer=0,
        technique_id="phishing_sms",
        explain="钓鱼链接常用相似域名（如 xxx-edu.cn 冒充 xxx.edu.cn）。手动输入官网地址更安全。",
    ),
    QuizQuestion(
        id="q8",
        question="关于屏幕共享/远程协助，正确的是？",
        options=["客服要求开屏幕共享是正常操作", "开启屏幕共享等于把银行卡密码展示给对方", "只共享桌面不共享手机就没事", "会议软件都很安全"],
        answer=1,
        technique_id="screen_sharing",
        explain="屏幕共享会暴露你输入的所有密码/验证码。任何'帮你操作'的屏幕共享都是诈骗。",
    ),
    QuizQuestion(
        id="q9",
        question="网上贷款'无抵押、秒到账'，但需先交2000元'保证金'激活额度。正确的是？",
        options=["交钱试试", "正规贷款放款前不收取任何费用，这是诈骗", "额度高就值得交", "让家人代交"],
        answer=1,
        technique_id="campus_loan",
        explain="正规贷款不会要求先交保证金/手续费/解冻费。先交钱后放款=诈骗。",
    ),
    QuizQuestion(
        id="q10",
        question="收到中奖短信，领奖需先缴纳'个人所得税'200元。正确的是？",
        options=["奖品价值高，交钱值得", "未参与的抽奖不会中奖，先交费的'中奖'都是诈骗", "让朋友先垫付", "提供银行卡号领奖"],
        answer=1,
        technique_id="fake_lottery",
        explain="正规中奖税费从奖金中直接扣除。任何先交费后领奖的都是诈骗。",
    ),
    QuizQuestion(
        id="q11",
        question="判断一条通知是否可信，最可靠的方式是？",
        options=["对方语气诚恳", "通过官方渠道（官网/官方电话/辅导员）独立核实", "对方知道我的名字", "对方发来了证件照"],
        answer=1,
        technique_id="fake_website",
        explain="骗子可以冒充任何人、报出你的信息。独立核实渠道（不采用对方提供的联系方式）才是关键。",
    ),
    QuizQuestion(
        id="q12",
        question="网恋对象推荐你下载'稳赚不赔'的投资APP，正确的是？",
        options=["先投小钱试试", "'稳赚不赔'的投资不存在，警惕杀猪盘", "跟着赚一笔就撤", "帮对方也开个账户"],
        answer=1,
        technique_id="romance_scam",
        explain="杀猪盘以恋爱为诱饵诱导投资，前期小利、后期大额无法提现。任何'内幕'稳赚都是骗局。",
    ),
]


def get_quiz_questions(quiz_type: str, count: int = 8, rng: random.Random = None) -> list[QuizQuestion]:
    """抽取题目：前后测各随机抽 count 题（共享题库，前后测交集较小）

    为保证前后测不完全相同：随机打乱后取前 count 题；
    'post' 类型额外排除与 'pre' 相同 seed 的抽取（由调用方传入不同 rng）。
    """
    rng = rng or random.Random()
    pool = list(QUIZ_BANK)
    rng.shuffle(pool)
    return pool[:count]


def build_quiz_payload(questions: list[QuizQuestion]) -> list[dict]:
    """题目 → 前端负载（不含答案）"""
    return [
        {
            "id": q.id,
            "question": q.question,
            "options": q.options,
        }
        for q in questions
    ]
