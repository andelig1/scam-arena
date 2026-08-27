"""联系方式注册表 — 防幻觉核心组件

统一管理游戏中所有电话号码和链接的注册与路由。
诈骗分子给出的号码/链接必须在此注册后才'真实存在'。
"""
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class FakePhoneEntry:
    phone_number: str
    fraudster_role: str
    institution: str
    description: str


@dataclass
class PhishingLinkEntry:
    link_id: str
    link_text: str
    page_theme: str
    difficulty: int


@dataclass
class RealContact:
    institution_name: str
    phone: str
    website: str
    description: str


class ContactRegistry:
    """游戏世界中的联系方式注册表"""

    def __init__(self):
        self.fake_phones: dict[str, FakePhoneEntry] = {}
        self.fake_links: dict[str, PhishingLinkEntry] = {}
        self.real_contacts: dict[str, RealContact] = {}
        self._link_counter: int = 0

    # ---- 注册 ----

    def register_fake_phone(self, number: str, fraudster_role: str,
                            info: dict) -> None:
        """注册诈骗方提供的假电话号码"""
        self.fake_phones[number] = FakePhoneEntry(
            phone_number=number,
            fraudster_role=fraudster_role,
            institution=info.get("institution", "未知机构"),
            description=info.get("description", ""),
        )

    def register_phishing_link(self, link_text: str, page_theme: str,
                               difficulty: int) -> str:
        """注册钓鱼链接，返回 link_id"""
        self._link_counter += 1
        link_id = f"link_{self._link_counter}"
        self.fake_links[link_id] = PhishingLinkEntry(
            link_id=link_id,
            link_text=link_text,
            page_theme=page_theme,
            difficulty=difficulty,
        )
        return link_id

    def register_real_contact(self, name: str, phone: str, website: str,
                              description: str = "") -> None:
        """注册真实机构联系方式（从场景 ground_truth 加载）"""
        self.real_contacts[name] = RealContact(
            institution_name=name,
            phone=phone,
            website=website,
            description=description,
        )

    # ---- 查询 ----

    def resolve_phone(self, number: str) -> dict:
        """解析电话号码的路由结果

        Returns:
            {"route": "fake"|"real"|"not_found", "info": ...}
        """
        # 检查是否为诈骗方注册的假号码
        if number in self.fake_phones:
            entry = self.fake_phones[number]
            return {
                "route": "fake",
                "info": {
                    "entry": entry,
                    "answered_by": entry.fraudster_role,
                    "institution": entry.institution,
                }
            }

        # 检查是否为真实官方号码
        for name, contact in self.real_contacts.items():
            if contact.phone == number:
                return {
                    "route": "real",
                    "info": {
                        "institution": name,
                        "contact": contact,
                    }
                }

        return {"route": "not_found", "info": {}}

    def resolve_link(self, link_id: str) -> dict:
        """解析链接的路由结果

        Returns:
            {"exists": bool, "entry": PhishingLinkEntry|None}
        """
        if link_id in self.fake_links:
            return {"exists": True, "entry": self.fake_links[link_id]}
        return {"exists": False, "entry": None}

    def get_link_by_id(self, link_id: str) -> Optional[PhishingLinkEntry]:
        return self.fake_links.get(link_id)

    # ---- 状态 ----

    def get_fake_phones_list(self) -> list:
        return [
            {"number": e.phone_number, "institution": e.institution}
            for e in self.fake_phones.values()
        ]

    def get_all_links(self) -> list:
        return [
            {"link_id": e.link_id, "link_text": e.link_text}
            for e in self.fake_links.values()
        ]
