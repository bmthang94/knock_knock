"""信赖邀约事件档案：全部事件相关中文文字只放这里，其他模块不写事件文字。

来源（guide 级，未在 PlayCover 实拍核对，见 docs/gameplay/knock-knock.md）：

- 本（Ben）：
  - 米游社 本-信赖档案 https://www.miyoushe.com/zzz/article/66054182
  - 米游社 代理人信赖爽约记录·本篇 https://www.miyoushe.com/zzz/article/57529526
  - HoYoLAB Build your trust with Ben https://www.hoyolab.com/article/31392580
  - Game8 The Needle and the Caviar Can https://game8.co/games/Zenless-Zone-Zero/archives/462047
  - 攻略冲突说明：Prima/Gameland 把第 3 段推荐写成「复古爵士」，Game8/HoYoLAB/米游社
    写「自由蓝调」。按中文米游社与 Game8 采用 自由蓝调；实拍不符以实拍为准并停手上报。
- 安东（Anton，仅离线数据）：
  - 18183 安东邀约选择流程 https://www.18183.com/gonglue/202407/4893929.html

联系人别名说明：`od_agent` 来源的名字（`本`/`安东`）只是 OD agent.py 里登记的角色名
（src/zzz_od/game_data/agent.py:231-232），**不证明** knock knock 联系人列表里显示的就是它；
长名来自攻略，同样未实拍。匹配只用归一化后的整串相等。
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Source(str, Enum):
    """每条规则的证据来源标签。"""

    GUIDE = 'guide'        # 只来自攻略，未实拍
    OBSERVED = 'observed'  # 本机 PlayCover 实拍/OCR 确认
    UNKNOWN = 'unknown'    # 没有证据，不允许编
    OD_AGENT = 'od_agent'  # OD agent.py 登记的角色名（不证明联系人列表的显示）


@dataclass(frozen=True)
class ContactName:
    """一个联系人别名及其出处。"""

    text: str
    source: Source
    origin: str  # 具体出处（文件:行 / 攻略链接说明）


@dataclass(frozen=True)
class Step:
    """对话一步。

    answers: 这一步允许点的答案文字。必选步有它的一个答案；中性步列出明确允许的
    答案文字，空 tuple = 无证据（UNEVIDENCED），运行时绝不按位置猜点。
    prompt_anchors: 能识别这一步的对话行文字；尚未实拍的步骤可以留空。
    """

    step_id: str
    answers: tuple[str, ...]
    source: Source
    prompt_anchors: tuple[str, ...] = ()
    required: bool = False


@dataclass(frozen=True)
class EventProfile:
    """一个代理人一次信赖邀约事件的全部数据。"""

    character_id: str
    event_id: str
    contacts: tuple[ContactName, ...]  # 联系人别名（等长归一匹配用）
    invite_anchor: str                 # 邀约短信回复锚点
    invite_source: Source
    title: str                         # 日程里的邀约标题
    destination: tuple[str, str]       # 日程里的会面地点（区域, 地点）
    periods: tuple[str, ...]           # 可选时段
    steps: tuple[Step, ...]            # 对话步骤
    terminal_anchors: tuple[str, ...]  # 事件结束专属文字锚点；空 = 无证据，永不判完成
    terminal_source: Source
    steps_verified: bool               # 步骤是否已实拍核对
    notes: str = ''
    transport_destination: tuple[str, str] | None = None  # 已知的 OD 地图传送点

    @property
    def contact_names(self) -> tuple[str, ...]:
        """别名文字列表（向后兼容）。"""
        return tuple(c.text for c in self.contacts)


BEN = EventProfile(
    character_id='ben',
    event_id='needle_caviar_can',
    contacts=(
        ContactName('本', Source.OD_AGENT, 'OD agent.py:232'),
        ContactName('本·比格', Source.GUIDE, 'miyoushe 66054182 本·比格'),
    ),
    invite_anchor='一起去埃珐的音像店听CD吧？',
    invite_source=Source.GUIDE,
    title='唱针和鱼子酱罐头',
    destination=('六分街', '音像店'),
    periods=('上午', '下午', '夜晚'),
    steps=(
        Step('q1', (), Source.UNKNOWN),
        Step('q2', (), Source.UNKNOWN),
        Step('freedom_blues', ('自由蓝调',), Source.GUIDE, required=True),
        Step('q4', (), Source.UNKNOWN),
    ),
    terminal_anchors=(),  # Ben 结束画面文字 unknown：无证据，永不判完成
    terminal_source=Source.UNKNOWN,
    steps_verified=False,
    notes='攻略冲突按米游社/Game8 采用自由蓝调；中性步骤与结束证据需 PlayCover 实拍。',
    transport_destination=('六分街', '音像店'),
)

BEN_LUMINA_COMPLETION = 'ben_lumina_reward_and_tracker_cleared'

BEN_LUMINA_SQUARE = EventProfile(
    character_id=BEN.character_id,
    event_id='cat_dog_bangboo_bear',
    contacts=BEN.contacts,
    invite_anchor='',
    invite_source=Source.UNKNOWN,
    title='猫与狗与邦布与熊',
    destination=('光映广场', '观景看台'),
    periods=(),
    steps=(
        Step('ask_what_happened', ('发生什么事了！',), Source.OBSERVED,
             prompt_anchors=('有话可以好好说！',)),
        Step('ask_about_cat', ('本听得懂猫说话啊？',), Source.OBSERVED,
             prompt_anchors=('狗真是没教养的动物！',)),
        Step('ask_about_dog', ('你还听得懂狗说话啊？',), Source.OBSERVED,
             prompt_anchors=('有教养的动物才不会嚼别人舌根呢！',)),
        Step('new_eridu_daily_life', ('这就是新艾利都的日常',), Source.OBSERVED,
             prompt_anchors=('本来是想和您一起来散散步',)),
    ),
    terminal_anchors=(BEN_LUMINA_COMPLETION,),
    terminal_source=Source.OBSERVED,
    steps_verified=True,
    notes='PlayCover 实拍确认四个回复及最终信赖奖励。报刊亭到会面点的路线尚未验证。',
)

ANTON = EventProfile(
    character_id='anton',
    event_id='full_metal_soundwave',
    contacts=(
        ContactName('安东', Source.OD_AGENT, 'OD agent.py:231'),
        ContactName('安东·伊万诺夫', Source.GUIDE, '18183 guide / ZZZ wiki name; unverified'),
    ),
    invite_anchor='去「吟游唱针」听唱片吧',
    invite_source=Source.GUIDE,
    title='全金属音浪',
    destination=('六分街', '音像店'),
    periods=(),  # 可选时段未知
    steps=(
        Step('texture', ('震撼人心的质感',), Source.GUIDE, required=True),
    ),
    terminal_anchors=(),
    terminal_source=Source.UNKNOWN,
    steps_verified=False,
    notes='仅离线数据，不开实机；目的地攻略只说六分街唱片店，待确认。',
    transport_destination=('六分街', '音像店'),
)

@dataclass(frozen=True)
class CleanupEnd:
    """某角色「旧邀约会话已处理」的最后一句（数据，不是 EventProfile，不是完成事件）。

    只用于只读诊断：右栏最后一条消息等于其中一句 + 以上为最新 + 该角色左栏行无标记，
    才算旧信已处理。绝不代表任何约会/信赖事件完成。
    """

    character_id: str
    phrases: tuple[str, ...]
    source: Source
    origin: str


CLEANUP_ENDS: dict[str, CleanupEnd] = {
    'ben': CleanupEnd(
        character_id='ben',
        phrases=('改天等您有空的时候，我们再约吧！',),
        source=Source.OBSERVED,
        origin='2026-11-29 real PlayCover newday_p2_end.png / novelty b26e28bbfcbb（UID 已涂黑）',
    ),
}


PROFILES: dict[str, EventProfile] = {p.event_id: p for p in (BEN, BEN_LUMINA_SQUARE, ANTON)}


def get_profile(event_id: str) -> EventProfile | None:
    """按事件 ID 取档案，不存在返回 None。"""
    return PROFILES.get(event_id)
