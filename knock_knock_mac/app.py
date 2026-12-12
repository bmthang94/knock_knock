"""knock knock 自动邀约（键鼠方案）。

输入全部走键鼠：鼠标点坐标、键盘按键。不再使用虚拟手柄。

**为什么键鼠能驱动绝区零（这次实测的结论）**：绝区零进程是提权运行的，
非管理员进程发过去的键鼠会被 Windows UIPI 挡掉，只有内核级虚拟手柄能绕过 ——
第一版就是这样误判成「只能用手柄」。一条龙启动器本身用 pyuac 提权，插件跑在
框架进程里天然有注入权限。所以本插件跑之前会核对提权状态，没提权就直接报错，
免得又出现「点了没反应」的假象。

实机跑通的链路（2026-11-18，提权进程 + 游戏窗口置前）：

0. **先传送到「录像店-房间」**——knock knock 只能在录像店范围内用。
   复用框架的 `Transport`（和录像店营业、情报板那些应用同一套写法），它会
   自己处理"不在大世界 / 在地图页 / 在战斗中"等情况。
1. 大世界按 **Q** 唤出 knock knock（点右下角「信息」图标是兜底）。
   **按 Q 打开的界面默认停在「会话」tab**，所以进来先点最左边的 tab。
2. 联系人列表每项两行：名字 + 状态。**状态决定能不能邀**：
   - `在线` → 今天还没邀过，可以点；
   - `联络中` → 今天已经邀过，跳过。
   顺序按用户要求：**从列表最上面开始**，能约就约，约不了往下点下一个。
3. 点右侧卡片的「邀约」按钮，按结果分三路：
   - 弹「信赖等阶已满」→ 点「取消」，换下一个（默认焦点在「确认」，绝不能点确认）；
   - 进对话 → 反复点 REPLY / 对话框，直到出结束界面；
   - 结束界面两种：「开始邀约同行」直接点；「上午/下午/夜晚/凌晨 + 加入日程」
     要先点时段，再点「加入日程」。
4. 完成后回联系人列表，继续下一个。
5. **按流程走完即算成功**：结束界面出来了就算这次邀约做完，不管左上
   「剩余邀约N/3」有没有下降。那个计数只在联系人页读得到，还可能读成 -1，
   拿它当成功判据会误判；它只用来做「已经 0/3 就提前收工」的兜底。
"""

from __future__ import annotations

import ctypes
import re
from pathlib import Path
import sys
import time
from typing import TYPE_CHECKING

import cv2
import numpy as np

from one_dragon.base.config.notify_config import NotifyDetailMode
from one_dragon.base.geometry.point import Point
from one_dragon.base.geometry.rectangle import Rect
from one_dragon.base.operation.application import application_const
from one_dragon.base.operation.operation_edge import node_from
from one_dragon.base.operation.operation_node import operation_node
from one_dragon.base.operation.operation_round_result import OperationRoundResult
from one_dragon.utils import cv2_utils, str_utils
from one_dragon.utils.debug_utils import save_debug_image
from one_dragon.utils.i18_utils import gt
from one_dragon.utils.log_utils import log
from zzz_od.application.zzz_application import ZApplication
from zzz_od.operation.transport import Transport

from . import const
from . import screen as sc
from .config import KnockKnockConfig
from .trust.decisions import (
    EncounterAction,
    OcrItem,
    ScheduleEntry,
    ScheduleObservation,
    ScheduleState,
    choose_unique,
    classify_schedule,
    decide_invite,
    decide_start,
    verify_invite_target,
)
from .trust.chat_list import (
    ScheduleEntryAccumulator,
    done_titles_from_rows,
    entries_from_rows,
    parse_chat_rows,
)
from .trust.list_scan import (
    TRUST_SCAN_MAX_SCROLLS,
    TRUST_SCAN_STEP,
    TRUST_SCAN_STABLE_READS,
    scan_list,
)
from .trust.encounter_runner import EncounterRunner
from .trust import lumina
from .trust.learn_policy import StoryOption, choose_reply
from .trust.novelty import NoveltyLog
from .trust.route_history import RewardObs, RouteHistory, make_context
from .trust.ocr_observer import observe_encounter
from .trust.ports import TRUST_LOOP_WAIT, TrustPorts
from .trust.profiles import ANTON, BEN, BEN_LUMINA_SQUARE, CLEANUP_ENDS, PROFILES, EventProfile
from .trust.progress import (
    _pending_key,
    AppointmentRecord,
    ProgressStore,
    ProgressUnreadable,
    Stage,
    appointment_key,
)
from .trust.textnorm import contains as trust_contains, equals as trust_equals, normalize
from .quest import chain as quest_chain
from .quest.adapter import make_quest_ports
from .quest.errors import ReasonCode
from .quest.profile_loader import ProfileInvalid, load_bundled_profiles, load_trust_profiles
from .quest.ports import QuestPorts
from .quest.profiles import QuestProfile
from .quest.progress import QuestProgressStore, quest_progress_path
from .quest.navigator import NavConfig
from .quest.runner import QuestConfig, confirm_contacts
from .quest.trust_task import TrustTaskRunner
from .quest.runlog import QuestRunLog, RunResult, RunSummary, RunlogUnwritable, run_logged

def _file_sha(path: str) -> str:
    import hashlib
    try:
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:16]
    except OSError:
        return '?'


# 模块导入当刻的源码哈希：证明「已加载代码」而不是「磁盘上现在的文件」
_APP_SHA_AT_IMPORT: str = _file_sha(__file__)

if TYPE_CHECKING:
    from numpy import ndarray

    from one_dragon.base.operation.operation_base import OperationResult
    from zzz_od.context.zzz_context import ZContext


def is_process_elevated() -> bool:
    """当前进程是否有管理员权限。

    绝区零自己是提权进程，非提权的键鼠事件会被 Windows 拦掉，
    所以这个前提必须显式检查，否则表现就是「脚本在跑但游戏没反应」。
    """
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


class AgentRow:
    """联系人列表里的一行：名字 + 状态 + 可点击的中心点。"""

    def __init__(self, name: str, center: Point, status: str) -> None:
        self.name: str = name
        self.center: Point = center
        self.status: str = status

    @property
    def available(self) -> bool:
        """这个代理人今天还能邀约吗（状态是「在线」而不是「联络中」）。"""
        for word in sc.STATUS_BUSY:
            if str_utils.find_by_lcs(word, self.status, percent=0.85):
                return False
        for word in sc.STATUS_AVAILABLE:
            if str_utils.find_by_lcs(word, self.status, percent=0.85):
                return True
        return False

    def __repr__(self) -> str:
        return (
            f'AgentRow({self.name!r}, {self.center}, {self.status!r}, '
            f'available={self.available})'
        )


# ─── 日程卡视觉证据纯函数（real 帧 2026-11-28 标定；脉冲边框所以阈值宽松） ───
CARD_SELECTED_MIN = 0.20   # 选中：黄绿高亮像素占比 >= 0.20（实机选中 0.368/0.38）
CARD_UNSELECTED_MAX = 0.10  # 未选中 <= 0.10（实机未选 0.042/0.035/0.0）
JOIN_ENABLED_MIN_MAX = 200     # 加入日程可用：灰度 max >= 200（实机 255）
JOIN_ENABLED_MIN_FRAC = 0.015  # 且 >150 像素占比 >= 0.015（实机 0.031）
JOIN_DISABLED_MAX = 130        # 不可用：max <= 130 且 frac150 == 0（实机 105/0.0）


def yellow_green_fraction(region) -> float:
    """区域里「黄绿高亮」（R>150 且 G>170 且 B<120）像素占比。选中徽章的颜色证据。"""
    import numpy as _np
    if region.size == 0:
        return 0.0
    arr = region
    mask = (arr[:, :, 2] > 150) & (arr[:, :, 1] > 170) & (arr[:, :, 0] < 120)
    return float(mask.mean())


def join_gray_stats(region) -> tuple[float, float]:
    """加入日程条区灰度 (max, >150 占比)。可用 = 亮白文字/底，不可用 = 灰。"""
    import numpy as _np
    if region.size == 0:
        return 0.0, 0.0
    gray = region.astype(_np.float64).mean(axis=2)
    return float(gray.max()), float((gray > 150).mean())


def classify_selected(frac: float) -> str:
    """selected / unselected / ambiguous（脉冲边框 => 中间带绝不猜）。"""
    if frac >= CARD_SELECTED_MIN:
        return 'selected'
    if frac <= CARD_UNSELECTED_MAX:
        return 'unselected'
    return 'ambiguous'


def classify_join_enabled(max_gray: float, frac150: float) -> str:
    """enabled / disabled / ambiguous。"""
    if max_gray >= JOIN_ENABLED_MIN_MAX and frac150 >= JOIN_ENABLED_MIN_FRAC:
        return 'enabled'
    if max_gray <= JOIN_DISABLED_MAX and frac150 == 0.0:
        return 'disabled'
    return 'ambiguous'


SCHEDULE_EVIDENCE_KEYWORDS = (
    '月', '日', '星期', '周', '上午', '下午', '夜晚', '凌晨',
    '时', '分', '前往', '地点', '沿江', '步道', '剩余', '已到', '过期',
)


def schedule_evidence_quotes(labels: list) -> list:
    """只按原文摘出含日程线索词的 OCR 文字，不做任何推断。

    到期/时间状态一律不写死：除非某个标签字面写出来，否则保持 unknown。
    """
    out = []
    for t in labels or []:
        if not isinstance(t, str):
            continue
        if any(k in t for k in SCHEDULE_EVIDENCE_KEYWORDS):
            out.append(t)
    return out


class KnockKnockApp(ZApplication):
    """在录像店打开 knock knock，挑在线的代理人发邀约并走完对话，每天最多 3 次。"""

    def __init__(self, ctx: ZContext) -> None:
        ZApplication.__init__(
            self,
            ctx=ctx,
            app_id=const.APP_ID,
            op_name=const.APP_NAME,
        )
        self.config: KnockKnockConfig = self.ctx.run_context.get_config(
            app_id=const.APP_ID,
            instance_idx=self.ctx.current_instance_idx,
            group_id=application_const.DEFAULT_GROUP_ID,
        )
        self.invite_done: int = 0
        # 已经点过几次「邀约」（不管成没成）。用来卡「尝试次数上限」
        self.invite_attempts: int = 0
        self.scanned_names: set[str] = set()
        self.trust_full_count: int = 0
        self.current_agent: str = ''
        self.remain_before: int = -1
        self.no_available_found: bool = False
        # 需要在挑选代理人前把列表滚回顶部
        self._need_scroll_top: bool = True
        self._homing_steps: int = 0
        # 进入前控制器的后台模式状态，退出时还原
        self._prev_background_mode: bool | None = None
        # ─── Ben 信赖目标模式（实验性 opt-in，默认关）───
        self.trust_ports: TrustPorts = TrustPorts(
            read_schedule=self._live_read_schedule, playcover_ben_route=sys.platform == 'darwin',
        )
        # 进度文件路径：None 时从配置文件位置推导（见 _trust_store）
        self.trust_progress_path: Path | None = None
        self.trust_invites_sent: int = 0
        self.trust_completed: int = 0
        self.trust_stop_reason: str = ''
        self._trust_profile: EventProfile | None = None
        self._trust_entry = None  # 日程核对时匹配到的 ScheduleEntry
        self._trust_key: str | None = None
        self._trust_reply_clicked: bool = False
        self._trust_period_verified: bool = False

    def handle_init(self) -> None:
        import uuid as _uuid

        log.info('薇薇安要和法厄同把日子过好')
        self.invite_done = 0
        self.invite_attempts = 0
        self.scanned_names = set()
        self.trust_full_count = 0
        self.current_agent = ''
        self.remain_before = -1
        self.no_available_found = False
        self._need_scroll_top = True
        self.trust_invites_sent = 0
        self.trust_completed = 0
        self.trust_stop_reason = ''
        self._trust_profile = BEN if self.config.ben_trust_enabled else None
        self._trust_entry = None
        self._trust_key = None
        self._trust_reply_clicked = False
        self._trust_period_verified = False
        self._quest_stop_code = None
        self._quest_run_id = _uuid.uuid4().hex[:8]
        self._quest_summary = None
        self._trust_last_items: list = []
        self._learn_settle_count = 0
        self._learn_choices_made = 0
        self._clock_back_clicks = 0
        self._clock_rounds = 0
        self._clock_run_id = _uuid.uuid4().hex[:8]
        if self._trust_profile is not None or self._learn_mode():
            self._log_trust_identity()
        self._homing_steps = 0
        self._use_keyboard_mouse()

    def _log_trust_identity(self) -> None:
        """目标模式启动时记一行「实际加载的代码」：路径 + 源码哈希 + 端口配置（测试身份证明用）。"""
        import hashlib
        import os

        from . import trust as trust_pkg
        from .trust import chat_list

        def digest(path: str) -> str:
            try:
                return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:16]
            except OSError:
                return '?'

        ports = self.trust_ports
        log.info(
            f'[trust-identity] pid={os.getpid()} app={os.path.realpath(__file__)}#{digest(__file__)} loaded_sha={_APP_SHA_AT_IMPORT} '
            f'chat_list={os.path.realpath(chat_list.__file__)}#{digest(chat_list.__file__)} '
            f'trust_pkg={os.path.realpath(trust_pkg.__file__)} app_id={const.APP_ID} '
            f'ben_enabled={self.config.ben_trust_enabled} learn_enabled={self._learn_mode()} period={self.config.ben_trust_period} '
            f'ports={{read_schedule:{ports.read_schedule is not None},'
            f'period_buttons:{ports.period_buttons is not None},'
            f'screen_recognizer:{ports.screen_recognizer is not None},'
            f'travel_gate:{ports.travel_gate is not None}}}'
        )

    def after_operation_done(self, result: OperationResult) -> None:
        self._restore_input_mode()
        try:
            self._push_summary(result)
        except Exception:
            log.error('推送 knock knock 邀约摘要失败', exc_info=True)
        ZApplication.after_operation_done(self, result)

    def _push_summary(self, result: OperationResult) -> None:
        """任务结束后推送"今天成功邀约了几次"，按本应用的节点通知设置发送。

        为什么放在这里而不是某个节点上：手动停在半路、次数用完提前收工、
        异常中断都发生在不同节点，只有停止这一刻能拿到最终的成功次数。

        规则跟框架的节点通知保持一致：
        - 关闭：不发；
        - 仅失败：只在任务失败时发；
        - 合并：放进通知池，由框架在应用结束时并入合并消息；
        - 逐条：直接推一条。
        """
        if self.ctx.run_context.is_context_stop:
            return
        if not self.ctx.notify_config.enable_notify:
            return
        if not self.ctx.run_context.is_app_need_notify(self.app_id):
            return
        mode = self.ctx.notify_config.get_app_detail_mode(self.app_id)
        if mode == NotifyDetailMode.OFF.value.value:
            return
        if mode == NotifyDetailMode.ERROR_ONLY.value.value and result.success:
            return

        content = self._summary_text(result)
        if content == '':
            return
        if mode == NotifyDetailMode.MERGE.value.value:
            self.ctx.run_context.notify_pool.add(content=content)
        else:
            self.ctx.push_service.push_async(
                title=self.ctx.notify_config.title,
                content=content,
            )

    def _summary_text(self, result: OperationResult) -> str:
        """摘要正文：成功次数是主信息，尝试次数和跳过数用来解释为什么没做满。"""
        head = (f"{gt('任务')}「{gt(const.APP_NAME)}」"
                f"{gt('成功邀约')} {self.invite_done}/{self.config.daily_invite_limit} {gt('次')}")

        detail = (f"{gt('尝试')} {self.invite_attempts}/{self.config.max_invite_attempts} {gt('次')}，"
                  f"{gt('信赖已满跳过')} {self.trust_full_count} {gt('个')}")
        lines = [head, detail]

        if not result.success:
            # 停止原因常带「；」后的细节，推送只取第一段
            reason = str(result.status).split('；')[0] if result.status else ''
            if reason:
                lines.append(f"{gt('结束原因')}：{reason}")
        return '\n'.join(lines)

    # ─── 输入层：键鼠 ─────────────────────────────────────────

    # ─── 截图：统一转成 BGR ──────────────────────────────────

    def screenshot(self) -> ndarray:
        """取截图，并把通道转成 **BGR** 再交给下游。

        **这个覆写不能省。** 框架的截图器（bitblt / GDI）输出的是 **RGB**
        （`gdi_screencapper_base.py` 里 `COLOR_BGRA2RGB`），框架内部
        `find_character_avatars` / `template_info` 这些也按 RGB 写。
        但 OpenCV 的颜色判据习惯按 BGR 用，本插件所有颜色常量（红色感叹号、
        白色选项条、tab 黄色高亮）都是按 BGR 写的。

        不转就会这样（实测）：红色感叹号在 RGB 数组里被当成 BGR 读，红蓝颠倒，
        变成"蓝色圆点"，检测结果 0 个 —— 现象就是「明明有过期邀约却识别不到」。
        实测对比：同一帧画面，按 BGR 解释 0 个，交换 R/B 后 3 个。

        覆写一处比改 27 个调用点可靠。
        """
        screen = ZApplication.screenshot(self)
        if screen is None:
            return screen
        return cv2.cvtColor(screen, cv2.COLOR_RGB2BGR)

    def _use_keyboard_mouse(self) -> None:
        """切到前台键鼠模式并把游戏窗口置前。

        两件事都不能省：
        - 全局配置可能是后台手柄模式，那时 `controller.click()` 走 PostMessage，
          绝区零不认；
        - 键鼠事件只作用在**前台窗口**，窗口没置前等于白按。
        """
        if sys.platform == 'win32' and not is_process_elevated():
            # 只警告不阻断：某些环境下用户用其他方式提权，硬失败反而挡住正常使用
            log.warning(
                'knock knock：当前进程没有管理员权限，'
                '绝区零是提权进程，键鼠事件很可能被系统拦掉。'
                '请用一条龙启动器（自带提权）运行。',
            )

        controller = self.ctx.controller
        background_mode = getattr(controller, 'background_mode', False)
        if self._prev_background_mode is None:
            self._prev_background_mode = background_mode
        if background_mode:
            log.info('knock knock：后台手柄模式切到前台键鼠模式')
            controller.enable_foreground_mode()
        controller.active_window()

    def _restore_input_mode(self) -> None:
        """还原进入前的输入模式。"""
        if self._prev_background_mode is None:
            return
        controller = self.ctx.controller
        if self._prev_background_mode and not getattr(controller, 'background_mode', False):
            gamepad_type = self.ctx.game_config.background_gamepad_type
            controller.enable_background_mode(gamepad_type)
            log.info('knock knock：已还原后台手柄模式')
        self._prev_background_mode = None

    def _click(self, point: Point, wait: float = 0.0,
               pc_alt: bool = False) -> bool:
        """点一个游戏坐标，点完等 wait 秒。"""
        if not self.ctx.controller.click(point, pc_alt=pc_alt):
            log.warning(f'点击 {point} 失败')
            return False
        if wait > 0:
            time.sleep(wait)
        return True

    def _open_from_world(self) -> None:
        """在大世界打开 knock knock。

        macOS PlayCover 收不到虚拟键盘按键（按 Q 没反应），只能点触控界面右下角
        的「...」气泡按钮；Windows 仍按 Q，不行再点 PC 界面右下角「信息」图标。
        """
        if sys.platform == 'darwin':
            self._click(sc.WORLD_INFO_TOUCH_POINT, wait=sc.INVOKE_WAIT,
                        pc_alt=sc.WORLD_INFO_PC_ALT)
            return
        self._tap(sc.KEY_INVOKE, wait=sc.INVOKE_WAIT)
        if not self._in_knock_knock(self.screenshot()):
            self._click(sc.WORLD_INFO_POINT, wait=sc.INVOKE_WAIT,
                        pc_alt=sc.WORLD_INFO_PC_ALT)

    def _tap(self, key: str, wait: float = 0.0) -> None:
        """按一下键盘键，按完等 wait 秒。"""
        self.ctx.controller.btn_tap(key)
        if wait > 0:
            time.sleep(wait)

    def _trust_scroll_list(self, down: int | float, wait: float = 0.0) -> None:
        """在列表区滚轮。down 为正往下滚、为负往上滚。"""
        self.ctx.controller.scroll(down, sc.LIST_SCROLL_POINT)
        if wait > 0:
            time.sleep(wait)

    def _navigation_active(self) -> bool:
        return self.ctx.run_context.is_context_running

    def _scroll_list(self, down: int, wait: float = 0.0) -> bool:
        """Positive means later contacts; PlayCover reverses wheel polarity.

        Core multiplies by -5. A macOS magnitude of 0.2 emits one HID
        wheel unit, retaining overlap between observations.
        """
        if not self._navigation_active():
            return False
        amount = -down / 5 if sys.platform == 'darwin' else down
        self.ctx.controller.scroll(amount, sc.LIST_SCROLL_POINT)
        deadline = time.monotonic() + wait
        while time.monotonic() < deadline:
            if not self._navigation_active():
                return False
            time.sleep(min(0.05, max(0, deadline - time.monotonic())))
        return self._navigation_active()

    # ─── OCR 小工具 ───────────────────────────────────────────

    def _ocr_results(self, screen: ndarray, rect: Rect | None = None) -> list:
        return self.ctx.ocr_service.get_ocr_result_list(
            screen, rect=rect, crop_first=rect is not None,
        )

    def _ocr_texts(self, screen: ndarray, rect: Rect | None = None) -> list[str]:
        return [item.data for item in self._ocr_results(screen, rect)]

    def _has_text(self, screen: ndarray, keywords: tuple[str, ...] | str,
                  rect: Rect | None = None, percent: float = 0.8) -> bool:
        word_list = (keywords,) if isinstance(keywords, str) else keywords
        for text in self._ocr_texts(screen, rect):
            for word in word_list:
                if str_utils.find_by_lcs(word, text, percent=percent):
                    return True
        return False

    def _find_text_center(self, screen: ndarray, keyword: str,
                          rect: Rect | None = None,
                          percent: float = 0.8) -> Point | None:
        """找关键词所在的文字中心点，用于点击。多个命中时取最靠上的。"""
        best = None
        for item in self._ocr_results(screen, rect):
            if not str_utils.find_by_lcs(keyword, item.data, percent=percent):
                continue
            center = item.center
            if best is None or center.y < best.y:
                best = center
        return best

    def _find_dialog_option(self, screen: ndarray) -> Point | None:
        """找出 REPLY 选项组里**真正能点的那一条**，找不到返回 None。

        实机踩的坑：`REPLY` 只是选项组的标签（气泡图标 + 文字），点它没有任何反应。
        能点的是标签下方那几条**纯白圆角长条**按钮。所以这里直接按形状找：

        - 在会话区里取纯白掩膜；
        - 找横向很长的连通块（宽高比 > 3、高度 30~70）；
        - **宽度占会话区 0.68 以上**，把对方那种较窄的白色气泡排掉；
        - **中心 x 离会话区中心不到 12%**，选项条是居中的，气泡靠左；
        - **中心落在会话区下半部（0.65 以下高度不算）**，选项组固定在底部，
          气泡在对话流上方；
        - 取最靠上的一个（按用户要求选第一个选项）的中心。

        为什么不用「OCR 读 REPLY 标签 + 固定偏移」：标签 y 会随会话滚动位置变，
        偏移量也就跟着飘；纯白长条的形状判据不受滚动影响，而且白条本身就是要
        点的目标，不存在「量到标签却点到空气」的问题。截图已由框架统一缩到
        1920x1080，同一套阈值对 2K 一样成立。
        """
        area = sc.CHAT_AREA
        part = cv2_utils.crop_image_only(screen, area)
        mask = cv2_utils.get_white_part(
            part, noise_threshold=sc.OPTION_WHITE_NOISE_THRESHOLD,
        )
        contours, _ = cv2.findContours(
            mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE,
        )

        min_width = area.width * sc.OPTION_MIN_WIDTH_RATIO
        max_center_offset = area.width * sc.OPTION_MAX_CENTER_OFFSET_RATIO
        area_center_x = (area.x1 + area.x2) // 2
        min_center_y = area.y1 + area.height * sc.OPTION_MIN_Y_RATIO

        found: list[tuple[int, Point]] = []
        for contour in contours:
            x, y, w, h = cv2.boundingRect(contour)
            if h < sc.OPTION_MIN_HEIGHT or h > sc.OPTION_MAX_HEIGHT:
                continue
            if w < min_width or w / h < sc.OPTION_MIN_ASPECT:
                continue
            center = Point(area.x1 + x + w // 2, area.y1 + y + h // 2)
            if abs(center.x - area_center_x) > max_center_offset:
                continue
            if center.y < min_center_y:
                continue
            found.append((y, center))

        if len(found) == 0:
            return None
        found.sort(key=lambda pair: pair[0])
        return found[0][1]

    def _find_option_bars(self, screen: ndarray) -> list[tuple[int, int, int, int]]:
        """找出 REPLY 选项组里所有白色选项条，返回全图坐标 (x1,y1,x2,y2) 按 y 排序。

        形状/颜色判据与 `_find_dialog_option` 完全一致（同一批 screen 常量），
        区别只是返回全部条而不是最上面那根的中心 —— 目标模式需要按条核对文字，
        绝不按"最上面那根"猜。`_find_dialog_option` 本身一字未动。
        """
        area = sc.CHAT_AREA
        part = cv2_utils.crop_image_only(screen, area)
        mask = cv2_utils.get_white_part(
            part, noise_threshold=sc.OPTION_WHITE_NOISE_THRESHOLD,
        )
        contours, _ = cv2.findContours(
            mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE,
        )

        min_width = area.width * sc.OPTION_MIN_WIDTH_RATIO
        max_center_offset = area.width * sc.OPTION_MAX_CENTER_OFFSET_RATIO
        area_center_x = (area.x1 + area.x2) // 2
        min_center_y = area.y1 + area.height * sc.OPTION_MIN_Y_RATIO

        found: list[tuple[int, tuple[int, int, int, int]]] = []
        for contour in contours:
            x, y, w, h = cv2.boundingRect(contour)
            if h < sc.OPTION_MIN_HEIGHT or h > sc.OPTION_MAX_HEIGHT:
                continue
            if w < min_width or w / h < sc.OPTION_MIN_ASPECT:
                continue
            center_x = area.x1 + x + w // 2
            center_y = area.y1 + y + h // 2
            if abs(center_x - area_center_x) > max_center_offset:
                continue
            if center_y < min_center_y:
                continue
            found.append((y, (area.x1 + x, area.y1 + y, area.x1 + x + w, area.y1 + y + h)))

        found.sort(key=lambda pair: pair[0])
        return [bar for _y, bar in found]

    def _find_click_to_advance(self, screen: ndarray) -> Point:
        """没有选项组时（对方正在说话）找一个能推进对话的点。

        点最下面那条消息是安全的：游戏里点对话气泡就是「继续」。读不到任何
        消息才退回固定兜底点。
        """
        results = self._ocr_results(screen, sc.CHAT_AREA)
        if len(results) > 0:
            bottom = max(results, key=lambda item: item.y)
            return bottom.center
        return sc.DIALOG_CLICK_POINT

    # ─── 过期邀约（红色感叹号）────────────────────────────────

    def _red_marks(self, screen: ndarray, rect: Rect) -> list[Point]:
        """在指定区域里找红色感叹号，按 y 从上到下返回中心点。

        **不能把"区域里的红色"一律当感叹号**：左栏头像本身就有红色（猫又、
        红发角色），会把别人的行当成待处理会话，点错行然后原地空转。
        所以除了颜色，还按实测几何过滤：感叹号在行右上角 x≈656，尺寸
        w≈19 h≈20，宽高比 0.9~1.0。
        """
        part = cv2_utils.crop_image_only(screen, rect)
        hsv = cv2.cvtColor(part, cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(hsv, np.array(sc.EXCLAIM_HSV_LOWER[0]),
                           np.array(sc.EXCLAIM_HSV_UPPER[0]))
        mask |= cv2.inRange(hsv, np.array(sc.EXCLAIM_HSV_LOWER[1]),
                            np.array(sc.EXCLAIM_HSV_UPPER[1]))

        contours, _ = cv2.findContours(
            mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE,
        )
        low, high = sc.EXCLAIM_ASPECT_RANGE
        found: list[tuple[int, Point]] = []
        for contour in contours:
            if cv2.contourArea(contour) < sc.EXCLAIM_MIN_AREA:
                continue
            x, y, w, h = cv2.boundingRect(contour)
            if w < sc.EXCLAIM_MIN_W or h < sc.EXCLAIM_MIN_H:
                continue
            if not (low <= w / max(h, 1) <= high):
                continue
            found.append((y, Point(rect.x1 + x + w // 2, rect.y1 + y + h // 2)))

        found.sort(key=lambda pair: pair[0])
        return [point for _y, point in found]

    def _list_exclamations(self, screen: ndarray) -> list[Point]:
        """联系人/会话列表里还没处理的过期邀约感叹号。"""
        return self._red_marks(screen, sc.EXCLAIM_AREA)

    def _has_tab_badge(self, screen: ndarray) -> bool:
        """顶部会话 tab 上还有没有红点提醒。"""
        return len(self._red_marks(screen, sc.TAB_BADGE_AREA)) > 0

    def _has_expired_invite(self, screen: ndarray) -> bool:
        """当前画面是否还有待处理的过期邀约（列表感叹号 或 tab 徽标）。"""
        return (len(self._list_exclamations(screen)) > 0
                or self._has_tab_badge(screen))

    def _clear_one_expired(self, mark: Point) -> bool:
        """处理掉一个过期会话，处理干净返回 True。

        做法（实机验证过）：点那一行进会话，然后在会话里反复推进 ——
        有白色选项条就点第一条，没有就点对话区底部。每推进一步检查那一行的
        感叹号是否消失，消失就算这个会话处理完。

        **注意：点掉一个不会自动重排列表**，所以要按当前感叹号坐标逐行点，
        不能假设"处理完第一个，第二个会顶上来"。

        判"这一行处理完了"就看**这个位置的感叹号还在不在**：游戏里点掉一个过期
        会话后，那一行的感叹号就地消失，其余行不动（实测点掉 2 个，剩余数从
        2 变 1 变 0，y 坐标不变）。
        """
        self._click(
            Point(sc.LIST_ROW_CLICK_X, mark.y + sc.LIST_ROW_CLICK_Y_OFFSET),
            wait=sc.NAV_WAIT,
        )
        time.sleep(0.8)

        for _ in range(sc.EXPIRED_MAX_STEPS):
            screen = self.screenshot()
            marks = self._list_exclamations(screen)
            if not any(abs(item.y - mark.y) < 40 for item in marks):
                return True

            option = self._find_dialog_option(screen)
            if option is not None:
                self._click(option, wait=sc.DIALOG_WAIT)
            else:
                self._click(sc.DIALOG_CLICK_POINT, wait=sc.DIALOG_WAIT)
            time.sleep(0.5)

        return not any(
            abs(item.y - mark.y) < 40
            for item in self._list_exclamations(self.screenshot())
        )

    def _wait_list_settled(self) -> list[Point]:
        """等左侧列表渲染稳定后，返回感叹号列表。

        **这是修掉「明明有过期邀约却检测不到」的关键。** 点完 tab 那一下界面
        会重绘，立刻截图可能抓到空列表或半成品 —— 之前就直接 return 0 个，
        然后一路往下走，过期邀约完全没处理。

        做法：连续采样到次数用完，返回**整个过程中检出最多的那次**。

        **不能"两次一致就提前返回"**：验证时踩过 —— 前两帧都还是空列表，长度
        相等（都是 0），于是第 2 帧就判定"稳定"并返回空，后面画出来的感叹号
        完全没看到。这正是线上"检测不到过期邀约"的失败模式。

        取最大值而不是最后一次，是因为宁可多清也不要漏清：真有过期邀约时，
        画出来之后每一帧都会检出；误检的风险由判据本身（区域+形状）控制。
        """
        best: list[Point] = []
        for _ in range(sc.EXPIRED_SETTLE_TIMES):
            time.sleep(sc.NAV_WAIT)
            marks = self._list_exclamations(self.screenshot())
            if len(marks) > len(best):
                best = marks
        return best

    def _clear_expired_invites(self) -> int:
        """把所有过期邀约清掉，返回处理成功的会话数。

        必须在「挑选代理人」**之前**做：昨天邀约了没赴约，今天进联系人列表
        会被这些挂着「已过期」的会话卡住。
        """
        cleared = 0
        # 清不掉的行的 y 记在这里，避免一直重试同一行导致漏掉后面那些能清的
        failed_ys: list[int] = []

        for _ in range(sc.EXPIRED_MAX_SESSIONS):
            # 等画面稳定再判断，否则可能抓到重绘中的空列表
            marks = self._wait_list_settled()
            pending = [
                item for item in marks
                if not any(abs(item.y - fy) < 40 for fy in failed_ys)
            ]
            if len(pending) == 0:
                if len(marks) > 0:
                    log.warning(f'有 {len(marks)} 个过期邀约点不掉，跳过')
                break

            mark = pending[0]
            if self._clear_one_expired(mark):
                cleared += 1
                log.info(f'已处理一个过期邀约（行 y={mark.y}），累计 {cleared}')
            else:
                # 这一行清不掉就记下来换下一行，不要 break —— 后面的行可能能清
                failed_ys.append(mark.y)
                log.warning(f'过期邀约处理未生效（行 y={mark.y}），换下一行')

        if cleared > 0:
            log.info(f'过期邀约处理完成，共 {cleared} 个')
        return cleared

    # ─── 画面判据 ─────────────────────────────────────────────

    def _in_knock_knock(self, screen: ndarray) -> bool:
        return self._has_text(screen, sc.SCREEN_TITLE_KEYWORD, sc.TITLE_AREA,
                              percent=0.8)

    def _is_world_screen(self, screen: ndarray) -> bool:
        """大世界普通画面的正向身份（用 OD 既有画面识别；认不出/异常 => False）。

        测试替身可直接替换本方法注入判定。绝不靠坐标/新 OCR 字符串猜。
        """
        try:
            screen_name = self.check_and_update_current_screen(screen)
        except Exception:
            return False
        return screen_name == '大世界-普通'

    def _pending_reply_present(self, screen: ndarray) -> bool:
        """knock knock 里有待回复的 REPLY 选项组 = 邀约/对话悬在空中。

        实机事故 2026-11-28：此状态下 X 关不掉窗口，任何「以为关掉了」的
        后续坐标点击都会落在回复条上 —— 所以它是目标模式的全局禁输入信号。
        """
        if not self._in_knock_knock(screen):
            return False
        return self._has_text(screen, sc.KEYWORD_REPLY, sc.CHAT_AREA, percent=0.8)

    def _confirm_transition(self, predicate, tries: int = 4, wait: float = 0.5) -> bool:
        """点击后的转移确认：有界 fresh 截图 + 暂停/停止闸门。

        确认不到 => False，调用方不得再发任何依赖前一次点击结果的输入。
        """
        for _ in range(max(1, tries)):
            if self._trust_input_blocked():
                return False
            time.sleep(wait)
            try:
                if predicate(self.screenshot()):
                    return True
            except Exception:
                pass
        return False

    def _read_remain(self, screen: ndarray) -> int:
        """读「剩余邀约N/3」里的 N，读不到返回 -1。"""
        for text in self._ocr_texts(screen, sc.REMAIN_AREA):
            match = re.search(r'(\d+)\s*/\s*(\d+)', text)
            if match is not None:
                return int(match.group(1))
            match = re.search(r'(\d+)', text)
            if match is not None:
                return int(match.group(1))
        return -1

    def _is_on_contact_list(self, screen: ndarray) -> bool:
        """是否停在**联系人列表** tab。

        判据是「剩余邀约N/3」这个计数 —— 它只在联系人页出现。
        不能拿卡片上的「邀约」当判据：会话 tab 的会话详情也可能带这个词，
        会把会话页误认成联系人页。
        """
        return self._has_text(screen, sc.REMAIN_KEYWORD, percent=0.75)

    def _read_agent_rows(self, screen: ndarray) -> list[AgentRow]:
        """把联系人列表读成 AgentRow 列表，按 y 从上到下排序。

        列表每项两行：名字在上、状态在下（实机状态行在名字下方约 29px）。
        所以按名字 y 分组，再把落在名字下方 45px 内的文本当作它的状态。
        """
        results = self._ocr_results(screen, sc.LIST_AREA)
        if len(results) == 0:
            return []

        names: list[tuple[int, Point, str]] = []
        statuses: list[tuple[int, str]] = []
        for item in results:
            text = item.data.strip()
            if text == '':
                continue
            if str_utils.find_by_lcs(sc.KEYWORD_ALL_CONTACTS, text, percent=0.85):
                continue
            is_status = False
            for word in sc.STATUS_AVAILABLE + sc.STATUS_BUSY:
                if str_utils.find_by_lcs(word, text, percent=0.85):
                    is_status = True
                    break
            if is_status:
                statuses.append((item.y, text))
            else:
                names.append((item.y, item.center, text))

        names.sort(key=lambda pair: pair[0])
        statuses.sort(key=lambda pair: pair[0])

        rows: list[AgentRow] = []
        for name_y, center, name in names:
            status = ''
            for status_y, status_text in statuses:
                if 0 <= status_y - name_y <= 45:
                    status = status_text
                    break
            rows.append(AgentRow(name, center, status))
        return rows

    # ─── 导航 ─────────────────────────────────────────────────

    @staticmethod
    def _row_positions(rows: list[AgentRow]) -> tuple:
        return tuple((row.name, round(row.center.y / 5)) for row in rows)

    def _scroll_list_to_top(self) -> bool:
        """Bound homing and require readable, stationary observations."""
        previous = self._read_agent_rows(self.screenshot())
        if not previous:
            return False
        stationary = 0
        while self._homing_steps < 150:
            if not self._navigation_active():
                return False
            self._homing_steps += 1
            if not self._scroll_list(-1, wait=sc.SCROLL_WAIT):
                return False
            rows = self._read_agent_rows(self.screenshot())
            if not rows:
                return False
            stationary = stationary + 1 if self._row_positions(rows) == self._row_positions(previous) else 0
            if stationary >= 2:
                return True
            previous = rows
        return False

    def _back_to_contact_list(self) -> bool:
        """点顶部第一个 tab 回到联系人列表，回来了返回 True。

        按 Q 打开的界面默认停在「会话」tab，所以每次进来都得点一下最左边的图标。
        """
        if self._is_on_contact_list(self.screenshot()):
            return True

        for _ in range(3):
            self._click(sc.TAB_CONTACT_POINT, wait=sc.NAV_WAIT)
            if self._is_on_contact_list(self.screenshot()):
                return True
        return self._is_on_contact_list(self.screenshot())

    # ─── 节点 ─────────────────────────────────────────────────

    @operation_node(name='传送到录像店', is_start_node=True,
                    screenshot_before_round=False)
    def transport_to_video_store(self) -> OperationRoundResult:
        """先传送到「录像店-房间」。

        knock knock 只能在录像店范围内打开，所以每次跑之前先确保位置对。
        直接复用框架的 `Transport`（录像店营业、情报板那些应用用的都是这一套），
        它内部会处理"当前不在大世界/在地图页/在战斗中"等各种情况，
        比自己写一遍稳。

        目的地用「房间」：和贝果计划、情报板一致，落点就在录像店室内，
        开门就能按 Q。
        """
        settings = self._quest_settings()
        if settings.trust_task_enabled:
            if quest_chain.settings_conflict(
                settings,
                ben=self._trust_profile is not None,
                learn=self._learn_mode(),
                clock=self._clock_mode(),
            ):
                return self._quest_stop(ReasonCode.CONFIG_CONFLICT)
            return self.round_success(status=quest_chain.STATUS_TRUST_TASK)
        if settings.enabled:
            if quest_chain.settings_conflict(
                settings,
                ben=self._trust_profile is not None,
                learn=self._learn_mode(),
                clock=self._clock_mode(),
            ):
                return self._quest_stop(ReasonCode.CONFIG_CONFLICT)
            # TODO phase-11: xóa nhánh quest-only này cùng lúc nối cạnh 转同行
            return self.round_success(status=quest_chain.STATUS_COMPANION_MODE)
        if self._clock_mode():
            # 时钟模式：起点零输入 —— 绝不 Transport、绝不截图外的任何动作。
            # 从当前画面（日程视图/菜单/大世界）只走返回控件回大世界读 HUD。
            log.info('时钟模式：跳过 Transport，零输入起步')
            return self.round_success('时钟模式')
        learn = self._learn_mode()
        if self._trust_profile is not None and not learn:
            if self._pending_reply_present(self.screenshot()):
                return self._target_stop('pending_invite_dialogue')
            return self.round_success('目标模式')
        if learn and self._in_knock_knock(self.screenshot()):
            log.info('学习模式：knock knock 已打开，跳过 Transport')
            return self.round_success()
        op = Transport(self.ctx, '录像店', '房间')
        return self.round_by_op_result(op.execute())

    @node_from(from_name='传送到录像店')
    @operation_node(name='唤出 knock knock', screenshot_before_round=False,
                    node_max_retry_times=8)
    def invoke_knock_knock(self) -> OperationRoundResult:
        """打开界面（Windows 按 Q，macOS 点触控「...」按钮），并确保停在**中间（会话）tab**。

        打开后的界面默认就落在中间会话页，但**必须显式点一下中间 tab**：
        上一次运行可能停在联系人页，重开时不一定回到会话页；而会话页正是
        过期邀约挂着的地方，位置不对就清不到。
        """
        if self._clock_mode():
            # 时钟模式绝不该走到这里（transport 已路由）；兜底零输入 fail 终结，
            # 防止 ignore_status 兜底边把流程带进 legacy 序列。
            log.warning('时钟模式误入 invoke 节点，零输入终结')
            return self.round_fail('时钟模式误入')
        screen = self.screenshot()
        guarded = self._guarded_mode()
        learn = self._learn_mode()
        if self._trust_profile is not None and not learn:
            if self._pending_reply_present(screen):
                return self._target_stop('pending_invite_dialogue')
            return self.round_success('目标模式')
        if learn and self._trust_profile is not None and not self._pending_reply_present(screen):
            # learn + ben 同开且起点已在联系人页（fresh 正向身份）：只读联系人检查，
            # 绝不走 Transport/清理/legacy 挑人，也不点 tab。
            if self._on_contacts_positive(screen):
                return self.round_success('学习联系人页')
        if guarded and self._pending_reply_present(screen):
            # 悬空的回复组：X 关不掉窗口（实机事故 2026-11-28）。
            # ben 目标 => 停手；学习 => 零输入直接进学习循环（无 tab 点击）。
            if learn:
                return self.round_success('学习模式')
            return self._target_stop('pending_invite_dialogue')
        if not self._in_knock_knock(screen):
            if guarded:
                # 世界入口点击前必须有正向大世界身份 —— 绝不假设上一击的结果
                if not self._is_world_screen(screen):
                    return self._target_stop('world_not_identified')
            self._open_from_world()
            if guarded:
                if not self._confirm_transition(self._in_knock_knock):
                    return self._target_stop('open_not_confirmed')
                after_open = self.screenshot()
                if self._pending_reply_present(after_open):
                    if learn:
                        return self.round_success('学习模式')
                    return self._target_stop('pending_invite_dialogue')
            else:
                after_open = self.screenshot()
            if not self._in_knock_knock(after_open):
                log.info(f'打开入口后没认出 knock knock，画面文字：{self._ocr_texts(after_open)}')
                save_debug_image(cv2.cvtColor(after_open, cv2.COLOR_BGR2RGB),
                                 prefix='knock_knock_after_open')
                return self.round_retry('已尝试唤出，等待界面', wait=1)

        if learn:
            if self._trust_profile is not None and self._invite_once_id():
                # 一次性新邀约（opt-in）：打开后只点一次联系人 tab，正向联系人页身份才路由
                if not self._pending_reply_present(self.screenshot()):
                    if self._on_contacts_positive(self.screenshot()):
                        return self.round_success('学习联系人页')
                    if not self._target_click(sc.TAB_CONTACT_POINT, wait=sc.NAV_WAIT):
                        return self._target_stop('paused_or_stopped')
                    if self._confirm_transition(self._on_contacts_positive):
                        return self.round_success('学习联系人页')
                    return self._target_stop('contacts_tab_unconfirmed')
            # 学习模式不需要 tab 导航：会话页/联系人页对学习无意义，省一次输入
            return self.round_success('学习模式')
        # 显式点中间 tab，保证在会话页
        self._click(sc.TAB_CHAT_POINT, wait=sc.NAV_WAIT)
        # 优先级：学习 > ben目标 > legacy。默认关时动作序列一字不差。
        if self.config is not None and getattr(self.config, 'trust_learn_enabled', False):
            return self.round_success('学习模式')
        if self._trust_profile is not None:
            return self.round_success('目标模式')
        return self.round_success('已唤出，停在会话页')

    @node_from(from_name='唤出 knock knock')
    @operation_node(name='清理过期邀约', screenshot_before_round=False,
                    node_max_retry_times=3)
    def clear_expired(self) -> OperationRoundResult:
        """先把昨天遗留的过期邀约点掉，再开始邀约。

        昨天邀约了但没赴约，今天会话里会挂「已过期」卡片，会话 tab 图标右上角
        和左侧角色列表每一项右上角都会出现红色感叹号。不清掉这些，进联系人
        列表会被卡住。

        **顺序很关键**：过期邀约挂在**会话 tab**（上一步「唤出」已经点过中间
        tab 保证在这儿），所以必须"先清会话、再切联系人列表"；反过来先切
        列表会被卡住。

        判据用红色感叹号的**位置 + 形状**，不是"看到红色就算"：左栏头像本身
        就有红色（猫又、红发角色），只按颜色会点错行然后原地空转。
        """
        # 先记录进入时看到的原始信号，出问题时能对着日志查是哪一步没识别到
        entry_screen = self.screenshot()
        entry_marks = self._list_exclamations(entry_screen)
        entry_badge = self._has_tab_badge(entry_screen)
        log.info(f'进入清理：列表感叹号 {len(entry_marks)} 个'
                 f'（{[m.y for m in entry_marks]}），会话 tab 红点 {entry_badge}')

        cleared = self._clear_expired_invites()

        if cleared == 0 and (len(entry_marks) > 0 or entry_badge):
            # 进来看到了、但一个都没清掉：说明检测和点击对不上，明确报出来
            log.error('看到了过期邀约信号但没能处理，请检查感叹号坐标/阈值')

        if self._has_expired_invite(self.screenshot()):
            if self.node_retry_times >= 2:
                # 清不掉就记一笔继续走，别把整个流程卡死在这里
                log.warning('过期邀约没清干净，继续后续流程')
                return self.round_success(status='过期邀约未清净')
            return self.round_retry('仍有未清理的过期邀约', wait=1)

        return self.round_success(status='已清理过期邀约', data=cleared)

    @node_from(from_name='清理过期邀约')
    @node_from(from_name='跳过换人', status='继续下一个')
    @operation_node(name='确认在列表', screenshot_before_round=False,
                    node_max_retry_times=6)
    def ensure_on_list(self) -> OperationRoundResult:
        """点联系人 tab，并记下这轮开始时的剩余邀约次数。"""
        screen = self.screenshot()
        if self._is_on_contact_list(screen):
            if self.remain_before < 0:
                self.remain_before = self._read_remain(screen)
                log.info(f'本轮开始，剩余邀约 {self.remain_before}/3')
            return self.round_success('在联系人列表')

        if self.node_retry_times >= 4:
            # 兜底：关界面重开，重开一定落在会话 tab，再点联系人 tab
            self._click(sc.CLOSE_POINT, wait=sc.CLOSE_WAIT)
            if not self._in_knock_knock(self.screenshot()):
                self._open_from_world()
            return self.round_retry('重开界面', wait=1)

        self._back_to_contact_list()
        return self.round_retry('切到联系人列表', wait=0.5)

    def _select_row(self, rows: list[AgentRow]) -> tuple[AgentRow | None, int]:
        """从当前屏选出要点的那一行。

        默认模式（原 0.1.6 逻辑，一字不改）：从上到下第一个「在线且没扫过」的。
        目标模式：只选**整名归一化相等**于目标角色别名、且在线、且没扫过的行 ——
        绝不选其他角色，绝不退而求其次；没有就返回 None（遍历继续滚列表，
        到底后走原有的「没有可邀约」出口）。
        """
        profile = self._trust_profile
        if profile is not None:
            # 目标模式：同名行（整名相等，不看状态/扫没扫过）两行以上就是歧义，绝不猜
            matched = [
                row for row in rows
                if any(trust_equals(row.name, alias) for alias in profile.contact_names)
            ]
            if len(matched) >= 2:
                self.trust_stop_reason = 'duplicate_target_rows'
                return None, -1
        for index, row in enumerate(rows):
            if not row.available or row.name in self.scanned_names:
                continue
            if profile is not None and not any(
                trust_equals(row.name, alias) for alias in profile.contact_names
            ):
                continue
            return row, index
        return None, -1

    def _trust_store(self) -> ProgressStore:
        """信赖进度文件。默认放在应用配置文件旁边；测试可用 trust_progress_path 覆盖。"""
        if self.trust_progress_path is not None:
            return ProgressStore(Path(self.trust_progress_path))
        config_path = Path(getattr(self.config, 'file_path', 'knock_knock_mac.yml'))
        return ProgressStore(config_path.with_name('knock_knock_mac_trust_progress.json'))

    def _agent_row_state(self, agent_row) -> str:
        """在线/联络中/读不到 三态。状态行被底栏遮住时是空串 = 读不到。"""
        for word in sc.STATUS_BUSY:
            if str_utils.find_by_lcs(word, agent_row.status, percent=0.85):
                return 'busy'
        for word in sc.STATUS_AVAILABLE:
            if str_utils.find_by_lcs(word, agent_row.status, percent=0.85):
                return 'available'
        return 'unreadable'

    def _seek_target_row(self, guard=None) -> tuple:
        """目标联系人寻找（只选行，不点击）：方向无关扫描 + 唯一在线别名行。

        返回 (row|None, 停手原因|None)。输入只有滚动。guard(frame)->bool 可选：
        每次读帧都要过它（联系人页身份守卫），不过就当读不到 => 扫描不再滚动。
        默认 guard=None 时与旧 _target_seek_contact 的扫描逻辑一字不差。
        """
        profile = self._trust_profile
        assert profile is not None
        aliases = tuple(profile.contact_names)
        last_agent_rows: list = []

        def read_rows():
            frame = self.screenshot()
            if guard is not None and not guard(frame):
                return None
            agent_rows = self._read_agent_rows(frame)
            if len(agent_rows) == 0:
                return None
            nonlocal last_agent_rows
            last_agent_rows = agent_rows
            return [(row.name, row.status) for row in agent_rows]

        def stop_when(rows) -> bool:
            return any(
                trust_equals(name, alias)
                for name, _status in rows
                for alias in aliases
            )

        def scroll_cb(delta: int) -> None:
            """联系人页滚动（仅本函数：扫描 + 底边 nudge）。macOS 实测（2026-11-29）：
            虚拟 HID 滚轮单次 ±20（controller.scroll(±4)）游戏不消费，±1（±0.2）才会动，
            所以 darwin 上每步只发一个 HID 单位，保留符号；其他平台沿用原 delta。"""
            if self._trust_input_blocked() or not delta:
                return
            amount = (0.2 if delta > 0 else -0.2) if sys.platform == 'darwin' else delta
            self._trust_scroll_list(amount, wait=sc.SCROLL_WAIT)

        scan = scan_list(
            read_rows,
            scroll_cb,
            step=TRUST_SCAN_STEP,
            max_scrolls=TRUST_SCAN_MAX_SCROLLS,
            stable_reads=TRUST_SCAN_STABLE_READS,
            allow_scroll=lambda: not self._trust_input_blocked(),
            stop_when=stop_when,
        )
        log.info(
            '目标模式联系人扫描：'
            f'reason={scan.reason}, scrolls={scan.scrolls}, moved={scan.moved}, '
            f'first_moving_sign={scan.first_moving_sign:+d}'
        )
        for line in scan.trace:
            log.info(f'目标模式联系人扫描步骤：{line}')

        if scan.reason != 'stopped_on_target':
            return None, f'target_contact_not_found:{scan.reason}'

        matched = [
            row for row in last_agent_rows
            if any(trust_equals(row.name, alias) for alias in aliases)
        ]
        if len(matched) == 0:
            return None, 'target_row_not_unique'
        if len(matched) >= 2:
            return None, 'duplicate_target_rows'
        row = matched[0]

        # 实机 2026-11-28 09:19：目标行可能停在视口底边被「全部联系人」遮住
        # 状态行。读不到不是忙碌 —— 最多 2 次小步 nudge(-1) 把它露出来再判。
        state = self._agent_row_state(row)
        nudges = 0
        while state == 'unreadable' and nudges < 2:
            if self._trust_input_blocked():
                return None, 'paused_or_stopped'
            scroll_cb(-1)
            nudges += 1
            refreshed_frame = self.screenshot()
            if guard is not None and not guard(refreshed_frame):
                return None, 'target_status_unreadable'
            refreshed = self._read_agent_rows(refreshed_frame)
            matched = [
                r for r in refreshed
                if any(trust_equals(r.name, alias) for alias in aliases)
            ]
            if len(matched) != 1:
                return None, 'target_status_unreadable'
            row = matched[0]
            state = self._agent_row_state(row)
        if state == 'unreadable':
            return None, 'target_status_unreadable'
        if state == 'busy':
            return None, 'target_busy'
        return row, None

    def _target_seek_contact(self) -> OperationRoundResult:
        """目标模式联系人寻找：方向无关扫描，命中唯一在线别名行点一次（只选卡片）。

        绝不点邀约/确认；找不到/歧义/忙碌/阻断都停手，输入只有滚动。
        """
        row, reason = self._seek_target_row()
        if row is None:
            return self._target_stop(reason)
        if self._pending_reply_present(self.screenshot()):
            return self._target_stop('pending_invite_dialogue')
        if not self._target_click(row.center, wait=sc.NAV_WAIT):
            return self._target_stop('paused_or_stopped')
        self.current_agent = row.name
        self.scanned_names.add(row.name)
        log.info(f'目标模式选中 {row.name}（{row.status}）')
        return self.round_success(status='目标已选中', data=row.name)

    @node_from(from_name='确认在列表')
    @node_from(from_name='完成后换人', status='继续下一个')
    @node_from(from_name='目标-确认在列表', status='目标在列表')
    @operation_node(name='挑选代理人', screenshot_before_round=False)
    def pick_agent(self) -> OperationRoundResult:
        """默认模式沿用 fork main 的逻辑；目标模式把除「目标已选中」外的成功
        终态全部转成停手（绝不流进 legacy 的结束/换人链路）。"""
        result = self._pick_agent_body()
        if self._trust_profile is None:
            return result
        from one_dragon.base.operation.operation_round_result import (
            OperationRoundResultEnum,
        )
        if (result.result == OperationRoundResultEnum.SUCCESS
                and result.status not in ('目标已选中', '目标停止')):
            return self._target_stop(f'pick:{result.status}')
        return result

    def _pick_agent_body(self) -> OperationRoundResult:
        """从列表**最上面**开始，挑第一个「在线」的代理人并点它。

        键鼠的优势：滚轮不会循环，可以稳稳滚回顶部；每行位置由 OCR 实时给出，
        直接点那一行，不用一格一格挪焦点。
        """
        # 三道收工关卡，任何一道命中都不再挑人：
        # 1) 尝试次数到顶（信赖全满 / 卡升阶时全靠这道，否则会把全列表点一遍）
        if self.invite_attempts >= self.config.max_invite_attempts:
            log.info(f'已达尝试上限 {self.invite_attempts}/'
                     f'{self.config.max_invite_attempts}，不再挑人')
            return self.round_success(status='已扫描到上限')

        # 2) 成功次数到顶
        if self.invite_done >= self.config.daily_invite_limit:
            return self.round_success(status='已完成邀约次数')

        # 3) 游戏里剩余次数已经是 0/3
        #    （实机确认 3 次用光后显示 0/3，比等"点了邀约弹次数用完"更早收手）
        screen = self.screenshot()
        if self._is_on_contact_list(screen) and self._read_remain(screen) == 0:
            log.info('剩余邀约 0/3，今天已约满')
            return self.round_success(status='次数已用完')

        if self._trust_profile is not None:
            # 目标模式：联系人选择不跨 tab 保留（实机 2026-11-28），必须用
            # 方向无关的扫描重新找目标行。legacy 滚顶/翻页路径不动。
            return self._target_seek_contact()

        if self._need_scroll_top:
            if self._homing_steps >= 150:
                return self.round_fail('联系人回顶达到总步数上限')
            if not self._scroll_list_to_top():
                return self.round_retry("无法确认联系人列表顶部", wait=1)
            self._need_scroll_top = False

        # 翻页次数用固定上限，不用尝试次数：这里只是在找"谁看起来能约"，
        # 真正的尝试次数在 click_invite 里计。
        stationary = 0
        for _ in range(sc.LIST_SCAN_MAX_PAGES):
            if not self._navigation_active():
                return self.round_wait('联系人导航已暂停')
            screen = self.screenshot()
            rows = self._read_agent_rows(screen)
            if len(rows) == 0:
                return self.round_retry('读不到联系人列表', wait=1)

            target, target_index = self._select_row(rows)

            if (self._trust_profile is not None and target is None
                    and self.trust_stop_reason == 'duplicate_target_rows'):
                return self._target_stop('duplicate_target_rows')

            if target is not None:
                if not self._navigation_active():
                    return self.round_wait('联系人导航已暂停')
                self.current_agent = target.name
                self.scanned_names.add(self.current_agent)
                log.info(
                    f'选中 {self.current_agent}'
                    f'（当前屏第 {target_index + 1} 行，{target.status}）',
                )
                self._click(target.center, wait=sc.NAV_WAIT)
                # 目标模式用专属状态分流，默认模式原状态一字不改
                status = '目标已选中' if self._trust_profile is not None else '已选中'
                return self.round_success(status=status, data=self.current_agent)

            # 这一屏没有可邀约的，往下滚一屏再看；滚不动说明到底了
            before_positions = self._row_positions(rows)
            if not self._scroll_list(1, wait=sc.SCROLL_WAIT):
                return self.round_wait('联系人导航已暂停')
            after_rows = self._read_agent_rows(self.screenshot())
            if not after_rows:
                return self.round_retry("读不到联系人列表", wait=1)
            if self._row_positions(after_rows) == before_positions:
                stationary += 1
                if stationary >= 2:
                    log.info('列表连续两次未移动，没有可邀约的代理人了')
                    break
            else:
                stationary = 0
        else:
            return self.round_retry('联系人扫描达到单轮上限，继续当前位置', wait=1)

        self.no_available_found = True
        return self.round_success(status='没有可邀约')

    @node_from(from_name=quest_chain.NODE_TRANSPORT, status=quest_chain.STATUS_COMPANION_MODE)
    @operation_node(name=quest_chain.NODE_RUN, screenshot_before_round=False)
    def quest_run_node(self) -> OperationRoundResult:
        """跑同行任务核心；所有输入都在 quest 端口/门禁内，停手码不再继续。"""
        if self._trust_input_blocked():
            return self._quest_stop(ReasonCode.USER_STOP)
        settings = self._quest_settings()
        store = self._quest_store()
        if store.load_error:
            return self._quest_stop(ReasonCode.PROGRESS_UNREADABLE)
        try:
            profiles = self._quest_profiles(settings)
        except ProfileInvalid:
            return self._quest_stop(ReasonCode.PROFILE_INVALID)
        if not profiles:
            return self._quest_stop(ReasonCode.PROFILE_INVALID)
        summary = run_logged(
            self._quest_ports(),
            profiles,
            store,
            base_dir=self._quest_base_dir(),
            run_id=self._quest_run_id,
            config=QuestConfig(
                max_quests_per_run=settings.max_quests_per_run,
                dry_run=settings.dry_run,
                perception_probe=settings.perception_probe,
                auto_message_tab=settings.auto_message_tab,
                nav=NavConfig(
                    use_route_dots=settings.nav_route_dots,
                    use_blocked_memory=settings.nav_blocked_memory,
                    use_camera_face=settings.nav_camera_face,
                    camera_bearing_enabled=settings.nav_camera_bearing,
                    face_before_interact=getattr(settings, 'nav_face_before_interact', True),
                ),
            ),
            in_knock_knock=self._in_knock_knock,
        )
        self._quest_summary = summary
        status, code = quest_chain.run_status(summary)
        if code is not None:
            return self._quest_stop(code)
        text = ','.join(result.status.value for result in summary.results) or 'empty'
        return self.round_success(status=status, data=text)

    @node_from(from_name=quest_chain.NODE_TRANSPORT, status=quest_chain.STATUS_TRUST_TASK)
    @operation_node(name=quest_chain.NODE_TRUST_RUN, screenshot_before_round=False)
    def trust_task_run_node(self) -> OperationRoundResult:
        """跑 Trust 日程任务；独立入口，绝不 Transport，也不触碰 legacy 邀约节点。"""
        if self._trust_input_blocked():
            return self._quest_stop(ReasonCode.USER_STOP)
        settings = self._quest_settings()
        store = self._quest_store()
        if store.load_error:
            return self._quest_stop(ReasonCode.PROGRESS_UNREADABLE)
        try:
            profiles = self._trust_task_profiles(settings)
        except ProfileInvalid:
            return self._quest_stop(ReasonCode.PROFILE_INVALID)
        if not profiles:
            return self._quest_stop(ReasonCode.PROFILE_INVALID)

        log_handle = QuestRunLog(self._quest_base_dir(), self._quest_run_id)
        try:
            log_handle.start(dry_run=settings.dry_run)
        except RunlogUnwritable:
            return self._quest_stop(ReasonCode.RUNLOG_UNWRITABLE)
        try:
            from .quest.screens import QuestScreen as _QS
            wrapped = log_handle.wrap_ports(self._quest_ports(joystick_screens=(_QS.WORLD_PLAIN,)))
            config = QuestConfig(
                dry_run=settings.dry_run,
                auto_message_tab=settings.auto_message_tab,
                nav=NavConfig(
                    use_route_dots=settings.nav_route_dots,
                    use_blocked_memory=settings.nav_blocked_memory,
                    use_camera_face=settings.nav_camera_face,
                    camera_bearing_enabled=settings.nav_camera_bearing,
                    face_before_interact=getattr(settings, 'nav_face_before_interact', True),
                ),
            )
            results: list[RunResult] = []
            for profile in profiles.values():
                runner = TrustTaskRunner(
                    wrapped,
                    store,
                    run_id=self._quest_run_id,
                    config=config,
                    on_event=log_handle.on_event,
                )
                result = runner.run(profile)
                results.append(result)
                if quest_chain.is_stop_code(result.status):
                    break
            summary = log_handle.finish(RunSummary(
                self._quest_run_id,
                tuple(results),
                dry_run=settings.dry_run,
            ))
        except BaseException:
            log_handle.close()
            raise

        self._quest_summary = summary
        status, code = quest_chain.run_status(summary)
        if code is not None:
            return self._quest_stop(code)
        text = ','.join(result.status.value for result in summary.results) or 'empty'
        return self.round_success(status=status, data=text)

    @node_from(from_name=quest_chain.NODE_RUN, status=quest_chain.STATUS_RUN_DONE)
    @operation_node(name=quest_chain.NODE_CONFIRM, screenshot_before_round=False)
    def quest_confirm_node(self) -> OperationRoundResult:
        """只读通讯录并按 [已办] 关闭锁；不点卡片、不发邀约。"""
        if self._trust_input_blocked():
            return self._quest_stop(ReasonCode.USER_STOP)
        settings = self._quest_settings()
        store = self._quest_store()
        if store.load_error:
            return self._quest_stop(ReasonCode.PROGRESS_UNREADABLE)
        try:
            profiles = self._quest_profiles(settings)
        except ProfileInvalid:
            return self._quest_stop(ReasonCode.PROFILE_INVALID)
        if not profiles:
            return self._quest_stop(ReasonCode.PROFILE_INVALID)

        log_handle = QuestRunLog(self._quest_base_dir(), f'{self._quest_run_id}-confirm')
        try:
            log_handle.start()
        except RunlogUnwritable:
            return self._quest_stop(ReasonCode.RUNLOG_UNWRITABLE)
        try:
            wrapped = log_handle.wrap_ports(self._quest_ports())
            confirm = confirm_contacts(
                wrapped,
                store,
                profiles,
                in_knock_knock=self._in_knock_knock,
                auto_message_tab=settings.auto_message_tab,
            )
            results: list[RunResult] = []
            for outcome in confirm.outcomes:
                if outcome.reason is None:
                    continue
                profile = outcome.profile
                results.append(RunResult(
                    self._quest_run_id,
                    profile.character_id if profile is not None else '',
                    profile.event_id if profile is not None else '',
                    outcome.reason,
                ))
            if confirm.stop is not None:
                results.append(RunResult(self._quest_run_id, '', '', confirm.stop))
            if not results:
                results.append(RunResult(self._quest_run_id, '', '', ReasonCode.NO_PENDING_CARD))
            summary = log_handle.finish(RunSummary(self._quest_run_id, tuple(results)))
        except BaseException:
            log_handle.close()
            raise

        self._quest_summary = summary
        code = quest_chain.stop_code_of(summary)
        if confirm.stop is not None:
            code = confirm.stop
        if code is not None:
            return self._quest_stop(code)
        awaiting = sum(1 for outcome in confirm.outcomes if outcome.reason is ReasonCode.AWAITING_DONE)
        skipped = sum(1 for outcome in confirm.outcomes if outcome.reason is ReasonCode.SKIPPED_NO_PROFILE)
        message = f'closed={len(confirm.closed)}, awaiting_done={awaiting}, skipped_no_profile={skipped}'
        return self.round_success(status=quest_chain.STATUS_CONFIRM_DONE, data=message)

    @node_from(from_name=quest_chain.NODE_TRANSPORT, status=quest_chain.STATUS_STOP)
    @node_from(from_name=quest_chain.NODE_RUN, status=quest_chain.STATUS_STOP)
    @node_from(from_name=quest_chain.NODE_TRUST_RUN, status=quest_chain.STATUS_STOP)
    @node_from(from_name=quest_chain.NODE_CONFIRM, status=quest_chain.STATUS_STOP)
    @operation_node(name=quest_chain.NODE_STOP, screenshot_before_round=False)
    def quest_stop_node(self) -> OperationRoundResult:
        """同行停手终点：只写日志，绝不点击/推杆，也不进 结束。"""
        code = self._quest_stop_code or ReasonCode.UNEXPECTED_SCREEN
        log.warning(f'同行停止：{code.value}。{quest_chain.guidance(code)}')
        return self.round_fail(code.value)

    @node_from(from_name='挑选代理人', status='没有可邀约')
    @node_from(from_name='挑选代理人', status='次数已用完')
    @node_from(from_name='挑选代理人', status='已扫描到上限')
    @node_from(from_name='挑选代理人', status='已完成邀约次数')
    @node_from(from_name='点击邀约', status='次数已用完')
    @node_from(from_name='点击邀约', status='已扫描到上限')
    @node_from(from_name='处理对话', status='次数已用完')
    @node_from(from_name='跳过换人', status='已完成邀约次数')
    @node_from(from_name='跳过换人', status='已扫描到上限')
    @node_from(from_name='完成后换人', status='已完成邀约次数')
    @node_from(from_name='完成后换人', status='已扫描到上限')
    @node_from(from_name=quest_chain.NODE_CONFIRM, status=quest_chain.STATUS_CONFIRM_DONE)
    @node_from(from_name=quest_chain.NODE_TRUST_RUN, status=quest_chain.STATUS_RUN_DONE)
    @operation_node(name='结束', screenshot_before_round=False)
    def finish(self) -> OperationRoundResult:
        """收工：先把残留弹窗点掉，再点右上角 X 关界面。

        弹窗会挡住关闭按钮，所以每轮先看有没有弹窗。
        """
        for _ in range(5):
            screen = self.screenshot()

            # 弹窗优先点掉，否则关闭按钮按不到
            if self._is_invite_exhausted_dialog(screen):
                self._dismiss_invite_exhausted()
                continue
            if self._has_any_trust_dialog(screen):
                self._click_dialog_button(
                    sc.KEYWORD_CANCEL, sc.TRUST_CANCEL_POINT, sc.CANCEL_WAIT,
                )
                continue

            if not self._in_knock_knock(screen):
                message = (
                    f'完成 {self.invite_done} 次邀约，'
                    f'跳过 {self.trust_full_count} 个信赖已满'
                )
                if self._trust_profile is not None:
                    message += (
                        f'；目标模式：邀约发出 {self.trust_invites_sent} 次，'
                        f'赴约完成 {self.trust_completed} 次'
                        + (f'，停手原因 {self.trust_stop_reason}' if self.trust_stop_reason else '')
                    )
                return self.round_success(message)
            self._click(sc.CLOSE_POINT, wait=sc.CLOSE_WAIT)

        return self.round_success(f'完成 {self.invite_done} 次邀约（界面未完全关闭）')

    @node_from(from_name='挑选代理人', status='已选中')
    @operation_node(name='点击邀约', screenshot_before_round=False,
                    node_max_retry_times=6)
    def click_invite(self) -> OperationRoundResult:
        """点卡片上的「邀约」，按结果分三路。

        判定顺序有讲究：
        1. **次数用完**——出现就说明今天没得邀了，立刻收工，别再去试别人；
        2. 信赖类弹窗（满级 / 升阶，详见 `_handle_trust_dialog`）——
           它们的默认焦点都在右边那个按钮上，误点会消耗邀约或跳去升阶事件。
        """
        # 硬性闸门：节点会因 retry 重入，这里先挡一道，防止超上限继续点
        if self.invite_attempts >= self.config.max_invite_attempts:
            log.info(f'已达尝试上限 {self.invite_attempts}/'
                     f'{self.config.max_invite_attempts}，不再点邀约')
            return self.round_success(status='已扫描到上限')

        screen = self.screenshot()

        if self._is_invite_exhausted_dialog(screen):
            self._dismiss_invite_exhausted()
            log.info('今天邀约次数已用完，收工')
            return self.round_success(status='次数已用完')

        if self._has_any_trust_dialog(screen):
            self.trust_full_count += 1
            if self._handle_trust_dialog():
                # 用户选了继续邀约：点完确认应当进对话，给一次机会
                if self._has_text(self.screenshot(), sc.KEYWORD_REPLY,
                                  sc.CHAT_AREA, percent=0.8):
                    return self.round_success(status='已进对话')
                return self.round_retry('信赖弹窗已确认，等待进对话', wait=1)
            return self.round_success(status='信赖已满-跳过')

        if self._has_text(screen, sc.KEYWORD_REPLY, sc.CHAT_AREA, percent=0.8):
            return self.round_success(status='已进对话')

        # 「邀约」文字优先，找不到退到按钮固定坐标
        invite_point = self._find_text_center(
            screen, sc.KEYWORD_INVITE, sc.INVITE_BTN_AREA, percent=0.8,
        )
        if invite_point is None:
            if not self._has_text(screen, sc.KEYWORD_INVITE, sc.CARD_AREA,
                                  percent=0.8):
                return self.round_retry('卡片上没找到邀约按钮', wait=1)
            invite_point = sc.INVITE_POINT

        self.invite_attempts += 1
        log.info(f'第 {self.invite_attempts}/{self.config.max_invite_attempts} '
                 f'次尝试邀约 {self.current_agent}')
        self._click(invite_point, wait=sc.INVITE_WAIT)
        screen = self.screenshot()

        if self._is_invite_exhausted_dialog(screen):
            self._dismiss_invite_exhausted()
            log.info('今天邀约次数已用完，收工')
            return self.round_success(status='次数已用完')

        if self._has_any_trust_dialog(screen):
            self.trust_full_count += 1
            if self._handle_trust_dialog():
                if self._has_text(self.screenshot(), sc.KEYWORD_REPLY,
                                  sc.CHAT_AREA, percent=0.8):
                    return self.round_success(status='已进对话')
                return self.round_retry('信赖弹窗已确认，等待进对话', wait=1)
            return self.round_success(status='信赖已满-跳过')

        if (self._has_text(screen, sc.KEYWORD_REPLY, sc.CHAT_AREA, percent=0.8)
                or self._has_text(screen, sc.KEYWORD_INVITE_START, sc.CHAT_AREA,
                                  percent=0.8)
                or self._has_text(screen, sc.KEYWORD_SCHEDULE_DONE, sc.CHAT_AREA,
                                  percent=0.8)):
            return self.round_success(status='已进对话')

        log.info(f'{self.current_agent} 点邀约后没进对话，重试')
        return self.round_retry('点邀约未进对话，重试', wait=1)

    def _is_trust_ascend_dialog(self, screen: ndarray) -> bool:
        """是不是**升阶事件**弹窗（信赖卡在当前等阶满值）。

        这个弹窗**只能点取消**：点「前往」会跳去升阶事件，离开邀约流程。
        必须和满级弹窗分开判，不能共用一个判据 —— 踩过坑，详见 screen 常量注释。
        """
        return self._has_text(screen, sc.KEYWORD_TRUST_ASCEND,
                              sc.TRUST_DIALOG_AREA, percent=0.75)

    def _is_trust_full_dialog(self, screen: ndarray) -> bool:
        """是不是**信赖满级**弹窗（点邀约后，信赖已经到顶）。"""
        return self._has_text(screen, sc.KEYWORD_TRUST_FULL,
                              sc.TRUST_DIALOG_AREA, percent=0.75)

    def _has_any_trust_dialog(self, screen: ndarray) -> bool:
        """任一信赖类弹窗在场。两个弹窗都要在判结束界面之前先处理掉。"""
        return (self._is_trust_ascend_dialog(screen)
                or self._is_trust_full_dialog(screen))

    def _is_invite_exhausted_dialog(self, screen: ndarray) -> bool:
        """是不是「今天邀约次数已用完」弹窗。

        这是**唯一的收工信号**：3 次用光后点「邀约」会弹它。看到就说明今天
        不会再成功了，没必要继续试其他人（那些都会弹同一个窗）。
        """
        return self._has_text(screen, sc.KEYWORD_INVITE_EXHAUSTED,
                              sc.INVITE_EXHAUSTED_AREA, percent=0.75)

    def _dismiss_invite_exhausted(self) -> None:
        """点掉「邀约次数已用完」弹窗。

        这个弹窗只有一个「确认」按钮，位置在**画面中间** (978,626)，
        和前面那两个弹窗的右侧按钮 (1129,647) 不是一回事，别混用坐标。
        """
        self._click_dialog_button(
            sc.KEYWORD_CONFIRM, sc.INVITE_EXHAUSTED_CONFIRM_POINT,
            sc.CANCEL_WAIT,
        )

    def _click_dialog_button(self, keyword: str, fallback: Point,
                             wait: float) -> None:
        """点弹窗按钮：OCR 找文字中心，找不到用实测兜底坐标。

        必须点**文字中心**，不能点左边的圆圈：红 X 圆心 (700,647)、绿 ✓ 圆心
        (1004,647) 都在按钮左端，点圆圈会偏到按钮边缘。文字中心实测是
        取消 (827,647)、右侧按钮 (1129,647)。
        """
        point = self._find_text_center(
            self.screenshot(), keyword, sc.TRUST_DIALOG_AREA, percent=0.75,
        )
        self._click(point if point is not None else fallback, wait=wait)

    def _handle_trust_dialog(self) -> bool:
        """处理信赖类弹窗，返回是否继续这次邀约。

        两种情况分开处理：

        **升阶弹窗**：只能点「取消」，换下一个代理人。点「前往」会跳去升阶事件，
        离开邀约流程 —— 这不是我们想要的。

        **满级弹窗**：按配置 `continue_after_trust_full` 走。

        - 关（默认）：点「取消」，换下一个。信赖满级拿不到更多信赖值。
        - 开：点「确认」继续。满级只是不涨信赖值，邀约流程本身能走完。
        """
        screen = self.screenshot()

        if self._is_trust_ascend_dialog(screen):
            self._click_dialog_button(
                sc.KEYWORD_CANCEL, sc.TRUST_CANCEL_POINT, sc.CANCEL_WAIT,
            )
            log.info(f'{self.current_agent} 信赖卡在等阶满值（升阶弹窗），已取消')
            return False

        if self.config.continue_after_trust_full:
            self._click_dialog_button(
                sc.KEYWORD_CONFIRM, sc.TRUST_CONFIRM_POINT, sc.INVITE_WAIT,
            )
            log.info(f'{self.current_agent} 信赖等阶已满，按配置点确认继续邀约')
            return True

        self._click_dialog_button(
            sc.KEYWORD_CANCEL, sc.TRUST_CANCEL_POINT, sc.CANCEL_WAIT,
        )
        log.info(f'{self.current_agent} 信赖等阶已满，已取消')
        return False

    @node_from(from_name='点击邀约', status='信赖已满-跳过')
    @node_from(from_name='处理对话', status='信赖已满-跳过')
    @operation_node(name='跳过换人', screenshot_before_round=False)
    def skip_and_next(self) -> OperationRoundResult:
        """跳过这个人，换下一个。

        **这里也必须判尝试次数上限。** 之前只判了"成功次数"，导致信赖已满 /
        升阶这类"跳过"路径完全不受上限约束 —— 实机日志会出现第 5/5、6/5、7/5
        一路加下去，把列表上所有人都试一遍。
        """
        if self.invite_done >= self.config.daily_invite_limit:
            return self.round_success(status='已完成邀约次数')

        if self.invite_attempts >= self.config.max_invite_attempts:
            log.info(f'已达尝试上限 {self.invite_attempts}/'
                     f'{self.config.max_invite_attempts}，收工')
            return self.round_success(status='已扫描到上限')

        self._back_to_contact_list()
        return self.round_success(status='继续下一个')

    @node_from(from_name='点击邀约', status='已进对话')
    @operation_node(name='处理对话', screenshot_before_round=False,
                    node_max_retry_times=60)
    def handle_dialog(self) -> OperationRoundResult:
        """反复推进对话，直到出结束界面。

        **注意点的是选项按钮本身，不是 REPLY 标签。** 有选项组时点标签下方
        第一条白色选项；没有选项组（对方正在说话）时点最下面那条消息推进。
        每轮先判结束界面，避免把结束界面误当成普通对话继续点。
        """
        screen = self.screenshot()

        # 次数用完可能在任何时刻弹出来，先判它
        if self._is_invite_exhausted_dialog(screen):
            self._dismiss_invite_exhausted()
            log.info('今天邀约次数已用完，收工')
            return self.round_success(status='次数已用完')

        if self._has_text(screen, sc.KEYWORD_SCHEDULE_DONE, sc.CHAT_AREA,
                          percent=0.8):
            return self.round_success(status='需选时段')

        if self._has_text(screen, sc.KEYWORD_INVITE_START, sc.CHAT_AREA,
                          percent=0.8):
            return self.round_success(status='可直接完成')

        if (self._has_text(screen, sc.KEYWORD_PENDING, percent=0.85)
                and self._has_text(screen, sc.KEYWORD_SCHEDULE_VIEW, percent=0.8)):
            return self.round_success(status='已完成')

        if self._has_any_trust_dialog(screen):
            self.trust_full_count += 1
            if self._handle_trust_dialog():
                # 继续邀约：确认后应回到对话，继续推进
                return self.round_retry('信赖弹窗已确认，继续对话', wait=1)
            return self.round_success(status='信赖已满-跳过')

        option = self._find_dialog_option(screen)
        if option is not None:
            log.info(f'点对话选项 {option}')
            self._click(option, wait=sc.DIALOG_WAIT)
        else:
            self._click(self._find_click_to_advance(screen), wait=sc.DIALOG_WAIT)
        return self.round_retry('推进对话', wait=0.3)

    @node_from(from_name='处理对话', status='可直接完成')
    @operation_node(name='完成邀约', screenshot_before_round=False)
    def finish_invite(self) -> OperationRoundResult:
        point = self._find_text_center(
            self.screenshot(), sc.KEYWORD_INVITE_START, sc.CHAT_AREA, percent=0.8,
        )
        self._click(point if point is not None else sc.DIALOG_CLICK_POINT,
                    wait=sc.SCHEDULE_WAIT)
        return self.round_success(status='完成')

    @node_from(from_name='处理对话', status='已完成')
    @operation_node(name='确认完成', screenshot_before_round=False)
    def confirm_done(self) -> OperationRoundResult:
        return self.round_success(status='完成')

    @node_from(from_name='处理对话', status='需选时段')
    @operation_node(name='选择时段', screenshot_before_round=False)
    def choose_period(self) -> OperationRoundResult:
        """「上午/下午/夜晚/凌晨」界面。**四个方块全点一遍。**

        时段是单选，点谁谁选中（带 ✓ 角标）。不去识别"当前选的是哪个"，
        直接按实测坐标从左到右全点一遍，最后点的那个就是最终时段。

        为什么不用 OCR 找"上午/下午/夜晚/凌晨"文字：这四个词在面板里位置固定、
        但 OCR 偶尔会把图标认成字，或因为选中态文字变绿而漏读。既然坐标稳定
        （等距 168px，实测校验过），全点反而是最少出错的做法 —— 反正最后一下
        决定结果，前几下点错也没影响。
        """
        for index, point in enumerate(sc.PERIOD_POINTS, start=1):
            self._click(point, wait=sc.PERIOD_WAIT)
            log.info(f'点了第 {index} 个时段 {point}')

        return self.round_success('已依次点完四个时段')

    @node_from(from_name='选择时段')
    @operation_node(name='加入日程', screenshot_before_round=False,
                    node_max_retry_times=4)
    def add_to_schedule(self) -> OperationRoundResult:
        screen = self.screenshot()
        point = self._find_text_center(
            screen, sc.KEYWORD_SCHEDULE_DONE, sc.CHAT_AREA, percent=0.8,
        )
        if point is None:
            return self.round_retry('找不到加入日程按钮', wait=1)
        self._click(point, wait=sc.SCHEDULE_WAIT)
        if self._has_text(self.screenshot(), sc.KEYWORD_SCHEDULE_DONE,
                          sc.CHAT_AREA, percent=0.8):
            return self.round_retry('加入日程没生效，再试', wait=1)
        return self.round_success('完成')

    @node_from(from_name='完成邀约')
    @node_from(from_name='加入日程')
    @node_from(from_name='确认完成')
    @operation_node(name='核对完成', screenshot_before_round=False)
    def verify_done(self) -> OperationRoundResult:
        """收尾：回联系人列表，这次邀约按「流程走完」计入成功次数。

        **成功判据是流程走完**：走到这个节点说明对话已经结束、结束界面已经点过，
        那就算这次邀约做完，直接 `invite_done += 1`。

        **不拿「剩余邀约N/3」判成功**：那个计数只在联系人页读得到，在会话页
        直接读永远是 -1（日志里那条「邀约完成（读数 -1）」就是这么来的）。用它
        决定加不加，会把真实完成的邀约漏掉、当天做不满次数。这里读它只为了写日志
        和刷新 `remain_before`，读不到就只写读数。
        """
        self._back_to_contact_list()

        now = self._read_remain(self.screenshot())
        # 流程走完即计入成功，不看读数：读数只在联系人页可靠，会话页是 -1
        self.invite_done += 1
        if self.remain_before >= 0 and now >= 0:
            log.info(f'{self.current_agent} 邀约完成，剩余 {now}/3（原 {self.remain_before}）')
            self.remain_before = now
        else:
            log.info(f'{self.current_agent} 邀约完成（读数 {now}）')

        return self.round_success(f'{self.invite_done}/{self.config.daily_invite_limit}')

    @node_from(from_name='核对完成')
    @operation_node(name='完成后换人', screenshot_before_round=False)
    def after_one_invite(self) -> OperationRoundResult:
        if self.invite_done >= self.config.daily_invite_limit:
            return self.round_success(status='已完成邀约次数')

        if self.invite_attempts >= self.config.max_invite_attempts:
            log.info(f'已达尝试上限 {self.invite_attempts}/'
                     f'{self.config.max_invite_attempts}，收工')
            return self.round_success(status='已扫描到上限')

        return self.round_success(status='继续下一个')

    # ─── Ben 信赖目标模式节点（全部以「目标-」前缀隔离；只从目标状态进）───
    # 这些节点的安全底线：任何实机证据缺失（端口 None、读不出、核对不过）
    # 都停手、零输入；绝不按位置猜点，绝不用固定坐标兜底。

    def _trust_ocr_items(self, frame) -> tuple[OcrItem, ...]:
        return tuple(OcrItem(i.data, int(i.center.x), int(i.center.y))
                     for i in self._ocr_results(frame))

    def _read_selected_schedule(self, frame) -> ScheduleObservation | None:
        """Read the selected title, character and meeting place from the same Schedule item."""
        return self._selected_schedule(self._trust_ocr_items(frame))

    @staticmethod
    def _selected_schedule(items: tuple[OcrItem, ...]) -> ScheduleObservation | None:
        if not any(i.text == '日程' and 1500 <= i.x <= 1850 and i.y < 120
                   for i in items):
            return None
        titles = [i.text for i in items if 0 <= i.x < 800 and 270 <= i.y <= 320]
        rows = [i.text for i in items if 900 <= i.x <= 1800 and 220 <= i.y <= 1000
                and i.text.startswith('[信赖]')]
        details = [i.text for i in items if 0 <= i.x < 800 and 380 <= i.y <= 600]
        if len(titles) != 1 or sum(trust_equals(r[4:], titles[0]) for r in rows) != 1:
            return ScheduleObservation(False, (), False)
        meetings = [match for detail in details if (match := re.fullmatch(
            r'和(?P<character>[^在]+?)在(?P<area>[^「『]+?)的[「『](?P<place>[^」』]+)[」』]见面[。.]?',
            detail.strip(),
        ))]
        if len(meetings) != 1:
            return ScheduleObservation(False, (), False)
        character, area, place = (value.strip() for value in meetings[0].groups())
        if not all((character, area, place)):
            return ScheduleObservation(False, (), False)
        # The observed Schedule layout does not establish a date or slot.
        entry = ScheduleEntry(character, titles[0], '', destination=(area, place))
        return ScheduleObservation(True, (entry,), False)

    def _live_read_schedule(self, frame) -> ScheduleObservation | None:
        """Read the current schedule in target mode, or the invite preflight in learn mode."""
        if self._learn_mode():
            return self._read_chat_schedule(frame)
        return self._read_selected_schedule(frame)

    def _read_chat_schedule(self, frame) -> ScheduleObservation | None:
        """学习模式邀约前检查：会话 tab 可见行 + 双向有界扫描。

        扫描完整性来自移动证据、两个方向的稳定端和相邻视口重叠；静止视口
        绝不当作完整列表。扫描不完整时仍返回已读到的正向条目证据，但
        empty_confirmed=False；读不出会话 tab 则返回 None（失败关闭）。
        """
        list_area = (sc.LIST_AREA.x1, sc.LIST_AREA.y1, sc.LIST_AREA.x2, sc.LIST_AREA.y2)
        title_area = (sc.TITLE_AREA.x1, sc.TITLE_AREA.y1, sc.TITLE_AREA.x2, sc.TITLE_AREA.y2)

        def rows_from_frame(current_frame):
            items = [
                OcrItem(item.data, int(item.center.x), int(item.center.y))
                for item in self._ocr_results(current_frame)
            ]
            self._trust_last_items = items
            return parse_chat_rows(items, list_area, title_area)

        first_rows = rows_from_frame(frame)
        if first_rows is None:
            return None

        first_read = True

        def read_rows():
            nonlocal first_read
            if first_read:
                # target_check_schedule 已为本回合截帧；第一次读取必须复用同一帧，
                # 让扫描初始状态与节点观察一致。
                first_read = False
                return list(first_rows)
            return rows_from_frame(self.screenshot())

        profile = self._trust_profile
        aliases = tuple(profile.contact_names) if profile is not None else ()
        evidence_names = set(aliases) | set(ANTON.contact_names)

        def stop_when(rows) -> bool:
            """Ben 别名行（仅整名相等）出现 => 停扫，只读查看会话。"""
            return any(
                trust_equals(name, alias)
                for name, _preview in rows
                for alias in aliases
            )

        # 跨视口累积待办条目：之后视口里同一行被边缘裁切（预览空/变化）
        # 绝不会删掉早前读到的 [待办] 正向证据（实机回归 2026-11-28）
        accumulator = ScheduleEntryAccumulator()
        alias_previews: dict[str, set] = {}
        pending_seen: dict[tuple[str, str], None] = {}
        done_seen: dict[tuple[str, str], None] = {}

        def on_view(rows) -> None:
            accumulator.add_rows(rows)
            for entry in entries_from_rows(rows):
                pending_seen[(entry.character, entry.title)] = None
            for name, title in done_titles_from_rows(rows):
                done_seen[(name, title)] = None
            for name, preview in rows:
                if any(trust_equals(name, alias) for alias in evidence_names):
                    alias_previews.setdefault(name, set()).add(preview)

        scan = scan_list(
            read_rows,
            lambda delta: self._trust_scroll_list(delta, wait=sc.SCROLL_WAIT),
            step=TRUST_SCAN_STEP,
            max_scrolls=TRUST_SCAN_MAX_SCROLLS,
            stable_reads=TRUST_SCAN_STABLE_READS,
            allow_scroll=lambda: not self._trust_input_blocked(),
            on_view=on_view,
            stop_when=stop_when if aliases else None,
        )
        log.info(
            '目标模式日程扫描：'
            f'reason={scan.reason}, scrolls={scan.scrolls}, moved={scan.moved}, '
            f'end_a={scan.end_a_reached}, end_b={scan.end_b_reached}, '
            f'first_moving_sign={scan.first_moving_sign:+d}'
        )
        for line in scan.trace:
            log.info(f'目标模式日程扫描步骤：{line}')
        for name, preview_set in sorted(alias_previews.items()):
            log.info(f'目标模式Ben/Anton行预览：{name} -> {sorted(preview_set)}')
        log.info(
            f'目标模式日程标记统计：[待办] {len(pending_seen)} 条 {sorted(pending_seen)}，'
            f'[已办] {len(done_seen)} 条 {sorted(done_seen)}'
        )

        dm_proof = False
        if scan.reason == 'stopped_on_target':
            dm_proof = self._inspect_target_dm(aliases, list_area)

        # Ben 专属缺席证明：自己的 DM 完整读完、无约会卡片、全表扫描也没看到
        # 任何 [待办] 行。注意这证明的是「Ben 没有约会」，聊天列表的底部仍未
        # 证明 —— 但 Ben 的行已经找到，其余行与 Ben 的约会无关。
        entries = accumulator.entries
        empty_confirmed = scan.complete or bool(
            dm_proof and scan.reason == 'stopped_on_target' and len(entries) == 0
        )
        return ScheduleObservation(
            readable=True,
            entries=entries,
            empty_confirmed=empty_confirmed,
        )

    # DM 里有这些文字 = 有约会卡片/邀约入口，绝不能证明缺席
    DM_APPOINTMENT_MARKERS = ('[待办]', '【待办】', '开始邀约同行', '查看日程', '加入日程', '赴约对象',
                              'REPLY', '[回复]', '【回复】')
    DM_END_MARKER = '以上为最新'

    def _inspect_target_dm(self, aliases: tuple, list_area: tuple) -> bool:
        """只读查看目标会话：唯一别名行点一次（绝不碰邀约/确认按钮），记录右侧文字。

        返回 True = Ben 专属缺席证明成立：DM 读到结尾标记「以上为最新」（最多
        重读 2 次）且没有任何约会卡片/邀约入口文字。0 个或 >=2 个匹配行、
        点击被阻断、读不到结尾 => False（不证明）。
        """
        x1, y1, x2, y2 = list_area
        hits = [
            item for item in (self._trust_last_items or [])
            if any(trust_equals(item.text, alias) for alias in aliases)
            and x1 <= item.x <= x2 and y1 <= item.y <= y2
        ]
        if len(hits) != 1:
            log.info(f'目标行不唯一（{len(hits)} 个），不点击查看 target_row_not_unique')
            return False
        target = hits[0]
        if self._pending_reply_present(self.screenshot()):
            log.info('目标模式Ben会话查看：有待回复组，不点击')
            return False
        clicked = self._target_click(Point(target.x, target.y), wait=sc.NAV_WAIT)
        if not clicked:
            log.info('目标模式Ben会话查看被暂停/停止阻断，未点击')
            return False
        texts: list = []
        dm_frame = None
        end_seen = False
        for attempt in range(2):
            if attempt > 0:
                time.sleep(sc.NAV_WAIT)
            dm_frame = self.screenshot()
            try:
                texts = self._ocr_texts(dm_frame, sc.CHAT_AREA)
            except Exception:
                texts = []
            log.info(f'目标模式Ben会话读取：{texts}')
            self._passive_novelty('dm_read', 'ben dm read', texts, frame=dm_frame)
            if any(trust_contains(t, self.DM_END_MARKER) for t in texts):
                end_seen = True
                break
        try:
            if dm_frame is not None:
                save_debug_image(
                    cv2.cvtColor(dm_frame, cv2.COLOR_BGR2RGB),
                    prefix='knock_knock_trust_ben_dm',
                )
        except Exception:
            pass
        if not end_seen:
            log.info('目标模式Ben会话未读到结尾标记，不证明缺席')
            return False
        for text in texts:
            for marker in self.DM_APPOINTMENT_MARKERS:
                if trust_contains(text, marker):
                    log.info(f'目标模式Ben会话有约会相关文字 {marker}，不证明缺席')
                    return False
        log.info('目标模式Ben会话缺席证明成立：DM 完整且无约会卡片')
        return True

    # ─── 同行任务（quest-only 薄接线）────────────────────────────

    def _quest_settings(self) -> quest_chain.QuestSettings:
        """读取同行配置；config 缺属性时全部按默认关闭。"""
        return quest_chain.read_settings(self.config)

    def _quest_ports(self, joystick_screens: tuple | None = None) -> QuestPorts:
        """构造同行实机端口；pc_alt 只给触控「...」按钮附近。joystick_screens 缺省 = 仅同行大世界。"""
        touch = sc.WORLD_INFO_TOUCH_POINT

        def pc_alt_for(x: int, y: int) -> bool:
            # chưa kiểm chứng live, Phase 9
            return abs(x - touch.x) <= 40 and abs(y - touch.y) <= 40

        kwargs: dict = {}
        if joystick_screens is not None:
            kwargs['joystick_screens'] = joystick_screens
        return make_quest_ports(
            screenshot=self.screenshot,
            ocr=lambda frame, rect=None: self._ocr_results(frame, Rect(*rect) if rect else None),
            controller=self.ctx.controller,
            is_stopped=self._trust_input_blocked,
            make_point=Point,
            pc_alt_for=pc_alt_for,
            **kwargs,
        )

    def _quest_base_dir(self) -> Path:
        """同行进度/日志目录与信赖进度同目录。"""
        return self._trust_base_dir()

    def _quest_store(self) -> QuestProgressStore:
        """构造同行进度仓库（不吞读取错误，节点统一判 load_error）。"""
        return QuestProgressStore(quest_progress_path(self._quest_base_dir()))

    def _quest_profiles(self, settings: quest_chain.QuestSettings) -> dict[str, QuestProfile]:
        """随包档案按 character_id 过滤；空过滤 = 全部。"""
        profiles = load_bundled_profiles()
        if not settings.character_ids:
            return profiles
        # TODO phase-10: quest_allow_imported 的导入档案加载器
        wanted = set(settings.character_ids)
        return {
            event_id: profile
            for event_id, profile in profiles.items()
            if profile.character_id in wanted
        }

    def _trust_task_profiles(self, settings: quest_chain.QuestSettings) -> dict[str, QuestProfile]:
        """Trust 日程任务档案按 character_id 过滤；空过滤 = 全部。"""
        profiles = load_trust_profiles()
        if not settings.character_ids:
            return profiles
        wanted = set(settings.character_ids)
        return {
            event_id: profile
            for event_id, profile in profiles.items()
            if profile.character_id in wanted
        }

    def _quest_stop(self, code: ReasonCode) -> OperationRoundResult:
        """同行统一停手出口：只记原因和状态，绝不输入。"""
        self._quest_stop_code = code
        return self.round_success(status=quest_chain.STATUS_STOP)

    def _trust_input_blocked(self) -> bool:
        """用户暂停或停止。目标模式下两者都阻断一切输入（pause 不等于可以点）。"""
        rc = self.ctx.run_context
        return bool(
            getattr(rc, 'is_context_stop', False)
            or getattr(rc, 'is_context_pause', False)
        )

    def _target_click(self, point: Point, wait: float = 0.0) -> bool:
        """目标模式点击包装：点击前一刻再核暂停/停止，被阻断则不点。"""
        if self._trust_input_blocked():
            return False
        return self._click(point, wait=wait)

    # ─── 学习模式 / 新奇记录基建（opt-in；默认关时绝不触碰） ─────────────

    LEARN_MAX_CHOICES = 12
    LEARN_HEADER_AREA = (671, 227, 1100, 330)  # 右pane顶部头区（实机帧：本 741,277）

    def _learn_mode(self) -> bool:
        """学习模式开关（config 缺失时视为关）。"""
        try:
            return bool(getattr(self.config, 'trust_learn_enabled', False))
        except Exception:
            return False

    def _clock_mode(self) -> bool:
        """世界时钟只读检查开关（config 缺失时视为关）。优先级最高。"""
        try:
            return bool(getattr(self.config, 'trust_clock_check_enabled', False))
        except Exception:
            return False

    def _guarded_mode(self) -> bool:
        """受守护模式 = ben 目标模式或学习模式。两者都要求正身份/禁输入规则；
        默认 legacy 模式不受此守卫，动作序列一字不变。"""
        return self._trust_profile is not None or self._learn_mode()

    def _trust_base_dir(self) -> Path:
        """信赖/学习/新奇文件所在目录：与 _trust_store 同一推导（测试覆盖或配置文件旁）。"""
        if self.trust_progress_path is not None:
            return Path(self.trust_progress_path).parent
        return Path(getattr(self.config, 'file_path', 'knock_knock_mac.yml')).parent

    def _learn_novelty(self) -> NoveltyLog:
        """惰性构造被动新奇记录器。文件坏了也不炸（被动降级）。"""
        log = getattr(self, '_novelty_log', None)
        if log is None:
            run_id = getattr(self, '_learn_run_id', None)
            if run_id is None:
                import uuid as _uuid
                run_id = _uuid.uuid4().hex[:8]
                self._learn_run_id = run_id
            base = self._trust_base_dir()
            log = NoveltyLog(base / 'trust_novelty.jsonl', run_id,
                             frame_saver=self._save_novelty_frame)
            self._novelty_log = log
        return log

    def _learn_history(self) -> RouteHistory:
        """惰性构造路线历史。load_error 时查询降级为空、策略 fail-closed。"""
        history = getattr(self, '_route_history', None)
        if history is None:
            base = self._trust_base_dir()
            history = RouteHistory(base / 'trust_routes.json')
            self._route_history = history
        return history

    def _save_novelty_frame(self, frame, record_id: str) -> str | None:
        """真实存图器：UID 区（1500,1030,1920,1080）涂黑后存 PNG 到 progress 旁的 novelty/。"""
        try:
            base = self._trust_base_dir() / 'novelty'
            base.mkdir(parents=True, exist_ok=True)
            out = base / f'{record_id}.png'
            img = frame.copy()
            img[1030:1080, 1500:1920] = 0
            cv2.imwrite(str(out), img)
            return str(out)
        except Exception:
            return None

    def _passive_novelty(self, phase: str, reason: str, labels: list,
                         frame=None) -> None:
        """被动新奇钩子：只在 ben/学习开关打开时记；任何异常吞掉；
        绝不改变返回状态/点击序列。"""
        try:
            if not (self.config.ben_trust_enabled or self.config.trust_learn_enabled
                    or self._clock_mode()):
                return
            self._learn_novelty().observe(phase, reason, labels, frame=frame)
        except Exception as exc:
            log.warning(f'新奇记录失败（被动，已忽略）：{exc!r}')

    def _learn_header_is_ben(self, items: list) -> bool:
        """右pane头区里有文字精确等于 Ben 别名（textnorm 归一化相等）。"""
        x1, y1, x2, y2 = self.LEARN_HEADER_AREA
        for item in items:
            cx, cy = item.center.x, item.center.y
            if x1 <= cx <= x2 and y1 <= cy <= y2:
                if any(trust_equals(item.data, alias) for alias in BEN.contact_names):
                    return True
        return False

    def _target_stop(self, reason: str) -> OperationRoundResult:
        """目标模式统一停手出口：记原因，零输入。"""
        self.trust_stop_reason = reason
        log.info(f'目标模式停手：{reason}')
        try:
            frame = self.screenshot()
            self._passive_novelty('stop', reason,
                                  self._ocr_texts(frame), frame=frame)
        except Exception:
            pass
        return self.round_success(status='目标停止')

    @node_from(from_name='传送到录像店', status='目标模式')
    @node_from(from_name='唤出 knock knock', status='目标模式')
    @operation_node(name='目标-核对日程', screenshot_before_round=False)
    def target_check_schedule(self) -> OperationRoundResult:
        """核对玩家打开的日程；只在当前约会已确认时继续赴约。"""
        if self._trust_input_blocked():
            return self._target_stop('paused_or_stopped')
        profile = self._trust_profile
        assert profile is not None
        screen0 = self.screenshot()
        if self._pending_reply_present(screen0):
            return self._target_stop('pending_invite_dialogue')
        store = self._trust_store()
        if store.load_error:
            return self._target_stop('progress_unreadable')

        raw_frame = self.screenshot()
        obs = None
        if self.trust_ports.read_schedule is not None:
            obs = self.trust_ports.read_schedule(raw_frame)
        self._trust_entry = None
        self._trust_key = None
        if obs is None and self.trust_ports.playcover_ben_route and not self._learn_mode():
            resumed = self._resume_lumina(raw_frame, store)
            if resumed is not None:
                return resumed
        if obs is None:
            # 读不出 = 失败关闭；留一张调试图（测试替身帧永不raise）
            try:
                if raw_frame is not None:
                    save_debug_image(
                        cv2.cvtColor(raw_frame, cv2.COLOR_BGR2RGB),
                        prefix='knock_knock_trust_schedule_unreadable',
                    )
            except Exception:
                pass
            from .trust.decisions import ScheduleObservation
            obs = ScheduleObservation(False, (), False)
        if not obs.readable or len(obs.entries) > 1:
            return self._target_stop('schedule_unreadable')
        if not obs.entries:
            if not obs.empty_confirmed:
                return self._target_stop('schedule_unreadable')
            return self._target_stop('possible_prior_invite' if store.invite_possibly_sent(profile)
                                     else 'schedule_absent')

        entry = obs.entries[0]
        labels = [entry.title, entry.character, *(entry.destination or ())]
        self._passive_novelty('schedule', 'selected_appointment', labels)
        log.info(f'目标模式已读日程：{labels}')
        if not any(trust_equals(entry.character, alias) for alias in profile.contact_names):
            return self._target_stop('schedule_different')

        profiles = {**PROFILES, profile.event_id: profile}
        routes = [route for route in profiles.values()
                  if route.character_id == profile.character_id and trust_equals(entry.title, route.title)]
        if len(routes) != 1:
            return self._target_stop('schedule_event_unsupported')
        route = routes[0]
        if tuple(map(normalize, entry.destination or ())) != tuple(map(normalize, route.destination)):
            return self._target_stop('schedule_destination_unverified')
        self._trust_profile = route
        key = appointment_key(route, entry.date_text, entry.time_text)
        if key is None and not (self.trust_ports.playcover_ben_route and route is BEN_LUMINA_SQUARE):
            return self._target_stop('identity_unknown')
        # Taking over a user-selected item does not identify which invite created it.
        # Leave unresolved invitation records for the explicit reconciliation flow.
        progress = store.get(key) if key is not None else None
        if progress is not None and progress.stage == Stage.COMPLETED:
            return self._target_stop('already_completed')
        self._trust_entry = entry
        self._trust_key = key
        return self.round_success(status='需赴约')

    def _observe_lumina(self, encounter, frame, items=None):
        if items is None:
            items = self._trust_ocr_items(frame)
        return encounter.observe(frame, items, lambda: self._is_world_screen(frame))

    def _resume_lumina(self, frame, store) -> OperationRoundResult | None:
        items = self._trust_ocr_items(frame)
        if self._is_world_screen(frame):
            if not lumina.tracker_visible(items):
                return None
            self._trust_profile = BEN_LUMINA_SQUARE
            return self.round_success(status='已定位目标')
        obs = lumina.LuminaEncounter().observe(frame, items, lambda: False)
        checkpoint = lumina.checkpoint_for(obs)
        if not checkpoint:
            return None
        key = store.resume_encounter(BEN_LUMINA_SQUARE, checkpoint)
        # The common opening alone cannot bind an undated encounter left by a previous Run.
        if key is None or (lumina.is_opening(obs) and '|encounter-' in key):
            return self._target_stop('encounter_resume_unverified')
        self._trust_profile = BEN_LUMINA_SQUARE
        self._trust_key = key
        return self.round_success(status='已到达')

    def _confirm_stable_trust_state(self, read, *, tries: int = 16, same=lambda a, b: a == b):
        last = None
        for _ in range(tries):
            if self._trust_input_blocked():
                break
            time.sleep(TRUST_LOOP_WAIT)
            current = read(self.screenshot())
            if current is not None and last is not None and same(current, last):
                return current
            last = current
        return None

    def _travel_lumina(self, entry: ScheduleEntry) -> OperationRoundResult:
        frame = self.screenshot()
        items = self._trust_ocr_items(frame)
        selected = self._selected_schedule(items)
        if selected is None or not selected.readable or selected.entries != (entry,):
            return self._target_stop('schedule_selection_changed')
        plane = lumina.schedule_plane(frame, items)
        if plane is None:
            return self._target_stop('schedule_plane_unverified')
        if not self._target_click(Point(*plane)):
            return self._target_stop('schedule_plane_input_failed')

        def read_go(frame):
            item = lumina.map_go(self._trust_ocr_items(frame))
            return (item.x, item.y) if item is not None else None

        go = self._confirm_stable_trust_state(
            read_go, same=lambda a, b: abs(a[0] - b[0]) <= 6 and abs(a[1] - b[1]) <= 6,
        )
        if go is None:
            return self._target_stop('appointment_map_unverified')
        if not self._target_click(Point(*go)):
            return self._target_stop('appointment_go_input_failed')
        arrived = self._confirm_stable_trust_state(
            lambda f: True if self._is_world_screen(f)
            and lumina.arrival_visible(f, self._trust_ocr_items(f)) else None,
            tries=24,
        )
        if arrived is None:
            return self._target_stop('appointment_arrival_unverified')
        return self.round_success(status='已定位目标')

    @node_from(from_name='目标-核对日程', status='需赴约')
    @node_from(from_name='目标-核对邀约结果', status='需赴约')
    @operation_node(name='目标-前往', screenshot_before_round=False, node_max_retry_times=0)
    def target_travel(self) -> OperationRoundResult:
        """Open the selected appointment's map on PlayCover, or use the legacy gated port."""
        if self._trust_input_blocked():
            return self._target_stop('paused_or_stopped')
        profile = self._trust_profile
        entry = self._trust_entry
        if profile is None or entry is None:
            return self._target_stop('identity_unknown')
        if profile is BEN_LUMINA_SQUARE and self.trust_ports.playcover_ben_route:
            return self._travel_lumina(entry)
        key = appointment_key(profile, entry.date_text, entry.time_text)
        if key is None or key != self._trust_key:
            return self._target_stop('identity_unknown')
        gate = self.trust_ports.travel_gate
        if gate is None or not gate(entry):
            return self._target_stop('travel_gate_unavailable')
        if profile.transport_destination is None:
            return self._target_stop('transport_destination_unverified')
        op = Transport(self.ctx, *profile.transport_destination)
        result = op.execute()
        # Transport.execute() 返回 OperationResult（.success）；失败绝不重试不补输入
        if getattr(result, 'success', False) is True:
            return self.round_success(status='已到达')
        return self._target_stop('transport_failed')

    @node_from(from_name='目标-前往', status='已定位目标')
    @node_from(from_name='目标-核对日程', status='已定位目标')
    @operation_node(name='目标-互动', screenshot_before_round=False, node_max_retry_times=0)
    def target_meet_lumina(self) -> OperationRoundResult:
        if self._trust_input_blocked():
            return self._target_stop('paused_or_stopped')
        if self._trust_profile is not BEN_LUMINA_SQUARE or not self.trust_ports.playcover_ben_route:
            return self._target_stop('encounter_route_unverified')
        frame = self.screenshot()
        if not self._is_world_screen(frame):
            return self._target_stop('appointment_world_unverified')
        items = self._trust_ocr_items(frame)
        if not lumina.tracker_visible(items):
            return self._target_stop('appointment_tracker_missing')
        point = lumina.interact_point(frame, items)
        if point is None:
            return self._target_stop('approach_ben_required')
        if not self._target_click(Point(*point)):
            return self._target_stop('ben_interaction_input_failed')
        encounter = lumina.LuminaEncounter()

        def opening_checkpoint(frame):
            obs = self._observe_lumina(encounter, frame)
            return lumina.checkpoint_for(obs) if lumina.is_opening(obs) else None

        checkpoint = self._confirm_stable_trust_state(opening_checkpoint)
        if checkpoint is None:
            return self._target_stop('ben_interaction_unconfirmed')
        try:
            self._trust_key = self._trust_store().begin_encounter(
                BEN_LUMINA_SQUARE, checkpoint, self._trust_key,
            )
        except ProgressUnreadable:
            return self._target_stop('progress_unreadable')
        return self.round_success(status='已到达')

    @node_from(from_name='目标-前往', status='已到达')
    @node_from(from_name='目标-互动', status='已到达')
    @node_from(from_name='目标-核对日程', status='已到达')
    @operation_node(name='目标-赴约对话', screenshot_before_round=False, node_max_retry_times=0)
    def target_encounter(self) -> OperationRoundResult:
        """赴约对话循环：全部观察/点击能力走注入端口，缺证据即停手零输入。"""
        if self._trust_input_blocked():
            return self._target_stop('paused_or_stopped')
        profile = self._trust_profile
        key = self._trust_key
        if profile is None or key is None:
            return self._target_stop('identity_unknown')
        if not profile.steps and not profile.terminal_anchors:
            return self._target_stop('encounter_route_unverified')
        store = self._trust_store()
        ports = self.trust_ports
        live = profile is BEN_LUMINA_SQUARE and ports.playcover_ben_route
        encounter = lumina.LuminaEncounter() if live else None
        last_observation = None

        def observe():
            nonlocal last_observation
            frame = self.screenshot()
            if encounter is not None:
                last_observation = self._observe_lumina(encounter, frame)
                return last_observation
            return observe_encounter(
                self.ctx.ocr_service, frame,
                ports.encounter_regions, ports.screen_recognizer,
            )

        def advance_point():
            return encounter.advance_point if encounter is not None else ports.advance_point

        def act(decision) -> bool | None:
            if live:
                store.checkpoint_encounter(key, '')
            if decision.action == EncounterAction.CLICK_OPTION and decision.target is not None:
                clicked = self._target_click(Point(decision.target.x, decision.target.y),
                                             wait=0 if live else 0.5)
            else:
                point = advance_point()
                clicked = point is not None and self._target_click(Point(*point), wait=0 if live else 0.5)
                if clicked and encounter is not None:
                    encounter.note_advance(last_observation)
            return clicked if live else None

        def act_allowed(decision):
            if self._trust_input_blocked():
                return 'paused_or_stopped'
            if decision.action == EncounterAction.ADVANCE and advance_point() is None:
                return 'advance_point_unavailable'
            return None

        initial = observe() if live else None
        if initial is not None:
            checkpoint = lumina.checkpoint_for(initial)
            if store.resume_encounter(profile, checkpoint) != key:
                return self._target_stop('encounter_resume_unverified')

        runner = EncounterRunner(
            observe=observe,
            act=act,
            store=store,
            profile=profile,
            key=key,
            is_stopped=self._trust_input_blocked,
            wait=lambda: time.sleep(TRUST_LOOP_WAIT),
            act_allowed=act_allowed,
            max_steps=240 if live else 60,
            max_ack_reads=16 if live else 4,
            on_ack=(lambda obs, answered: store.checkpoint_encounter(
                key, lumina.checkpoint_for(obs), answered,
            )) if live else None,
        )
        result = runner.run(initial)
        if result.status == 'completed':
            self.trust_completed += 1
            return self.round_success(status='赴约完成')
        return self._target_stop(result.reason)

    @node_from(from_name='挑选代理人', status='目标已选中')
    @operation_node(name='目标-点击邀约', screenshot_before_round=False,
                    node_max_retry_times=6)
    def target_click_invite(self) -> OperationRoundResult:
        """点 Ben 卡片的「邀约」：双重核对不过 / 次数不明 / 时段无效 => 零点击。"""
        if self._trust_input_blocked():
            return self._target_stop('paused_or_stopped')
        profile = self._trust_profile
        assert profile is not None
        screen0 = self.screenshot()
        if self._pending_reply_present(screen0):
            return self._target_stop('pending_invite_dialogue')
        store = self._trust_store()
        if store.load_error:
            return self._target_stop('progress_unreadable')

        screen = self.screenshot()
        remain = self._read_remain(screen)
        card_texts = self._ocr_texts(screen, sc.CARD_NAME_AREA)
        row = OcrItem(self.current_agent, 0, 0)
        start = decide_start(
            profile, ScheduleState.ABSENT, remain, None,
            store.invite_possibly_sent(profile),
        )
        final = decide_invite(profile, start, row, card_texts)
        from .trust.decisions import StartAction

        period = self.config.ben_trust_period
        if final.action == StartAction.INVITE and period == '':
            return self._target_stop('period_not_configured')
        if final.action != StartAction.INVITE:
            return self._target_stop(final.reason)

        if self.invite_attempts >= self.config.max_invite_attempts:
            return self._target_stop('max_attempts')

        # 下游闸门不齐就不开始这段不可逆的私信：日程读取 + 时段证据（有效时段已在前面核）
        if (self.trust_ports.read_schedule is None
                or self.trust_ports.period_buttons is None):
            return self._target_stop('invite_gates_unavailable')

        # 邀约按钮只认按钮区里唯一一条文字证据：无兜底坐标、无卡片区域 substring 逃生门
        invite_hits = [
            item for item in self._ocr_results(screen, sc.INVITE_BTN_AREA)
            if trust_contains(item.data, sc.KEYWORD_INVITE)
        ]
        if len(invite_hits) != 1:
            return self._target_stop('invite_button_not_evidenced')
        invite_point = invite_hits[0].center

        # 先落 pending 标记再点击：点击后任何异常都不能重发
        try:
            store.mark_invite_unconfirmed(profile)
        except ProgressUnreadable:
            return self._target_stop('progress_unreadable')

        self.invite_attempts += 1
        if not self._target_click(invite_point, wait=sc.INVITE_WAIT):
            return self._target_stop('paused_or_stopped')
        screen = self.screenshot()

        if self._is_invite_exhausted_dialog(screen):
            self._dismiss_invite_exhausted()
            # 弹窗证明邀约根本没发出去，清掉 pending
            try:
                store.clear_pending(profile)
            except ProgressUnreadable:
                pass
            return self._target_stop('no_quota')

        if self._has_any_trust_dialog(screen):
            # 目标模式绝不点确认（无视 continue_after_trust_full）
            if self._trust_input_blocked():
                return self._target_stop('paused_or_stopped')
            self._click_dialog_button(
                sc.KEYWORD_CANCEL, sc.TRUST_CANCEL_POINT, sc.CANCEL_WAIT,
            )
            try:
                store.clear_pending(profile)
            except ProgressUnreadable:
                pass
            return self._target_stop('trust_dialog')

        if self._has_text(screen, sc.KEYWORD_REPLY, sc.CHAT_AREA, percent=0.8):
            return self.round_success(status='目标已进对话')

        return self.round_retry('点邀约未进对话，重试', wait=1)

    @node_from(from_name='目标-点击邀约', status='目标已进对话')
    @operation_node(name='目标-选邀约回复', screenshot_before_round=False,
                    node_max_retry_times=6)
    def target_choose_reply(self) -> OperationRoundResult:
        """点邀约回复锚点所在的那根白色选项条。

        只认「锚点文字落在检测到的选项条内部」这一条证据链：普通对话流里的
        同样文字不算数；两根以上条含锚点 = 歧义停手。绝不按位置/最上面那根猜。
        点过一次就绝不重点：retry 重入只复看画面，没验收就停 'reply_unacknowledged'。
        """
        if self._trust_input_blocked():
            return self._target_stop('paused_or_stopped')
        profile = self._trust_profile
        assert profile is not None
        screen = self.screenshot()

        if self._trust_reply_clicked:
            # 已点过：绝不重点，只看验收证据
            if self._has_text(screen, sc.KEYWORD_SCHEDULE_DONE, sc.CHAT_AREA, percent=0.8):
                return self.round_success(status='目标选时段')
            if self.node_retry_times >= 5:
                return self._target_stop('reply_unacknowledged')
            return self.round_retry('回复已点未验收，复看', wait=1)

        bars = self._find_option_bars(screen)
        ocr_items = self._ocr_results(screen, sc.CHAT_AREA)
        hits: list[tuple[int, int, int, int]] = []
        for bar in bars:
            x1, y1, x2, y2 = bar
            inside = [
                item for item in ocr_items
                if x1 <= item.center.x <= x2 and y1 <= item.center.y <= y2
            ]
            if any(trust_contains(item.data, profile.invite_anchor) for item in inside):
                hits.append(bar)
        if len(hits) != 1:
            # REPLY 已渲染出选项条但目标锚点不在 => 绝不是可点的步骤。
            # 「在哪见面」是目的地步骤的提问证据（单帧观察，见 docs）；
            # 其余开场/措辞步骤一律不自主点击 —— 中性步骤由 probe 驱动过，
            # 插件没有它们的标定。
            reply_visible = self._has_text(screen, sc.KEYWORD_REPLY, sc.CHAT_AREA, percent=0.8)
            if reply_visible and len(bars) >= 1:
                dm_texts = self._ocr_texts(screen, sc.CHAT_AREA)
                if any(trust_contains(t, '在哪见面') for t in dm_texts):
                    return self._target_stop('destination_option_absent')
                return self._target_stop('invite_step_not_evidenced')
            if self.node_retry_times >= 5:
                return self._target_stop('invite_reply_not_evidenced')
            return self.round_retry('邀约回复锚点未在唯一选项条内', wait=1)

        bar = hits[0]
        center = Point((bar[0] + bar[2]) // 2, (bar[1] + bar[3]) // 2)
        # 旗帜在点击**之前**落下：任何中断都不允许重发这条不可逆回复
        self._trust_reply_clicked = True
        if not self._target_click(center, wait=sc.DIALOG_WAIT):
            return self._target_stop('paused_or_stopped')

        after = self.screenshot()
        if self._has_text(after, sc.KEYWORD_INVITE_START, sc.CHAT_AREA, percent=0.8):
            return self._target_stop('unexpected_flow')
        if self._has_text(after, sc.KEYWORD_SCHEDULE_DONE, sc.CHAT_AREA, percent=0.8):
            return self.round_success(status='目标选时段')
        if self.node_retry_times >= 5:
            return self._target_stop('reply_unacknowledged')
        return self.round_retry('点回复后时段面板未出现', wait=1)

    @node_from(from_name='目标-选邀约回复', status='目标选时段')
    @operation_node(name='目标-选时段', screenshot_before_round=False,
                    node_max_retry_times=4)
    def target_choose_period(self) -> OperationRoundResult:
        """点配置的那个时段按钮，一次；然后用按钮选中态验收。

        按钮证据全部来自注入端口 `period_buttons`（文字+位置+选中态）——
        端口 None（实机默认）= 零点击。绝不点四个固定坐标、绝不全点、
        绝不按 OCR 文字位置猜。
        """
        if self._trust_input_blocked():
            return self._target_stop('paused_or_stopped')
        period = self.config.ben_trust_period
        if period == '':
            return self._target_stop('period_not_configured')
        port = self.trust_ports.period_buttons
        if port is None:
            return self._target_stop('period_not_evidenced')

        from .trust.ports import PeriodState
        from .trust.textnorm import equals as norm_eq

        def read_buttons():
            return port(self.screenshot()) or []

        buttons = read_buttons()
        hits = [b for b in buttons if norm_eq(b.label, period)]
        if len(hits) != 1:
            return self._target_stop('period_not_evidenced')
        target = hits[0]

        # 首读就有别的按钮处于选中态 = 证据冲突，绝不点（单选面板不该是这样）
        if target.state != PeriodState.SELECTED and any(
            b.state == PeriodState.SELECTED and not norm_eq(b.label, period) for b in buttons
        ):
            return self._target_stop('period_selected_unverified')

        if target.state == PeriodState.DISABLED:
            return self._target_stop('period_disabled')

        if target.state == PeriodState.ENABLED:
            if not self._target_click(Point(target.x, target.y), wait=sc.PERIOD_WAIT):
                return self._target_stop('paused_or_stopped')
            # 点完只复看，绝不重点
            for _ in range(3):
                buttons = read_buttons()
                hits = [b for b in buttons if norm_eq(b.label, period)]
                if len(hits) == 1 and hits[0].state == PeriodState.SELECTED:
                    break
            else:
                buttons = read_buttons()
                hits = [b for b in buttons if norm_eq(b.label, period)]

        # 验收：恰好它一个 SELECTED，且没有其他 SELECTED
        selected = [b for b in buttons if b.state == PeriodState.SELECTED]
        hits = [b for b in buttons if norm_eq(b.label, period)]
        if (len(hits) == 1 and hits[0].state == PeriodState.SELECTED
                and len(selected) == 1):
            self._trust_period_verified = True
            return self.round_success(status='目标加入日程')
        return self._target_stop('period_selected_unverified')

    @node_from(from_name='目标-选时段', status='目标加入日程')
    @operation_node(name='目标-加入日程', screenshot_before_round=False,
                    node_max_retry_times=4)
    def target_add_schedule(self) -> OperationRoundResult:
        """点「加入日程」并画面验收。计数不在这里 —— 在「目标-核对邀约结果」。

        进入前必须有「目标-选时段」的选中验收（旗帜）；按钮只认会话区里唯一一条
        文字证据，无兜底坐标；验收=[待办]+标题可见且按钮消失。
        """
        if self._trust_input_blocked():
            return self._target_stop('paused_or_stopped')
        profile = self._trust_profile
        assert profile is not None
        if not self._trust_period_verified:
            return self._target_stop('period_selected_unverified')
        screen = self.screenshot()
        hits = [
            item for item in self._ocr_results(screen, sc.CHAT_AREA)
            if trust_contains(item.data, sc.KEYWORD_SCHEDULE_DONE)
        ]
        if len(hits) != 1:
            if self.node_retry_times >= 3:
                return self._target_stop('schedule_button_not_evidenced')
            return self.round_retry('加入日程按钮不唯一', wait=1)
        if not self._target_click(hits[0].center, wait=sc.SCHEDULE_WAIT):
            return self._target_stop('paused_or_stopped')

        after = self.screenshot()
        still_there = self._has_text(after, sc.KEYWORD_SCHEDULE_DONE, sc.CHAT_AREA, percent=0.8)
        pending_seen = self._has_text(after, sc.KEYWORD_PENDING, percent=0.85)
        title_seen = any(
            trust_contains(text, profile.title)
            for text in self._ocr_texts(after, sc.CHAT_AREA)
        )
        if not still_there and pending_seen and title_seen:
            # 验收通过；计数留给日程页核对（防止画面误验收导致的虚计）
            return self.round_success(status='目标已加入')
        return self._target_stop('schedule_not_verified')

    @node_from(from_name='目标-加入日程', status='目标已加入')
    @operation_node(name='目标-核对邀约结果', screenshot_before_round=False)
    def target_reconcile(self) -> OperationRoundResult:
        """在日程页核对邀约结果，核对通过才计数。本节点自身零点击（导航走端口）。

        计数条件全部满足才加一：恰好一条「联系人整名相等+标题包含」的日程、
        日期/时间非空、身份 key 可构造、时间与配置时段一致。重复核对同 key 不加。
        """
        if self._trust_input_blocked():
            return self._target_stop('paused_or_stopped')
        profile = self._trust_profile
        assert profile is not None
        screen0 = self.screenshot()
        if self._pending_reply_present(screen0):
            return self._target_stop('pending_invite_dialogue')
        store = self._trust_store()
        if store.load_error:
            return self._target_stop('progress_unreadable')
        ports = self.trust_ports

        if ports.open_schedule is not None:
            ports.open_schedule()
        obs = None
        if ports.read_schedule is not None:
            obs = ports.read_schedule(self.screenshot())
        if obs is None or not obs.readable:
            return self._target_stop('reconcile_unreadable')

        matches = [
            e for e in obs.entries
            if any(trust_equals(e.character, a) for a in profile.contact_names)
            and trust_contains(e.title, profile.title)
        ]
        if len(matches) != 1:
            return self._target_stop('reconcile_ambiguous')
        entry = matches[0]
        key = appointment_key(profile, entry.date_text, entry.time_text)
        if key is None:
            return self._target_stop('reconcile_identity_missing')
        if (not trust_equals(entry.title, profile.title)
                or tuple(map(normalize, entry.destination or ())) != tuple(map(normalize, profile.destination))):
            return self._target_stop('schedule_destination_unverified')
        period = self.config.ben_trust_period
        if period == '' or not trust_contains(entry.time_text, period):
            return self._target_stop('reconcile_wrong_time')

        rec = store.get(key)
        already = rec is not None and rec.stage in (
            Stage.SCHEDULED, Stage.IN_ENCOUNTER, Stage.COMPLETED,
        )
        if not already:
            try:
                store.put(AppointmentRecord(
                    key=key,
                    character_id=profile.character_id,
                    event_id=profile.event_id,
                    slot_text=entry.time_text,
                    stage=Stage.SCHEDULED,
                    answered_steps=0,
                ))
            except ProgressUnreadable:
                return self._target_stop('progress_unreadable')
            self.invite_done += 1
            self.trust_invites_sent += 1
        try:
            store.clear_pending(profile)
        except ProgressUnreadable:
            return self._target_stop('progress_unreadable')

        self._trust_entry = entry
        self._trust_key = key
        gate = ports.travel_gate
        if gate is not None and gate(entry):
            return self.round_success(status='需赴约')
        return self._target_stop('invited_not_due')

    @node_from(from_name='目标-核对日程', status='需邀约')
    @operation_node(name='目标-确认在列表', screenshot_before_round=False,
                    node_max_retry_times=3)
    def target_ensure_on_list(self) -> OperationRoundResult:
        """目标模式的列表确认：绝不清理无关 DM，绝不用 CLOSE 兜底。"""
        if self._trust_input_blocked():
            return self._target_stop('paused_or_stopped')
        screen = self.screenshot()
        if self._is_on_contact_list(screen):
            return self.round_success(status='目标在列表')
        # 别人的过期 DM 不归目标模式管，不清理；实机证据（2026-11-28）：会话 tab 带红色
        # 感叹号徽标时联系人 tab 照样能切过去，所以不再因徽标停手，而是真切一次 tab
        # 再用「剩余邀约」文字验证；切不过去才停手（零清理输入）。
        self._back_to_contact_list()
        if self._is_on_contact_list(self.screenshot()):
            return self.round_success(status='目标在列表')
        return self._target_stop('not_on_contact_list')

    @node_from(from_name='目标-核对日程', status='目标停止')
    @node_from(from_name='传送到录像店', status='目标停止')
    @node_from(from_name='唤出 knock knock', status='目标停止')
    @node_from(from_name='目标-确认在列表', status='目标停止')
    @node_from(from_name='目标-前往', status='目标停止')
    @node_from(from_name='目标-互动', status='目标停止')
    @node_from(from_name='目标-赴约对话', status='目标停止')
    @node_from(from_name='目标-赴约对话', status='赴约完成')
    @node_from(from_name='目标-点击邀约', status='目标停止')
    @node_from(from_name='目标-选邀约回复', status='目标停止')
    @node_from(from_name='目标-选时段', status='目标停止')
    @node_from(from_name='目标-加入日程', status='目标停止')
    @node_from(from_name='目标-核对邀约结果', status='目标停止')
    @node_from(from_name='挑选代理人', status='目标停止')
    @operation_node(name='目标-结束', screenshot_before_round=False)
    def target_finish(self) -> OperationRoundResult:
        """目标模式终态：零输入（不点关闭、不点取消），只汇报。"""
        message = (
            f'目标模式结束：邀约发出 {self.trust_invites_sent} 次，'
            f'赴约完成 {self.trust_completed} 次'
        )
        if self.trust_stop_reason:
            message += f'，停手原因 {self.trust_stop_reason}'
        log.info(message)
        return self.round_success(message)



    # ─── 学习模式节点（opt-in；trust_learn_enabled 关时永远不会进入） ─────

    def _learn_stop(self, reason: str) -> OperationRoundResult:
        """学习模式停手出口：记原因，零输入，进 学习-结束。"""
        self.trust_stop_reason = reason
        log.info(f'学习模式停手：{reason}')
        try:
            frame = self.screenshot()
            self._passive_novelty('learn_stop', reason,
                                  self._ocr_texts(frame), frame=frame)
        except Exception:
            pass
        return self.round_success(status='学习停止')

    DM_HISTORY_DIVIDER = '历史消息'

    def _learn_dm_context(self, screen, bars):
        """从 OCR + 选项条构造 DM 上下文（best effort，实机单帧标定）：

        prompt = REPLY 标签以上、头区以下的会话区文字（多气泡拼接，空格连接）；
        options = 唯一落在白色选项条内部的文字。文字在条外/条内多义 => None。
        """
        ocr_items = self._ocr_results(screen, sc.CHAT_AREA)
        reply_y = None
        for item in ocr_items:
            if item.data.strip() == 'REPLY':
                reply_y = item.center.y
                break
        x1, y1, x2, y2 = self.LEARN_HEADER_AREA
        # 历史消息分隔线（实机 2026-11-29 新开场 DM：分隔线以上是旧会话，不是新提示）：
        # 唯一识别且在头区与 REPLY 之间 => prompt 只取分隔线之后；多个/落在 REPLY 之后 => 歧义不猜；
        # 没有分隔线 => 原行为（普通未分隔 prompt 不变）。分隔线之后没有文字 = 无新提示的开场（prompt 为空）。
        dividers = [i for i in ocr_items if trust_equals(i.data, self.DM_HISTORY_DIVIDER)
                    and i.center.y > y2]
        if len(dividers) > 1:
            return None, None
        divider_y = None
        if dividers:
            divider_y = dividers[0].center.y
            if reply_y is not None and divider_y >= reply_y:
                return None, None
        prompt_parts = []
        for item in sorted(ocr_items, key=lambda i: (i.center.y, i.center.x)):
            cx, cy = item.center.x, item.center.y
            if cy <= y2:  # 头区及以上不算
                continue
            if divider_y is not None and cy <= divider_y:  # 分隔线及以上（旧会话）不算
                continue
            if reply_y is not None and cy >= reply_y:
                continue
            if item.data.strip() in ('REPLY', ''):
                continue
            prompt_parts.append(item.data)
        prompt = ' '.join(prompt_parts)
        options: list[str] = []
        for bar in bars:
            bx1, by1, bx2, by2 = bar
            inside = [
                item.data for item in ocr_items
                if bx1 <= item.center.x <= bx2 and by1 <= item.center.y <= by2
            ]
            if len(inside) != 1:
                return None, None  # 条内文字不唯一 => 不可解析
            options.append(inside[0])
        return prompt, options

    LEARN_CARD_TITLE_Y = (440, 580)   # 约会卡标题带（real 帧：猫与狗与邦布与熊 y512）
    LEARN_PERIODS = ('上午', '下午', '夜晚')  # 凌晨 实机灰置带图钉 = 不可选，绝不点

    def _read_schedule_card(self, screen, items: list) -> dict | None:
        """正向识别约会日程卡（real 帧 2026-11-28 标定）。任一条件不符 => None。

        需要全中：在 knock knock + Ben 头区精确 + 无 REPLY 卡 + 标题带唯一文字
        + 上午/下午/夜晚 各恰好一次 + 加入日程 恰好一次 + 无 开始邀约同行/查看日程。
        """
        if not self._in_knock_knock(screen):
            return None
        if self._pending_reply_present(screen):
            return None
        if not self._learn_header_is_ben(items):
            return None
        chat = self._ocr_results(screen, sc.CHAT_AREA)
        texts = [i.data for i in chat]
        for banned in ('开始邀约同行', '查看日程'):
            if any(banned in t for t in texts):
                return None
        y1, y2 = self.LEARN_CARD_TITLE_Y
        noise = ('上午', '下午', '夜晚', '凌晨', '加入日程', '以上为最新', 'REPLY')
        titles = [
            i for i in chat
            if y1 <= i.center.y <= y2
            and not any(n in i.data for n in noise)
            and len(i.data.strip()) >= 2
        ]
        if len(titles) != 1:
            return None
        periods: dict = {}
        for label in self.LEARN_PERIODS:
            hits = [i for i in chat if i.data.strip() == label]
            if len(hits) != 1:
                return None
            periods[label] = (hits[0].center.x, hits[0].center.y)
        join = [i for i in chat if '加入日程' in i.data]
        if len(join) != 1:
            return None
        return {
            'title': titles[0].data.strip(),
            'periods': periods,
            'join': (join[0].center.x, join[0].center.y),
        }

    def _read_scheduled_card(self, screen, items: list) -> dict | None:
        """正向识别"已排期"约会卡（real 帧 p4_09 2026-11-28）。任一不符 => None。

        需要全中：在 knock knock + Ben 头区精确 + 无 REPLY + 标题带唯一文字
        + 查看日程 恰好一次、在标题正下方窗口内（title.y+30..+200、x±250）
        + 无任何 加入日程/开始邀约同行/时段标签 + 无确认框类文字。
        """
        if not self._in_knock_knock(screen):
            return None
        if self._pending_reply_present(screen):
            return None
        if not self._learn_header_is_ben(items):
            return None
        chat = self._ocr_results(screen, sc.CHAT_AREA)
        texts = [i.data for i in chat]
        for banned in ('加入日程', '开始邀约同行', '上午', '下午', '夜晚', '凌晨'):
            if any(t.strip() == banned or banned in t for t in texts):
                return None
        for confirm in ('确定', '取消', '是否'):
            if any(t.strip() == confirm for t in texts):
                return None
        y1, y2 = self.LEARN_CARD_TITLE_Y
        noise = ('查看日程', '以上为最新', 'REPLY')
        titles = [
            i for i in chat
            if y1 <= i.center.y <= y2
            and not any(n in i.data for n in noise)
            and len(i.data.strip()) >= 2
        ]
        if len(titles) != 1:
            return None
        title_item = titles[0]
        tx, ty = title_item.center.x, title_item.center.y
        views = [
            i for i in chat
            if '查看日程' in i.data
            and ty + 30 <= i.center.y <= ty + 200
            and abs(i.center.x - tx) <= 250
        ]
        if len(views) != 1:
            return None
        return {
            'title': title_item.data.strip(),
            'view': (views[0].center.x, views[0].center.y),
        }

    @staticmethod
    def _region_pixels(frame, cx: int, cy: int, x_half: int,
                       y_top_off: int, y_bot_off: int):
        x1 = max(0, cx - x_half)
        x2 = min(frame.shape[1], cx + x_half)
        y1 = max(0, cy + y_top_off)
        y2 = min(frame.shape[0], cy + y_bot_off)
        if x2 <= x1 or y2 <= y1:
            return None
        return frame[y1:y2, x1:x2]

    @classmethod
    def _region_metrics(cls, frame, cx: int, cy: int, x_half: int,
                        y_top_off: int, y_bot_off: int) -> dict:
        """区域像素统计：mean BGR + mean 亮度。 black frame => 全零，仍是数字。"""
        try:
            region = cls._region_pixels(frame, cx, cy, x_half, y_top_off, y_bot_off)
            if region is None:
                return {}
            arr = region.astype(np.float64)
            mean_bgr = arr.mean(axis=(0, 1))
            return {
                'mean_b': round(float(mean_bgr[0]), 2),
                'mean_g': round(float(mean_bgr[1]), 2),
                'mean_r': round(float(mean_bgr[2]), 2),
                'mean_brightness': round(float(arr.mean()), 2),
            }
        except Exception:
            return {}

    def _card_metrics(self, frame, card: dict) -> dict:
        """每个时段按钮区 + 加入日程条区的像素统计（点击前/后的视觉证据）。

        时段带 selected_frac（黄绿高亮占比）；加入日程带 join_max/join_frac150。
        """
        metrics = {}
        for label, (cx, cy) in card['periods'].items():
            m = self._region_metrics(frame, cx, cy, 80, -125, 25)
            region = self._region_pixels(frame, cx, cy, 80, -125, 25)
            if region is not None:
                m['selected_frac'] = round(yellow_green_fraction(region), 4)
            metrics[label] = m
        jx, jy = card['join']
        jm = self._region_metrics(frame, jx, jy, 200, -35, 35)
        jregion = self._region_pixels(frame, jx, jy, 200, -35, 35)
        if jregion is not None:
            jmax, jfrac = join_gray_stats(jregion)
            jm['join_max'] = round(jmax, 1)
            jm['join_frac150'] = round(jfrac, 4)
        metrics['加入日程'] = jm
        return metrics

    @staticmethod
    def _card_selection_state(metrics: dict) -> dict:
        """每个时段 selected/unselected/ambiguous（无 metrics => ambiguous）。"""
        out = {}
        for label in ('上午', '下午', '夜晚'):
            frac = (metrics.get(label) or {}).get('selected_frac')
            out[label] = classify_selected(frac) if isinstance(frac, (int, float)) else 'ambiguous'
        return out

    @staticmethod
    def _join_state(metrics: dict) -> str:
        jm = metrics.get('加入日程') or {}
        jmax = jm.get('join_max')
        jfrac = jm.get('join_frac150')
        if not isinstance(jmax, (int, float)) or not isinstance(jfrac, (int, float)):
            return 'ambiguous'
        return classify_join_enabled(jmax, jfrac)

    @node_from(from_name='唤出 knock knock', status='学习模式')
    @operation_node(name='学习-回复循环', screenshot_before_round=False,
                    node_max_retry_times=40)
    def learn_reply_loop(self) -> OperationRoundResult:
        """Ben 待回复 DM 里的学习循环：每次执行至多一个剧情选择。

        铁律：新奇记录先于一切输入；意图在点击前持久化；确认不到转移就
        让意图停在 pending，重试/重启零点击；绝不邀约/赴约/点日程。
        """
        if self._trust_input_blocked():
            return self._learn_stop('paused_or_stopped')
        screen = self.screenshot()
        items = self._ocr_results(screen)
        labels = self._ocr_texts(screen)

        in_kk = self._in_knock_knock(screen)
        reply_present = self._pending_reply_present(screen)
        if in_kk and not reply_present:
            # REPLY 卡消失不等于对话走完：Ben 下一条消息/REPLY 卡可能延迟出现。
            # 有界 settle：连续 K=4 次 fresh 读（retry wait>=1.5s）正向身份无卡才算完；
            # 身份丢了 => 停。全程零输入。
            if not self._learn_header_is_ben(items):
                return self._learn_stop('learn_identity_unknown')
            self._learn_novelty().observe(
                'dm_settling', 'waiting for next DM state',
                [t for t in labels if 'uid' not in t.casefold()], frame=screen)
            self._learn_settle_count += 1
            if self._learn_settle_count < 4:
                return self.round_retry('学习收尾确认', wait=1.6)
            novelty = self._learn_novelty()
            novelty.observe('dm_finished', 'reply card gone after settle', labels, frame=screen)
            evidence_labels = [
                t for t in labels
                if any(k in t for k in ('加入日程', '查看日程', '开始邀约同行', '[待办]', '【待办】'))
            ]
            if evidence_labels:
                log.info(f'学习模式只读观察到日程相关文字：{evidence_labels}')
            # 正向日程卡 => 进 学习-选时段；已排期卡 => 学习-查看日程；其余只读收尾
            if self._read_schedule_card(screen, items) is not None:
                return self.round_success(status='学习日程卡')
            if self._read_scheduled_card(screen, items) is not None:
                return self.round_success(status='学习已排期')
            if self._read_cleanup_done(screen, items) is not None:
                return self.round_success(status='学习旧信已处理')
            return self.round_success(status='学习完成')
        if reply_present:
            self._learn_settle_count = 0  # REPLY 再现 => 收尾计数清零

        positive = (
            in_kk and reply_present and self._learn_header_is_ben(items)
        )
        if not positive:
            self._passive_novelty('unknown', 'learn identity failed', labels, frame=screen)
            return self._learn_stop('learn_identity_unknown')

        count = getattr(self, '_learn_choices_made', 0)
        if count >= self.LEARN_MAX_CHOICES:
            return self._learn_stop('learn_budget')

        # 新奇记录先于一切输入
        novelty = self._learn_novelty()
        novelty.observe('dm_reply_pending', 'ben reply pending', labels, frame=screen)

        # 未了结意图 => 零点击（绝不重发）
        history = self._learn_history()
        if history.unacknowledged_intents(BEN.character_id):
            return self._learn_stop('unacknowledged_intent')

        bars = self._find_option_bars(screen)
        prompt, option_labels = self._learn_dm_context(screen, bars)
        if prompt is None or not option_labels or len(option_labels) != len(bars):
            return self._learn_stop('learn_options_unresolved')

        ctx = make_context(BEN.character_id, 'dm', None, 'dm_reply_pending',
                           prompt, option_labels)
        story_options = []
        for label, bar in zip(option_labels, bars):
            center = Point((bar[0] + bar[2]) // 2, (bar[1] + bar[3]) // 2)
            story_options.append(StoryOption(label=label, point=center, is_story_reply=True))
        choice = choose_reply(history, ctx, story_options, goal_event_id=None)
        if choice.label is None:
            return self._learn_stop(f'learn_policy_{choice.reason}')

        trace_id = getattr(self, '_learn_trace_id', None)
        if trace_id is None:
            import uuid as _uuid
            trace_id = _uuid.uuid4().hex[:8]
            self._learn_trace_id = trace_id

        try:
            intent_id = history.begin_choice(
                ctx, option_labels, choice.label, trace_id,
                evidence_ref=None, provenance='learn_policy')
        except Exception as exc:
            log.warning(f'学习模式意图持久化失败，零输入：{exc}')
            return self._learn_stop('history_unwritable')

        if self._trust_input_blocked():
            return self._learn_stop('paused_or_stopped')
        if not self._target_click(choice.point, wait=sc.DIALOG_WAIT):
            return self._learn_stop('paused_or_stopped')
        self._learn_choices_made = count + 1

        # 转移确认：正向身份 + 上下文已变化（旧选项不再全部在）
        def _moved_on(frame) -> bool:
            if self._trust_input_blocked():
                return False
            if not self._in_knock_knock(frame):
                return False
            new_labels = self._ocr_texts(frame, sc.CHAT_AREA)
            normed_new = {normalize(t) for t in new_labels}
            old_normed = {normalize(t) for t in option_labels}
            return not old_normed.issubset(normed_new)

        if not self._confirm_transition(_moved_on):
            # 意图保持 pending；重试/重启看到 pending => 零点击
            return self._learn_stop('learn_click_unacknowledged')

        after = self.screenshot()
        after_bars = self._find_option_bars(after)
        next_prompt, next_options = self._learn_dm_context(after, after_bars)
        if next_prompt is None:
            next_prompt, next_options = '', []
        try:
            history.complete_choice(
                intent_id, next_prompt, next_options or [],
                RewardObs.not_applicable(),
                evidence_ref=self._save_novelty_frame(after, f'after_{intent_id}'),
            )
        except Exception as exc:
            log.warning(f'学习模式完成记录失败：{exc}')
        return self.round_retry('学习继续', wait=1)

    @node_from(from_name='学习-回复循环', status='学习日程卡')
    @operation_node(name='学习-选时段', screenshot_before_round=False,
                    node_max_retry_times=8)
    def learn_choose_period(self) -> OperationRoundResult:
        """约会日程卡上点一次配置的时段（绝不点 凌晨/加入日程）。

        铁律：新奇记录(含像素 metrics)先于一切输入；period_intent 在点击前持久化；
        period_clicked 已存在 => 永不重点；intent 无 clicked => 重启零点击；
        点完只读停手 calibration —— 选中/可用的视觉证据还没从 real after 帧标定，
        绝不点 加入日程。
        """
        if self._trust_input_blocked():
            return self._learn_stop('paused_or_stopped')
        screen = self.screenshot()
        items = self._ocr_results(screen)
        labels = self._ocr_texts(screen)
        card = self._read_schedule_card(screen, items)
        if card is None:
            return self._learn_stop('learn_identity_unknown')

        # (a) 新奇记录先于输入，带像素 metrics
        metrics = self._card_metrics(screen, card)
        novelty = self._learn_novelty()
        novelty.observe('schedule_card', 'period choice', labels,
                        frame=screen, title=card['title'], metrics=metrics)

        history = self._learn_history()
        trace_id = getattr(self, '_learn_trace_id', None)
        if trace_id is None:
            import uuid as _uuid
            trace_id = _uuid.uuid4().hex[:8]
            self._learn_trace_id = trace_id

        # (b) 只按读到的标题绑定观察到的事件，绝不绑配置的音像店事件；每 trace 一次
        observed_event = 'observed:' + normalize(card['title'])
        if not any(b.get('event_id') == observed_event for b in history.bindings_for(trace_id)):
            try:
                history.bind_event(trace_id, event_id=observed_event,
                                   destination=None, appointment_key=None,
                                   evidence_ref=self._save_novelty_frame(screen, f'card_{trace_id}'),
                                   provenance='plugin')
            except Exception as exc:
                log.warning(f'学习模式绑定失败：{exc}')

        # (c) 时段校验：配置值必须在三个可点标签里且恰读一次（凌晨/无效 => 停）
        period = getattr(self.config, 'ben_trust_period', '')
        if period not in card['periods']:
            return self._learn_stop('learn_period_invalid')
        key = f'{BEN.character_id}|{normalize(card["title"])}|{period}'

        # 配置时段已正向选中且其余正向未选 => 跳过冗余点击。
        # 谁选中的不可知（实机修正 2026-11-28：owner 确认是他手动点的，
        # 不存在游戏自动选中）—— 只记录 verified 状态，不断言来源。
        # 配置时段未选中（无选中 / 别的时段被选中）=> 主动点配置时段，
        # 绝不假设默认选中、绝不等待任何"自动选中"。
        selection = self._card_selection_state(metrics)
        if (selection.get(period) == 'selected'
                and all(selection.get(l) == 'unselected'
                        for l in self.LEARN_PERIODS if l != period)):
            try:
                history.record_event_observation(
                    trace_id, 'period_selected',
                    {'period': period, 'source': 'verified_selected_source_unknown',
                     'metrics': metrics},
                    key=key)
            except Exception as exc:
                log.warning(f'学习模式 period_selected 记录失败：{exc}')
            log.info(f'学习模式：{period} 已正向选中（来源不可知），无需点击')
            return self.round_success(status='学习可加入')
        # 两个及以上选中 / 分类 ambiguous => 零点击停手
        n_selected = sum(1 for v in selection.values() if v == 'selected')
        if n_selected >= 2 or 'ambiguous' in selection.values():
            return self._learn_stop('learn_period_unverified')

        # 已点过 => 永不重点
        if history.event_observations('period_clicked', key):
            return self._learn_stop('learn_period_already_clicked')
        # 有意图无点击（重启/未验收） => 零点击
        if history.event_observations('period_intent', key):
            return self._learn_stop('unacknowledged_period_intent')

        try:
            history.record_event_observation(trace_id, 'period_intent',
                                             {'period': period, 'title': card['title']},
                                             key=key)
        except Exception as exc:
            log.warning(f'学习模式 period_intent 持久化失败，零输入：{exc}')
            return self._learn_stop('history_unwritable')

        # (d) 单次守护点击 + 有界 fresh 读采 after 证据
        cx, cy = card['periods'][period]
        if self._trust_input_blocked():
            return self._learn_stop('paused_or_stopped')
        if not self._target_click(Point(cx, cy), wait=sc.DIALOG_WAIT):
            return self._learn_stop('paused_or_stopped')

        after_metrics = None
        after_ref = None
        confirmed = False
        for _ in range(3):
            if self._trust_input_blocked():
                return self._learn_stop('paused_or_stopped')
            time.sleep(1.0)
            after = self.screenshot()
            after_items = self._ocr_results(after)
            after_card = self._read_schedule_card(after, after_items)
            if after_card is None:
                continue
            after_metrics = self._card_metrics(after, after_card)
            after_ref = self._save_novelty_frame(after, f'period_after_{trace_id}')
            confirmed = True
        if not confirmed:
            # 身份确认不到：intent 无 clicked => 重启零点击
            return self._learn_stop('learn_click_unacknowledged')
        # 验收：配置时段正向选中且其余正向未选 => 通过；混合/无 => 停，零后续输入
        after_selection = self._card_selection_state(after_metrics or {})
        if not (after_selection.get(period) == 'selected'
                and all(after_selection.get(l) == 'unselected'
                        for l in self.LEARN_PERIODS if l != period)
                and self._join_state(after_metrics or {}) == 'enabled'):
            return self._learn_stop('learn_period_unverified')
        try:
            history.record_event_observation(
                trace_id, 'period_clicked',
                {'period': period, 'before': metrics, 'after': after_metrics},
                evidence_ref=after_ref, key=key)
        except Exception as exc:
            log.warning(f'学习模式 period_clicked 记录失败：{exc}')
        return self.round_success(status='学习可加入')

    @node_from(from_name='学习-选时段', status='学习可加入')
    @operation_node(name='学习-加入日程', screenshot_before_round=False,
                    node_max_retry_times=8)
    def learn_join_schedule(self) -> OperationRoundResult:
        """点一次 加入日程（仅当视觉证据齐全）。此后只读停手，绝不点别的。

        铁律：join_intent 先于点击；join_clicked 已存在/有意图无点击 => 零点击；
        点完 K=4 次 fresh 读（>=1.5s 间隔、正向身份、零输入）采集全部文字证据；
        只有 after 帧同时再现精确标题 + 查看日程 才记 schedule_confirmed。
        """
        if self._trust_input_blocked():
            return self._learn_stop('paused_or_stopped')
        screen = self.screenshot()
        items = self._ocr_results(screen)
        labels = self._ocr_texts(screen)
        card = self._read_schedule_card(screen, items)
        if card is None:
            return self._learn_stop('learn_identity_unknown')
        metrics = self._card_metrics(screen, card)

        period = getattr(self.config, 'ben_trust_period', '')
        if period not in card['periods']:
            return self._learn_stop('learn_period_invalid')
        selection = self._card_selection_state(metrics)
        if not (selection.get(period) == 'selected'
                and all(selection.get(l) == 'unselected'
                        for l in self.LEARN_PERIODS if l != period)):
            return self._learn_stop('learn_period_unverified')
        if self._join_state(metrics) != 'enabled':
            return self._learn_stop('learn_join_not_enabled')

        # 正向证据齐了：新奇记录先于输入
        novelty = self._learn_novelty()
        novelty.observe('schedule_card_joinable', 'join enabled', labels,
                        frame=screen, title=card['title'], metrics=metrics)

        history = self._learn_history()
        trace_id = getattr(self, '_learn_trace_id', None)
        if trace_id is None:
            import uuid as _uuid
            trace_id = _uuid.uuid4().hex[:8]
            self._learn_trace_id = trace_id
        key = f'{BEN.character_id}|{normalize(card["title"])}|{period}'

        if history.event_observations('join_clicked', key):
            return self._learn_stop('learn_join_already_clicked')
        if history.event_observations('join_intent', key):
            return self._learn_stop('unacknowledged_join_intent')
        try:
            history.record_event_observation(trace_id, 'join_intent',
                                             {'period': period, 'title': card['title']},
                                             key=key)
        except Exception as exc:
            log.warning(f'学习模式 join_intent 持久化失败，零输入：{exc}')
            return self._learn_stop('history_unwritable')

        jx, jy = card['join']
        if self._trust_input_blocked():
            return self._learn_stop('paused_or_stopped')
        if not self._target_click(Point(jx, jy), wait=sc.DIALOG_WAIT):
            return self._learn_stop('paused_or_stopped')

        # 有界 fresh 读：K=4，>=1.5s 间隔，正向身份，零输入
        after_labels: list = []
        after_ref = None
        after_metrics = None
        reads = 0
        for _ in range(4):
            if self._trust_input_blocked():
                return self._learn_stop('paused_or_stopped')
            time.sleep(1.6)
            after = self.screenshot()
            after_items = self._ocr_results(after)
            if not (self._in_knock_knock(after) and self._learn_header_is_ben(after_items)):
                continue
            reads += 1
            after_labels = self._ocr_texts(after)
            if reads == 1:
                after_ref = self._save_novelty_frame(after, f'join_after_{trace_id}')
                after_card = self._read_schedule_card(after, after_items)
                if after_card is not None:
                    after_metrics = self._card_metrics(after, after_card)
        if reads == 0:
            return self._learn_stop('learn_join_unconfirmed')

        novelty.observe('join_after', 'after join click', after_labels,
                        frame=None, title=None, metrics=None)
        # 确认判据：精确标题再现 + 查看日程 同现；缺任一 => unconfirmed
        title_seen = any(trust_contains(t, card['title']) for t in after_labels)
        review_seen = any('查看日程' in t for t in after_labels)
        confirmed_join = title_seen and review_seen
        try:
            history.record_event_observation(
                trace_id, 'join_clicked',
                {'period': period, 'before': metrics, 'after': after_metrics,
                 'labels': after_labels},
                evidence_ref=after_ref, key=key)
            if confirmed_join:
                history.record_event_observation(
                    trace_id, 'schedule_confirmed',
                    {'title': card['title'], 'period': period,
                     'confirmed_by': 'title+查看日程'},
                    evidence_ref=after_ref, key=key)
        except Exception as exc:
            log.warning(f'学习模式 join_clicked 记录失败：{exc}')
        if confirmed_join:
            return self._learn_stop('learn_join_clicked')
        return self._learn_stop('learn_join_unconfirmed')

    @node_from(from_name='学习-回复循环', status='学习已排期')
    @operation_node(name='学习-查看日程', screenshot_before_round=False,
                    node_max_retry_times=8)
    def learn_view_schedule(self) -> OperationRoundResult:
        """只读查看一次已排期日程（owner 批准的唯一一次）。

        铁律：新奇记录先于一切输入；view_schedule_intent 在点击前持久化；
        intent 无 clicked / clicked 已存在 => 零点击；点击后 K=4 次 fresh 读
        （>=1.5s 间隔，零输入，不要求 Ben DM 身份 —— 日程视图可能是别的画面），
        绝不点关闭/X/返回/任何东西；只摘录 OCR 原文为 evidence_quotes，
        到期状态不推断，一律 unknown。leave the screen as is。
        """
        if self._trust_input_blocked():
            return self._learn_stop('paused_or_stopped')
        screen = self.screenshot()
        items = self._ocr_results(screen)
        labels = self._ocr_texts(screen)
        card = self._read_scheduled_card(screen, items)
        if card is None:
            return self._learn_stop('learn_identity_unknown')

        # (a) 新奇记录先于输入
        novelty = self._learn_novelty()
        novelty.observe('scheduled_card', 'scheduled card with view control', labels,
                        frame=screen, title=card['title'])

        history = self._learn_history()
        trace_id = getattr(self, '_learn_trace_id', None)
        if trace_id is None:
            import uuid as _uuid
            trace_id = _uuid.uuid4().hex[:8]
            self._learn_trace_id = trace_id
        key = f'{BEN.character_id}|{normalize(card["title"])}'

        # (b) 防重入
        if history.event_observations('view_schedule_clicked', key):
            return self._learn_stop('learn_view_already_done')
        if history.event_observations('view_schedule_intent', key):
            return self._learn_stop('unacknowledged_view_intent')

        # (c) 意图先于点击
        try:
            history.record_event_observation(trace_id, 'view_schedule_intent',
                                             {'title': card['title']},
                                             key=key)
        except Exception as exc:
            log.warning(f'学习模式 view_schedule_intent 持久化失败，零输入：{exc}')
            return self._learn_stop('history_unwritable')

        # (d)(e) 暂停/停止闸门 + 单次守护点击（OCR 条目中心，绝不写死坐标）
        if self._trust_input_blocked():
            return self._learn_stop('paused_or_stopped')
        vx, vy = card['view']
        if not self._target_click(Point(vx, vy), wait=sc.DIALOG_WAIT):
            return self._learn_stop('paused_or_stopped')

        # (f) K=4 次有界 fresh 读，零输入；不要求 DM 身份；绝不点任何东西
        labels_before = list(labels)
        labels_after: list = []
        after_ref = None
        in_kk_after = False
        final_frame = None
        for _ in range(4):
            if self._trust_input_blocked():
                return self._learn_stop('paused_or_stopped')
            time.sleep(1.6)
            frame = self.screenshot()
            labels_after = self._ocr_texts(frame)
            final_frame = frame
            if after_ref is None:
                after_ref = self._save_novelty_frame(frame, f'view_after_{trace_id}')
            in_kk_after = self._in_knock_knock(frame)

        # (g) 记录：changed/身份/摘录原文；到期状态绝不推断
        changed = sorted(labels_before) != sorted(labels_after)
        evidence_quotes = schedule_evidence_quotes(labels_after)
        phase = 'schedule_view' if evidence_quotes else 'unknown'
        novelty.observe(phase, 'after view schedule click', labels_after,
                        frame=None, title=card['title'])
        try:
            history.record_event_observation(
                trace_id, 'view_schedule_clicked',
                {'title': card['title'],
                 'labels_before': labels_before,
                 'labels_after': labels_after,
                 'changed': changed,
                 'in_kk_after': in_kk_after,
                 'evidence_quotes': evidence_quotes,
                 'due_status': 'unknown'},
                evidence_ref=after_ref, key=key)
        except Exception as exc:
            log.warning(f'学习模式 view_schedule_clicked 记录失败：{exc}')
        log.info(f'学习模式：查看日程只读完成，evidence_quotes={evidence_quotes}')
        return self._learn_stop('learn_view_inspected')

    LEARN_CLEANUP_BANNED = ('确定', '取消', '是否', '加入日程', '查看日程', '开始邀约同行',
                            '[待办]', '【待办】', '上午', '下午', '夜晚', '凌晨')
    QUOTA_RE = re.compile(r'^剩余邀约([0-3])/3$')

    def _read_cleanup_done(self, screen, items: list) -> dict | None:
        """正向识别「Ben 旧邀约会话已处理」（real 帧 newday_p2_end 2026-11-29 标定）。

        全中才返回：knock knock + Ben 头区 + 无 REPLY/选项条 + 右栏无日程卡/弹窗控件
        + 右栏最后一条消息等于 CLEANUP_ENDS 里 Ben 的结束句 + 其下有 以上为最新
        + 左栏 Ben 行唯一（别名精确）、该行无红色感叹号、无 [回复]/[待办]。
        其他角色的行不否决；顶部 tab 徽标也不看（整表信号 != 本行结果）。
        任一缺失/歧义 => None（调用方零输入只读收尾，绝不推断「没有 active 约会」）。
        """
        end = CLEANUP_ENDS.get(BEN.character_id)
        if end is None or not self._in_knock_knock(screen):
            return None
        if self._pending_reply_present(screen) or not self._learn_header_is_ben(items):
            return None
        if self._find_option_bars(screen):
            return None
        cx1, cy1, cx2, cy2 = sc.CHAT_AREA.x1, sc.CHAT_AREA.y1, sc.CHAT_AREA.x2, sc.CHAT_AREA.y2
        hy2 = self.LEARN_HEADER_AREA[3]
        chat = [i for i in items if cx1 <= i.center.x <= cx2 and hy2 < i.center.y <= cy2]
        texts = [i.data for i in chat]
        if any(b in t for t in texts for b in self.LEARN_CLEANUP_BANNED):
            return None
        tails = [i for i in chat if trust_equals(i.data, '以上为最新')]
        body = [i for i in chat if not trust_equals(i.data, '以上为最新')]
        if len(tails) != 1 or not body:
            return None
        bottom_y = max(i.center.y for i in body)
        last_line = [i for i in body if bottom_y - i.center.y <= 15]
        if len(last_line) != 1:
            return None  # 最后一行有多个文字块 => 最后一条消息歧义
        last = last_line[0]
        if last.center.y >= tails[0].center.y:
            return None
        if not any(trust_equals(last.data, phrase) for phrase in end.phrases):
            return None
        lx1, ly1, lx2, ly2 = sc.LIST_AREA.x1, sc.LIST_AREA.y1, sc.LIST_AREA.x2, sc.LIST_AREA.y2
        left = [i for i in items if lx1 <= i.center.x <= lx2 and ly1 <= i.center.y <= ly2]
        names = [i for i in left if any(trust_equals(i.data, a) for a in BEN.contact_names)]
        if len(names) != 1:
            return None
        row_y = names[0].center.y
        row_texts = [i.data for i in left
                     if i is not names[0] and row_y - 10 <= i.center.y <= row_y + 60
                     and i.data.strip()]
        if not row_texts:
            return None  # Ben 行预览缺失（空白 OCR）不当作「干净」
        if any('回复' in t or '待办' in t for t in row_texts):
            return None
        if any(abs(m.y - row_y) < 40 for m in self._list_exclamations(screen)):
            return None
        return {'row_y': row_y, 'end_phrase': last.data.strip(), 'row_texts': row_texts}

    def _remain_items(self, screen, items: list | None = None) -> list:
        """全帧 OCR 条目里中心落在 sc.REMAIN_AREA 内的那些（几何过滤，不裁剪后再 OCR）。

        裁剪后 OCR 会把贴着区域左缘的「剩」切掉（实机 2026-11-29 日志 581-595：
        crop 读到「余邀约3/3」而全帧读到「剩余邀约3/3」），所以改成全帧 OCR + 中心点过滤。
        """
        if items is None:
            items = self._ocr_results(screen)
        area = sc.REMAIN_AREA
        return [i for i in items
                if area.x1 <= i.center.x <= area.x2 and area.y1 <= i.center.y <= area.y2]

    def _quota_snapshot(self, screen, items: list | None = None) -> tuple:
        """联系人页「剩余邀约N/3」的唯一字面读数。返回 (N|None, reason, 区域内原文列表)。

        要 knock knock 身份 + REMAIN_AREA 内恰好一个含「剩余邀约」的文字，且整串
        是 剩余邀约N/3（N=0..3，含 0）。裸数字/残缺/多义/不在联系人页 => None。
        """
        labels = [i.data for i in self._remain_items(screen, items)]
        if not self._in_knock_knock(screen):
            return None, 'not_in_knock_knock', labels
        hits = [t.strip().replace(' ', '') for t in labels if sc.REMAIN_KEYWORD in t]
        if not hits:
            return None, 'no_label', labels
        if len(hits) != 1:
            return None, 'ambiguous', labels
        match = self.QUOTA_RE.match(hits[0])
        if match is None:
            return None, 'malformed', labels
        return int(match.group(1)), 'ok', labels

    def _read_quota(self, screen) -> tuple:
        """(N|None, reason)；见 _quota_snapshot。"""
        count, reason, _labels = self._quota_snapshot(screen)
        return count, reason

    def _on_contacts_positive(self, screen, items: list | None = None) -> bool:
        """knock knock 里 REMAIN_AREA 内有「剩余邀约」字样 = 正在联系人页（读得懂与否另说）。"""
        if not self._in_knock_knock(screen):
            return False
        return any(sc.REMAIN_KEYWORD in i.data for i in self._remain_items(screen, items))

    def _quota_two_reads(self, first_screen=None, tries: int = 6) -> tuple:
        """两次 fresh 一致读数。返回 (N|None, reason, 最后一帧, 区域内原文)。零输入。

        第一个有效读数出现后再取一次 fresh 读数，必须相同；不同 => unknown。
        """
        value = None
        frame = first_screen
        labels: list = []
        for attempt in range(tries):
            if self._trust_input_blocked():
                return None, 'paused_or_stopped', frame, labels
            if frame is None or attempt > 0:
                time.sleep(1.0)
                frame = self.screenshot()
            got, reason, labels = self._quota_snapshot(frame)
            if got is None:
                value = None
                continue
            if value is None:
                value = got
                continue
            return ((value, 'ok', frame, labels) if got == value
                    else (None, 'disagree', frame, labels))
        return None, 'unreadable', frame, labels

    def _quota_tab_stale(self, history) -> bool:
        """任何 quota_tab_intent 缺配对 quota_tab_clicked（跨 run）=> True（不再点 tab）。"""
        try:
            intents = {e.get('key') for e in history.event_observations('quota_tab_intent')}
            clicked = {e.get('key') for e in history.event_observations('quota_tab_clicked')}
            # 证据链接的对账记录只结清「联系人页转移已被两次历史全帧读数独立证实」，
            # 不是运行时额度确认，也不是邀约资格
            clicked |= {e.get('key') for e in history.event_observations('quota_tab_reconciled')}
            return any(k not in clicked for k in intents)
        except Exception:
            return True

    @node_from(from_name='学习-回复循环', status='学习旧信已处理')
    @operation_node(name='学习-查看剩余邀约', screenshot_before_round=False)
    def learn_view_remaining(self) -> OperationRoundResult:
        """旧信已处理后的只读诊断：至多一次联系人 tab 点击，之后只 fresh 读剩余邀约。

        不是邀约/资格前置检查：不推断额度重置/消耗，不碰 pending 标记，不接 strict 邀约，
        永远经 学习-结束 收尾。已在联系人页 => 零点击直接读。
        """
        if self._trust_input_blocked():
            return self._learn_stop('paused_or_stopped')
        screen = self.screenshot()
        items = self._ocr_results(screen)
        labels = [i.data for i in items]
        history = self._learn_history()
        novelty = self._learn_novelty()
        clicks = 0
        key = None
        trace_id = getattr(self, '_learn_trace_id', None)
        if trace_id is None:
            import uuid as _uuid
            trace_id = _uuid.uuid4().hex[:8]
            self._learn_trace_id = trace_id

        if self._on_contacts_positive(screen, items):
            first = screen
        else:
            cleanup = self._read_cleanup_done(screen, items)
            if cleanup is None:
                return self._learn_stop('learn_identity_unknown')
            if history.unacknowledged_intents(BEN.character_id):
                return self._learn_stop('unacknowledged_intent')
            if self._quota_tab_stale(history):
                return self._learn_stop('unacknowledged_quota_intent')
            novelty.observe('cleanup_done', 'old dm cleanup evidence', labels, frame=screen)
            key = f'{BEN.character_id}|{trace_id}'
            point = sc.TAB_CONTACT_POINT
            try:
                history.record_event_observation(
                    trace_id, 'quota_tab_intent',
                    {'point': [point.x, point.y], 'cleanup': cleanup}, key=key)
            except Exception as exc:
                log.warning(f'学习模式 quota_tab_intent 持久化失败，零输入：{exc}')
                return self._learn_stop('history_unwritable')
            if self._trust_input_blocked():
                return self._learn_stop('paused_or_stopped')
            if not self._target_click(point, wait=sc.NAV_WAIT):
                # 派发失败（暂停/停止，或控制器无授权返回 False）：意图保持未验收，不读不记不重试
                return self._learn_stop('paused_or_stopped' if self._trust_input_blocked()
                                        else 'click_not_dispatched')
            clicks = 1  # 仅「已派发」计数；是否真的切到联系人页由后面的 fresh 读数确认
            first = None

        count, reason, frame, quota_labels = self._quota_two_reads(first)
        ref = self._save_novelty_frame(frame, f'quota_{trace_id}') if frame is not None else None
        try:
            history.record_event_observation(
                trace_id, 'quota_observed',
                {'count': count, 'status': 'read' if count is not None else 'unknown',
                 'reason': reason, 'clicks': clicks, 'clicks_dispatched': clicks,
                 'remain_labels': quota_labels},
                evidence_ref=ref, key=key)
        except Exception as exc:
            log.warning(f'学习模式 quota_observed 记录失败：{exc}')
        if key is not None and count is not None:
            # 验收：只有 fresh 正向联系人页证据（两次一致读数，含 0）之后才配对 intent；
            # 读不出/没切过去 => intent 保持未验收，重启后不再点同一个 tab
            try:
                history.record_event_observation(
                    trace_id, 'quota_tab_clicked',
                    {'point': [sc.TAB_CONTACT_POINT.x, sc.TAB_CONTACT_POINT.y],
                     'count': count, 'remain_labels': quota_labels},
                    evidence_ref=ref, key=key)
            except Exception as exc:
                log.warning(f'学习模式 quota_tab_clicked 记录失败：{exc}')
        novelty.observe('contacts_quota', f'remaining invites {count}', quota_labels, frame=None)
        log.info(f'学习模式：剩余邀约观察 count={count} reason={reason} clicks={clicks}')
        return self._learn_stop('learn_quota_read' if count is not None else 'learn_quota_unknown')

    def _contacts_guard(self, frame) -> bool:
        """联系人页正向身份 + 没有待回复组（每次滚动/行输入前的守卫）。"""
        return self._on_contacts_positive(frame) and not self._pending_reply_present(frame)

    def _ensure_ben_selected(self, screen) -> tuple:
        """让联系人页选中唯一在线 Ben 行并核对右侧卡片。返回 (row|None, card_texts, 停手原因|None, 行点击数)。

        快速路径：当前帧里 Ben 行唯一、在线，且右侧卡片已经是精确 Ben（verify_invite_target）
        => 一次行输入都不发（绝不无谓重选）。否则用 _seek_target_row 扫描，行输入前再做
        fresh 联系人页守卫 + 行唯一/位置/在线复核，只点一次行，再核对卡片。
        """
        def ben_rows(frame):
            return [r for r in self._read_agent_rows(frame)
                    if any(trust_equals(r.name, a) for a in BEN.contact_names)]

        if screen is not None and self._contacts_guard(screen):
            visible = ben_rows(screen)
            if len(visible) == 1 and self._agent_row_state(visible[0]) == 'available':
                texts = self._ocr_texts(screen, sc.CARD_NAME_AREA)
                if verify_invite_target(BEN, OcrItem(visible[0].name, 0, 0), texts).ok:
                    self.current_agent = visible[0].name
                    return visible[0], texts, None, 0
        row, reason = self._seek_target_row(guard=self._contacts_guard)
        if row is None:
            return None, [], reason, 0
        if self._trust_input_blocked():
            return None, [], 'paused_or_stopped', 0
        pre = self.screenshot()
        if not self._contacts_guard(pre):
            return None, [], 'learn_identity_unknown', 0
        again = ben_rows(pre)
        if len(again) != 1 or abs(again[0].center.y - row.center.y) > 12:
            return None, [], 'target_row_moved', 0
        row = again[0]
        if self._agent_row_state(row) != 'available':
            return None, [], 'target_row_not_available', 0
        if not self._target_click(row.center, wait=sc.NAV_WAIT):
            return None, [], 'paused_or_stopped', 0
        self.current_agent = row.name
        card_texts: list = []

        def card_ok(frame) -> bool:
            if not self._contacts_guard(frame):
                return False
            nonlocal card_texts
            card_texts = self._ocr_texts(frame, sc.CARD_NAME_AREA)
            return verify_invite_target(BEN, OcrItem(row.name, 0, 0), card_texts).ok

        if not self._confirm_transition(card_ok):
            check = verify_invite_target(BEN, OcrItem(row.name, 0, 0), card_texts)
            return None, card_texts, f'card_unverified:{check.reason}', 1
        return row, card_texts, None, 1

    def _pending_record_sha(self, store) -> str | None:
        """旧 pending 记录原文（磁盘 JSON）的 sha256[:16]；没有/读不出 => None。只读。"""
        import hashlib
        import json as _json
        try:
            raw = _json.loads(Path(store.path).read_text(encoding='utf-8'))
            rec = raw['records'].get(_pending_key(BEN))
        except Exception:
            return None
        if rec is None:
            return None
        return hashlib.sha256(
            _json.dumps(rec, sort_keys=True, ensure_ascii=False).encode('utf-8')).hexdigest()[:16]

    @node_from(from_name='唤出 knock knock', status='学习联系人页')
    @operation_node(name='学习-联系人检查', screenshot_before_round=False)
    def learn_contact_inspect(self) -> OperationRoundResult:
        """起点已在联系人页：只读额度 + 只选行核对 Ben 卡片。不是邀约、不是资格检查。

        顺序：fresh 联系人页身份 -> 两次一致额度（未知/0 停）-> 复用目标扫描只滚动找唯一
        在线 Ben 别名行 -> 点那一行选卡片（唯一的行输入）-> 卡片核对 verify_invite_target
        -> 记录证据/pending 状态/字面邀约按钮 -> 以精确原因停手。永不点邀约，永不接 strict
        挑人/邀约边；pending 记录原样保留。
        """
        if self._trust_input_blocked():
            return self._learn_stop('paused_or_stopped')
        screen = self.screenshot()
        items = self._ocr_results(screen)
        history = self._learn_history()
        novelty = self._learn_novelty()
        trace_id = getattr(self, '_learn_trace_id', None)
        if trace_id is None:
            import uuid as _uuid
            trace_id = _uuid.uuid4().hex[:8]
            self._learn_trace_id = trace_id
        if self._pending_reply_present(screen):
            return self._learn_stop('pending_invite_dialogue')
        if not self._on_contacts_positive(screen, items):
            return self._learn_stop('learn_identity_unknown')
        if history.unacknowledged_intents(BEN.character_id):
            return self._learn_stop('unacknowledged_intent')

        count, reason, _frame, quota_labels = self._quota_two_reads(screen)
        ref = self._save_novelty_frame(_frame, f'contacts_{trace_id}') if _frame is not None else None
        try:
            history.record_event_observation(
                trace_id, 'quota_observed',
                {'count': count, 'status': 'read' if count is not None else 'unknown',
                 'reason': reason, 'clicks': 0, 'clicks_dispatched': 0,
                 'remain_labels': quota_labels, 'source': 'contacts_start'},
                evidence_ref=ref, key=None)
        except Exception as exc:
            log.warning(f'学习模式 quota_observed 记录失败：{exc}')
        if count is None:
            return self._learn_stop('learn_quota_unknown')
        if count == 0:
            return self._learn_stop('learn_quota_zero')

        store = self._trust_store()
        if store.load_error:
            return self._learn_stop('progress_unreadable')
        pending = store.invite_possibly_sent(BEN)

        row, card_texts, sel_reason, sel_clicks = self._ensure_ben_selected(_frame)
        if row is None:
            return self._learn_stop(sel_reason)
        contacts_guard = self._contacts_guard

        def card_ok(frame) -> bool:
            if not contacts_guard(frame):
                return False
            nonlocal card_texts
            card_texts = self._ocr_texts(frame, sc.CARD_NAME_AREA)
            return verify_invite_target(BEN, OcrItem(row.name, 0, 0), card_texts).ok

        final = self.screenshot()
        if not card_ok(final):  # 用于按钮 OCR 并落证据的这一帧自己也要过卡片核对
            return self._learn_stop('card_unverified:final_frame_changed')
        final_items = self._ocr_results(final)
        invite_hits = [i.data for i in final_items
                       if sc.INVITE_BTN_AREA.x1 <= i.center.x <= sc.INVITE_BTN_AREA.x2
                       and sc.INVITE_BTN_AREA.y1 <= i.center.y <= sc.INVITE_BTN_AREA.y2
                       and trust_equals(i.data, sc.KEYWORD_INVITE)]
        evidence_ref = self._save_novelty_frame(final, f'contact_{trace_id}')
        try:
            history.record_event_observation(
                trace_id, 'contact_inspected',
                {'quota': count, 'row': {'name': row.name, 'status': row.status,
                                         'state': self._agent_row_state(row)},
                 'card_texts': card_texts, 'invite_button_texts': invite_hits,
                 'pending_marker': bool(pending), 'clicks': sel_clicks},
                evidence_ref=evidence_ref, key=None)
        except Exception as exc:
            log.warning(f'学习模式 contact_inspected 记录失败：{exc}')
        novelty.observe('contact_inspected', 'ben row selected, card verified',
                        card_texts + invite_hits, frame=None)
        log.info(f'学习模式：联系人只读检查完成 quota={count} pending={pending} '
                 f'invite_button={invite_hits}')
        # 一次性新邀约（opt-in）：只交给专用节点，由它做同轮日程预检 + 授权 + 单次意图
        if self._invite_once_id():
            return self.round_success('新邀约预检')
        # 精确停手原因：邀约/日程状态未解决，绝不因额度>0 或按钮可点而放行
        if pending:
            return self._learn_stop('pending_invite_unreconciled')
        return self._learn_stop('appointment_status_unverified')

    @staticmethod
    def _no_uid(labels) -> list:
        """路由历史里的 OCR 文字不落任何 UID 字符串。"""
        return [t for t in (labels or []) if 'uid' not in str(t).casefold()]

    @staticmethod
    def _provenance_complete(prov) -> bool:
        """历史授权证据块必须带齐必需哈希：缺任何一个（None/空）都不算证据。"""
        if not isinstance(prov, dict):
            return False
        for key in ('invite_action_log_sha', 'probe_log_sha'):
            if not isinstance(prov.get(key), str) or not prov[key]:
                return False
        for group in ('evidence_frames', 'novelty_frames'):
            frames = prov.get(group)
            if not isinstance(frames, dict) or not frames:
                return False
            if any(not isinstance(v, str) or not v for v in frames.values()):
                return False
        rec = prov.get('post_expiry_action_record')
        return isinstance(rec, dict) and rec.get('invite_clicks') == 0 and bool(rec.get('since'))

    def _invite_once_id(self) -> str:
        """一次性新邀约授权编号（config 缺失/空 = 关）。"""
        try:
            return str(getattr(self.config, 'trust_invite_once_id', '') or '').strip()
        except Exception:
            return ''

    INVITE_ONCE_POST_READS = 6

    @node_from(from_name='学习-联系人检查', status='新邀约预检')
    @operation_node(name='学习-新邀约', screenshot_before_round=False)
    def learn_invite_once(self) -> OperationRoundResult:
        """一次性 Ben 新邀约（opt-in：config trust_invite_once_id 非空 + 同编号授权记录）。

        顺序（每步 fail-closed，任何歧义 => 精确原因停手，绝不重发）：
        授权/单次门 -> 联系人页身份 -> 切会话 tab 做同轮日程预检（必须 ABSENT 且无任何
        条目，别的标题/别的角色的在办事件也否决）-> 追加式 pending_resolution -> 切回联系人页
        两次读数 >0 -> 重选/复核精确 Ben 行+卡片（已选中则不再点行）-> 最终帧再核卡片/
        唯一 邀约 按钮/无弹窗 -> 单次意图先落盘 -> 点一次 -> 正向 Ben DM 转移才记 dispatched。
        永不改旧 pending 记录；意图在=用掉，重启/失败/改帧都不再点。
        """
        import uuid as _uuid
        once_id = self._invite_once_id()
        if not once_id:
            return self._learn_stop('invite_once_not_enabled')
        if self._trust_input_blocked():
            return self._learn_stop('paused_or_stopped')
        history = self._learn_history()
        novelty = self._learn_novelty()
        store = self._trust_store()
        if store.load_error or history.load_error is not None:
            return self._learn_stop('store_unreadable')
        trace_id = getattr(self, '_learn_trace_id', None)
        if trace_id is None:
            trace_id = _uuid.uuid4().hex[:8]
            self._learn_trace_id = trace_id

        # —— 单次/授权/未了结意图门 ——
        if history.event_observations('invite_once_intent', once_id):
            return self._learn_stop('invite_once_already_used')
        # 只有 dispatched（正向 Ben DM 转移）才是验收；invite_once_observed(unconfirmed) 不是 ack，
        # 也不能被另一个授权编号当成结清：换编号也绝不再发
        dispatched = {e.get('key') for e in history.event_observations('invite_once_dispatched')}
        if any(e.get('key') not in dispatched
               for e in history.event_observations('invite_once_intent')):
            return self._learn_stop('unacknowledged_invite_intent')
        if history.unacknowledged_intents(BEN.character_id):
            return self._learn_stop('unacknowledged_intent')
        auths = history.event_observations('invite_once_authorization', once_id)
        pending = store.invite_possibly_sent(BEN)
        pending_sha = self._pending_record_sha(store)
        if len(auths) != 1:
            return self._learn_stop('invite_once_not_authorized')
        auth = auths[0]['value'] if isinstance(auths[0].get('value'), dict) else {}
        if auth.get('scope') != 'one_new_ben_invite':
            return self._learn_stop('invite_once_not_authorized')
        # 授权记录的期望 pending key+sha 必须和实际逐项相等 —— 即使记录已消失（授权后被删/丢失）
        # 也不放行（None 只和 None 相等）
        if (auth.get('pending_key') != _pending_key(BEN)
                or auth.get('pending_record_sha') != pending_sha):
            return self._learn_stop('invite_once_pending_mismatch')
        if not self._provenance_complete(auth.get('prior_invite_provenance')):
            return self._learn_stop('invite_once_provenance_incomplete')

        screen = self.screenshot()
        if self._pending_reply_present(screen) or not self._contacts_guard(screen):
            return self._learn_stop('learn_identity_unknown')

        # —— 同轮日程预检（会话 tab）——
        if self.trust_ports.read_schedule is None:
            return self._learn_stop('schedule_port_unavailable')
        if not self._target_click(sc.TAB_CHAT_POINT, wait=sc.NAV_WAIT):
            return self._learn_stop('paused_or_stopped')
        if not self._confirm_transition(
                lambda f: self._in_knock_knock(f) and not self._on_contacts_positive(f)
                and not self._pending_reply_present(f)):
            return self._learn_stop('chat_tab_unconfirmed')
        obs = self.trust_ports.read_schedule(self.screenshot())
        if obs is None:
            return self._learn_stop('schedule_unreadable')
        state = classify_schedule(BEN, obs)
        entries = [(e.character, e.title) for e in obs.entries]
        preflight_ref = None
        try:
            preflight_frame = self.screenshot()
            preflight_ref = self._save_novelty_frame(preflight_frame, f'invite_once_pre_{trace_id}')
            history.record_event_observation(
                trace_id, 'invite_once_preflight',
                {'state': state.value, 'entries': entries,
                 'empty_confirmed': bool(obs.empty_confirmed), 'readable': bool(obs.readable)},
                evidence_ref=preflight_ref, key=once_id)
        except Exception as exc:
            log.warning(f'学习模式 invite_once_preflight 记录失败，零输入：{exc}')
            return self._learn_stop('history_unwritable')
        if state != ScheduleState.ABSENT:
            return self._learn_stop({
                ScheduleState.MATCHING: 'existing_appointment',
                ScheduleState.DIFFERENT: 'schedule_different',
            }.get(state, 'schedule_unreadable'))
        if entries:
            return self._learn_stop('schedule_entries_present')
        if self._pending_reply_present(self.screenshot()):
            return self._learn_stop('pending_invite_dialogue')

        # 追加式 pending_resolution：保留原记录原文 + 链接授权里的旧邀约出处 + 本轮证明
        resolution_id = None
        if pending:
            try:
                rec = history.record_event_observation(
                    trace_id, 'pending_resolution',
                    {'authorization_id': once_id, 'pending_key': _pending_key(BEN),
                     'pending_record_sha': pending_sha,
                     'prior_invite_provenance': auth.get('prior_invite_provenance'),
                     'current_proof': {'state': state.value, 'entries': entries,
                                       'empty_confirmed': bool(obs.empty_confirmed)},
                     'original_preserved': True},
                    evidence_ref=preflight_ref, key=once_id)
                resolution_id = rec['id']
            except Exception as exc:
                log.warning(f'学习模式 pending_resolution 记录失败，零输入：{exc}')
                return self._learn_stop('history_unwritable')

        # —— 回联系人页，两次读数 >0，重选/复核 Ben ——
        if self._trust_input_blocked():
            return self._learn_stop('paused_or_stopped')
        if not self._target_click(sc.TAB_CONTACT_POINT, wait=sc.NAV_WAIT):
            return self._learn_stop('paused_or_stopped')
        count, reason, frame, quota_labels = self._quota_two_reads(None)
        if count is None:
            return self._learn_stop('learn_quota_unknown')
        if count == 0:
            return self._learn_stop('learn_quota_zero')
        row, card_texts, sel_reason, _sel_clicks = self._ensure_ben_selected(frame)
        if row is None:
            return self._learn_stop(sel_reason)

        # —— 最终帧：卡片/额度/唯一按钮/无弹窗/无待回复 ——
        final = self.screenshot()
        final_items = self._ocr_results(final)
        if not self._contacts_guard(final):
            return self._learn_stop('learn_identity_unknown')
        final_texts = self._ocr_texts(final, sc.CARD_NAME_AREA)
        final_rows = [r for r in self._read_agent_rows(final)
                      if any(trust_equals(r.name, a) for a in BEN.contact_names)]
        if (len(final_rows) != 1 or self._agent_row_state(final_rows[0]) != 'available'
                or not verify_invite_target(BEN, OcrItem(final_rows[0].name, 0, 0), final_texts).ok):
            return self._learn_stop('card_unverified:final_frame_changed')
        final_count, _r, _l = self._quota_snapshot(final, final_items)
        if final_count is None or final_count <= 0:
            return self._learn_stop('learn_quota_unknown')
        if final_count != count:
            return self._learn_stop('quota_changed_before_invite')
        buttons = [i for i in final_items
                   if sc.INVITE_BTN_AREA.x1 <= i.center.x <= sc.INVITE_BTN_AREA.x2
                   and sc.INVITE_BTN_AREA.y1 <= i.center.y <= sc.INVITE_BTN_AREA.y2
                   and trust_equals(i.data, sc.KEYWORD_INVITE)]
        if len(buttons) != 1:
            return self._learn_stop('invite_button_not_evidenced')
        if self._is_invite_exhausted_dialog(final) or self._has_any_trust_dialog(final):
            return self._learn_stop('modal_present')
        point = buttons[0].center

        # —— 单次意图先落盘，再点一次 ——
        final_ref = self._save_novelty_frame(final, f'invite_once_final_{trace_id}')
        try:
            history.record_event_observation(
                trace_id, 'invite_once_intent',
                {'authorization_id': once_id, 'point': [int(point.x), int(point.y)],
                 'quota': final_count, 'row': row.name, 'card_texts': final_texts,
                 'pending_resolution_id': resolution_id},
                evidence_ref=final_ref, key=once_id)
        except Exception as exc:
            log.warning(f'学习模式 invite_once_intent 持久化失败，零输入：{exc}')
            return self._learn_stop('history_unwritable')
        if self._trust_input_blocked():
            return self._learn_stop('paused_or_stopped')
        if not self._target_click(point, wait=sc.INVITE_WAIT):
            return self._learn_stop('click_not_dispatched')

        # —— 正向 Ben DM 转移才算 dispatched；否则意图原样保留（=用掉）——
        outcome = None
        last = None
        for _ in range(self.INVITE_ONCE_POST_READS):
            if self._trust_input_blocked():
                outcome = ('observed', 'paused_or_stopped')
                break
            time.sleep(1.0)
            last = self.screenshot()
            items2 = self._ocr_results(last)
            if self._is_invite_exhausted_dialog(last) or self._has_any_trust_dialog(last):
                outcome = ('observed', 'dialog_after_invite')
                break
            if (self._in_knock_knock(last) and self._pending_reply_present(last)
                    and self._learn_header_is_ben(items2)):
                outcome = ('dispatched', 'ben_dm_reply_pending')
                break
        after_ref = self._save_novelty_frame(last, f'invite_once_after_{trace_id}') if last is not None else None
        labels_after = self._ocr_texts(last) if last is not None else []
        try:
            if outcome is not None and outcome[0] == 'dispatched':
                history.record_event_observation(
                    trace_id, 'invite_once_dispatched',
                    {'authorization_id': once_id, 'labels_after': self._no_uid(labels_after)},
                    evidence_ref=after_ref, key=once_id)
            else:
                history.record_event_observation(
                    trace_id, 'invite_once_observed',
                    {'authorization_id': once_id, 'status': 'unconfirmed',
                     'reason': outcome[1] if outcome else 'no_positive_transition',
                     'labels_after': self._no_uid(labels_after)},
                    evidence_ref=after_ref, key=once_id)
        except Exception as exc:
            log.warning(f'学习模式 invite_once 结果记录失败（意图已在，绝不重发）：{exc}')
        novelty.observe('invite_once', outcome[1] if outcome else 'unconfirmed', labels_after, frame=None)
        if outcome is not None and outcome[0] == 'dispatched':
            return self._learn_stop('new_invite_initiated')
        return self._learn_stop('new_invite_unconfirmed')

    # ─── 时钟模式（opt-in；trust_clock_check_enabled 关时永远不会进入） ─────

    CLOCK_BACK_SEARCH = Rect(60, 10, 210, 130)      # PlayCover 返回搜索区（见 _find_back_control）
    CLOCK_MAX_BACK_CLICKS = 2
    CLOCK_MAX_ROUNDS = 8

    def _clock_stop(self, reason: str) -> OperationRoundResult:
        """时钟模式停手出口：记原因，零输入，进 时钟-结束。"""
        self.trust_stop_reason = reason
        log.info(f'时钟模式停手：{reason}')
        return self.round_success(status='时钟停止')

    def _clock_rgb(self, screen):
        """OD 画面/模板管线是 RGB 色彩空间；本插件 screenshot() 转出 BGR。
        喂给 OD 识别前必须转回（real 帧实测：BGR 下模板/文本识别置信度崩塌）。"""
        try:
            return cv2.cvtColor(screen, cv2.COLOR_BGR2RGB)
        except Exception:
            return screen

    def _clock_area_found(self, rgb, screen_name: str, area_name: str) -> bool:
        """用 OD 自己的 find_area 判定配置区域。异常/未配置 => False（fail-closed）。"""
        try:
            from one_dragon.base.screen.screen_utils import find_area, FindAreaResultEnum
            return find_area(self.ctx, rgb, screen_name, area_name) == FindAreaResultEnum.TRUE
        except Exception:
            return False

    def _clock_area_rect(self, screen_name: str, area_name: str) -> Rect | None:
        """配置区域 rect 来自 screen_loader，绝不在代码里写死坐标。"""
        try:
            area = self.ctx.screen_loader.get_area(screen_name, area_name)
            if area is not None and area.rect is not None:
                return area.rect
        except Exception:
            pass
        return None

    def _classify_clock_screen(self, screen, items: list = None) -> str:
        """复用优先的画面分类（real 帧 2026-11-28 实测判别矩阵，全阴全阳正确）：

        SCHEDULE_VIEW：OD 绳网/按钮-停止追踪 或 按钮-追踪 区域命中
            （inter_knot.yml 既有配置；仅日程视图真，菜单/大世界/kk 全假）。
        MENU：OD 菜单/底部-绳网 区域命中（menu.yml 既有配置；仅菜单 hub 真）。
        WORLD：OD 自身识别 大世界-普通 + 大世界/星期 区域命中（normal_world.yml）。
        KNOCK_KNOCK_OPEN：knock knock 打开。其余 => UNKNOWN。
        items 参数仅为兼容签名保留，分类本身全部走 OD 区域识别。
        """
        if self._in_knock_knock(screen):
            return 'KNOCK_KNOCK_OPEN'
        rgb = self._clock_rgb(screen)
        if (self._clock_area_found(rgb, '绳网', '按钮-停止追踪')
                or self._clock_area_found(rgb, '绳网', '按钮-追踪')):
            return 'SCHEDULE_VIEW'
        if self._clock_area_found(rgb, '菜单', '底部-绳网'):
            return 'MENU'
        if self._clock_area_found(rgb, '大世界', '星期') and self._is_world_screen(rgb):
            return 'WORLD'
        return 'UNKNOWN'

    def _find_back_control(self, screen) -> Point | None:
        """正向定位返回控件中心。找不到/异常 => None（调用方零输入停手）。

        首选 OD 配置区域 画面-通用/返回（模板 menu/back，Windows 标定）。
        实测（2026-11-28，real 帧）：该 Windows 模板在 PlayCover 帧上置信度仅
        0.287 << 0.7 阈值，且配置搜索区 (82,13,150,90) 比 PlayCover 模板
        (110x83) 还小，物理上不可能匹配 —— macOS 触控 UI 的返回按钮是另一套
        素材。因此回退到 OD 自带的 menu/back_playcover 模板（OD 资产，
        email.yml 等画面已在用），搜索区按模板尺寸外扩，阈值同为 0.7。
        real 帧实测：日程视图/菜单 conf 0.82-0.83，大世界 阴性。
        点击坐标来自匹配中心，绝无固定坐标兜底。
        """
        rgb = self._clock_rgb(screen)
        try:
            from one_dragon.base.screen.screen_utils import find_template_coord_in_area
            mr = find_template_coord_in_area(self.ctx, rgb, '画面-通用', '返回')
            if mr is not None:
                return Point(int(mr.x + mr.w // 2), int(mr.y + mr.h // 2))
        except Exception:
            pass
        try:
            rect = self.CLOCK_BACK_SEARCH
            mrl = self.ctx.tm.crop_and_match_template(
                rgb, rect, 'menu', 'back_playcover',
                threshold=0.7, only_best=True)
            if mrl.max is not None:
                return Point(int(rect.x1 + mrl.max.x + mrl.max.w // 2),
                             int(rect.y1 + mrl.max.y + mrl.max.h // 2))
        except Exception:
            pass
        return None

    def _clock_hud_texts(self, screen) -> tuple:
        """HUD 区文字解析：(weekday_text, ampm_text, hud_labels, tracked_labels)。

        rect 复用 OD 配置：星期 用 大世界/星期（normal_world.yml (201,38,270,86)），
        追踪任务 用 大世界/任务追踪。AM/PM 'New Eridu' 没有任何 OD 配置区域
        （normal_world*.yml 全部 area 查过，2026-11-28）—— 唯一的 bespoke 范围，
        由配置的 星期 rect 动态推导（同 x 带、紧贴其下 70px），不写死绝对坐标。
        只按原文：weekday = 含 星期 的标签；ampm = 归一化匹配 AM/PM+New Eridu
        的标签原文。缺 => 对应 None。
        """
        weekday_rect = self._clock_area_rect('大世界', '星期')
        if weekday_rect is None:
            weekday_rect = Rect(201, 38, 270, 86)  # 配置缺失时的最后手段（与 yml 一致）
        # OD 星期 区域只框住文字左侧（实测 real 帧 星期一 文字 x 227-337，区域仅到 270，
        # 直接裁剪只读到「星」）；读文字时沿同一左上角向右下外扩，不写死绝对坐标。
        weekday_read = Rect(weekday_rect.x1, weekday_rect.y1,
                            weekday_rect.x2 + 130, weekday_rect.y2 + 20)
        hud_items = self._ocr_results(screen, weekday_read)
        hud_labels = [i.data for i in hud_items]
        weekday = next((i.data for i in hud_items if '星期' in i.data), None)
        ampm_rect = Rect(weekday_rect.x1, weekday_rect.y2,
                         weekday_rect.x2 + 130, weekday_rect.y2 + 70)
        ampm_items = self._ocr_results(screen, ampm_rect)
        hud_labels = hud_labels + [i.data for i in ampm_items]
        ampm = None
        for i in ampm_items:
            n = normalize(i.data).upper()
            if ('AM' in n or 'PM' in n) and 'NEWERIDU' in n.replace(' ', ''):
                ampm = i.data
                break
        tracked_rect = self._clock_area_rect('大世界', '任务追踪')
        tracked = self._ocr_texts(screen, tracked_rect) if tracked_rect is not None else []
        return weekday, ampm, hud_labels, tracked

    def _clock_unacknowledged_back(self) -> bool:
        """任何 hud_back_intent 缺配对 hud_back_clicked（跨 run 扫描）=> True。"""
        try:
            history = self._learn_history()
            intents = {e.get('key') for e in history.event_observations('hud_back_intent')}
            clicked = {e.get('key') for e in history.event_observations('hud_back_clicked')}
            return any(k not in clicked for k in intents)
        except Exception:
            return True  # 读不出 => fail-closed 当作有未验收意图

    @node_from(from_name='传送到录像店', status='时钟模式')
    @operation_node(name='时钟-读取', screenshot_before_round=False,
                    node_max_retry_times=12)
    def clock_read(self) -> OperationRoundResult:
        """世界时钟只读检查：每次执行至多一个动作（一次返回点击或一轮读取）。

        铁律：暂停/停止闸门在每个点击前；hud_back_intent 在点击前持久化；
        跨 run 未验收意图 => 零点击；每次执行重新分类画面，绝不假设上一击结果；
        点击后必须有界确认画面种类变成预期的下一种，否则停 back_unconfirmed；
        绝不点回复/导航箭头/停止追踪/查看日程/X/tab/列表行。
        """
        if self._trust_input_blocked():
            return self._clock_stop('paused_or_stopped')
        self._clock_rounds += 1
        if self._clock_rounds > self.CLOCK_MAX_ROUNDS:
            return self._clock_stop('clock_budget')
        screen = self.screenshot()
        items = self._ocr_results(screen)
        kind = self._classify_clock_screen(screen, items)
        labels = [i.data for i in items]
        log.info(f'时钟模式画面分类：{kind}')

        if kind == 'WORLD':
            return self._clock_read_world(screen, labels)
        if kind in ('SCHEDULE_VIEW', 'MENU'):
            return self._clock_back_step(screen, labels, kind)
        # KNOCK_KNOCK_OPEN / UNKNOWN / 其他 => 只记录，零输入停手
        self._passive_novelty('clock_unknown', f'clock screen {kind}', labels, frame=screen)
        return self._clock_stop('clock_screen_unknown')

    def _clock_read_world(self, screen, labels) -> OperationRoundResult:
        """大世界：3 次 fresh 读（>=1s 间隔，零输入）要求时钟文字稳定，记原文。"""
        reads = []
        for _ in range(3):
            if self._trust_input_blocked():
                return self._clock_stop('paused_or_stopped')
            time.sleep(1.0)
            frame = self.screenshot()
            reads.append((frame, self._clock_hud_texts(frame)))
        weekday0, ampm0, hud0, tracked0 = reads[0][1]
        stable = all(
            r[1][0] == weekday0 and r[1][1] == ampm0 for r in reads
        )
        all_hud_labels = sorted({t for r in reads for t in r[1][2]})
        if weekday0 is None or ampm0 is None or not stable:
            try:
                self._learn_history().record_event_observation(
                    self._clock_run_id, 'hud_clock_unreadable',
                    {'hud_labels': all_hud_labels})
            except Exception:
                pass
            self._passive_novelty('world_hud_unreadable', 'hud unstable or missing',
                                  all_hud_labels, frame=reads[-1][0])
            return self._clock_stop('hud_unreadable')
        frame = reads[-1][0]
        ref = self._save_novelty_frame(frame, f'hud_{self._clock_run_id}')
        try:
            self._learn_history().record_event_observation(
                self._clock_run_id, 'hud_clock',
                {'weekday_text': weekday0,
                 'ampm_text': ampm0,
                 'hud_labels': hud0,
                 'tracked_labels': tracked0,
                 'period_mapping': 'unknown',
                 'screen_kind': 'WORLD'},
                evidence_ref=ref)
        except Exception as exc:
            log.warning(f'时钟模式 hud_clock 记录失败：{exc}')
        novelty = self._learn_novelty()
        novelty.observe('world_hud', 'world hud clock read', hud0 + tracked0, frame=frame)
        log.info(f'时钟模式读取：{weekday0} / {ampm0}（period 映射未知，绝不推断）')
        return self._clock_stop('hud_clock_read')

    def _clock_back_step(self, screen, labels, kind: str) -> OperationRoundResult:
        """日程视图/菜单：正向定位返回控件，单次守护点击，确认转移。"""
        expected = {'SCHEDULE_VIEW': ('MENU', 'WORLD'), 'MENU': ('WORLD',)}[kind]
        point = self._find_back_control(screen)
        if point is None:
            self._passive_novelty('clock_back_missing', f'{kind} back not identified',
                                  labels, frame=screen)
            return self._clock_stop('back_not_identified')
        if self._clock_back_clicks >= self.CLOCK_MAX_BACK_CLICKS:
            return self._clock_stop('clock_back_budget')
        if self._clock_unacknowledged_back():
            return self._clock_stop('unacknowledged_back_intent')

        history = self._learn_history()
        n = self._clock_back_clicks + 1
        key = f'{self._clock_run_id}|{n}'
        try:
            history.record_event_observation(
                self._clock_run_id, 'hud_back_intent',
                {'from_kind': kind, 'point': [point.x, point.y]}, key=key)
        except Exception as exc:
            log.warning(f'时钟模式 hud_back_intent 持久化失败，零输入：{exc}')
            return self._clock_stop('history_unwritable')

        if self._trust_input_blocked():
            return self._clock_stop('paused_or_stopped')
        if not self._target_click(point, wait=sc.DIALOG_WAIT):
            return self._clock_stop('paused_or_stopped')
        self._clock_back_clicks = n

        # 有界 fresh 读确认画面种类变成预期的下一种；确认不到 => 停，绝不二次点击
        def _moved(frame) -> bool:
            if self._trust_input_blocked():
                return False
            try:
                items2 = self._ocr_results(frame)
                return self._classify_clock_screen(frame, items2) in expected
            except Exception:
                return False

        if not self._confirm_transition(_moved):
            return self._clock_stop('back_unconfirmed')
        try:
            after = self.screenshot()
            history.record_event_observation(
                self._clock_run_id, 'hud_back_clicked',
                {'from_kind': kind, 'to_kind': self._classify_clock_screen(
                    after, self._ocr_results(after))},
                evidence_ref=self._save_novelty_frame(after, f'back_{key}'),
                key=key)
        except Exception as exc:
            log.warning(f'时钟模式 hud_back_clicked 记录失败：{exc}')
        return self.round_retry('时钟继续', wait=1)

    @node_from(from_name='时钟-读取', status='时钟停止')
    @operation_node(name='时钟-结束', screenshot_before_round=False)
    def clock_finish(self) -> OperationRoundResult:
        """时钟模式终态：零输入（不点关闭、不点任何东西），只汇报。"""
        message = '时钟模式结束'
        if self.trust_stop_reason:
            message += f'，停手原因 {self.trust_stop_reason}'
        log.info(message)
        return self.round_success(message)

    @node_from(from_name='学习-回复循环', status='学习停止')
    @node_from(from_name='学习-回复循环', status='学习完成')
    @node_from(from_name='学习-查看日程', status='学习停止')
    @node_from(from_name='学习-查看剩余邀约', status='学习停止')
    @node_from(from_name='学习-联系人检查', status='学习停止')
    @node_from(from_name='学习-新邀约', status='学习停止')
    @node_from(from_name='学习-选时段', status='学习停止')
    @node_from(from_name='学习-加入日程', status='学习停止')
    @operation_node(name='学习-结束', screenshot_before_round=False)
    def learn_finish(self) -> OperationRoundResult:
        """学习模式终态：零输入（不点关闭、不点日程、不点邀约），只汇报。"""
        message = '学习模式结束'
        if self.trust_stop_reason:
            message += f'，停手原因 {self.trust_stop_reason}'
        log.info(message)
        return self.round_success(message)


def __debug() -> None:
    from zzz_od.context.zzz_context import ZContext

    ctx = ZContext()
    ctx.init()
    ctx.run_context.run_application(
        app_id=const.APP_ID,
        instance_idx=ctx.current_instance_idx,
        group_id=application_const.DEFAULT_GROUP_ID,
    )


if __name__ == '__main__':
    __debug()
