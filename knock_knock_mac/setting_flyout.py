"""knock knock 邀约的设置弹窗。

只有两项，用 FLYOUT（轻量弹窗）就够：
- 一天尝试邀约几次（不是成功几次，见配置项说明）
- 信赖满级后要不要继续邀约
"""

from __future__ import annotations

from PySide6.QtWidgets import QVBoxLayout

from one_dragon_qt.utils.config_utils import get_prop_adapter
from one_dragon_qt.widgets.app_setting.app_setting_flyout import AppSettingFlyout
from one_dragon_qt.widgets.setting_card.spin_box_setting_card import (
    SpinBoxSettingCard,
)
from one_dragon_qt.widgets.setting_card.combo_box_setting_card import (
    ComboBoxSettingCard,
)
from one_dragon_qt.widgets.setting_card.switch_setting_card import (
    SwitchSettingCard,
)

from . import const
from .config import KnockKnockConfig


class KnockKnockSettingFlyout(AppSettingFlyout):
    """knock knock 邀约的设置弹窗。"""

    def _setup_ui(self, layout: QVBoxLayout) -> None:
        self.attempts_opt = SpinBoxSettingCard(
            icon='', title='尝试邀约次数',
            content='一天最多点几次「邀约」。成功上限仍是 3 次；'
                    '这个数比 3 大是为了跨过信赖全满、卡升阶任务那些点不动的人',
            minimum=1, maximum=30,
            margins=self.card_margins,
        )
        layout.addWidget(self.attempts_opt)

        self.continue_opt = SwitchSettingCard(
            icon='', title='达到信赖后继续骚扰代理人',
            content='开着：信赖满级弹窗点「确认」，继续邀约（拿不到更多信赖值，'
                    '但邀约流程能走完）；关着：点「取消」，换下一个',
            margins=self.card_margins,
        )
        layout.addWidget(self.continue_opt)

        self.ben_trust_opt = SwitchSettingCard(
            icon='', title='实验性：Ben 信赖赴约模式',
            content='在「绳网 / 日程」选中本的当前约会后启动。'
                    '日程不符、缺失或读不清时停手。实验性功能，默认关闭。',
            margins=self.card_margins,
        )
        layout.addWidget(self.ben_trust_opt)

        from one_dragon.base.config.config_item import ConfigItem

        from .trust.profiles import BEN
        self.ben_period_opt = ComboBoxSettingCard(
            icon='', title='Ben 邀约时段',
            content='用于已启用的邀约流程（上午/下午/夜晚）；赴约接手以当前日程为准。',
            options_list=[ConfigItem(label=p, value=p) for p in BEN.periods],
            margins=self.card_margins,
        )
        layout.addWidget(self.ben_period_opt)

        self.quest_content = (
            '实验性；开启=只跑同行任务，需要玩家先有待办卡片；默认关'
        )
        self.quest_opt = SwitchSettingCard(
            icon='', title='实验性：同行任务模式',
            content=self.quest_content,
            margins=self.card_margins,
        )
        layout.addWidget(self.quest_opt)

    def init_config(self) -> None:
        config: KnockKnockConfig = self.ctx.run_context.get_config(
            app_id=const.APP_ID,
            instance_idx=self.ctx.current_instance_idx,
            group_id=self.group_id,
        )
        self.attempts_opt.init_with_adapter(
            get_prop_adapter(config, 'max_invite_attempts'),
        )
        self.continue_opt.init_with_adapter(
            get_prop_adapter(config, 'continue_after_trust_full'),
        )
        self.ben_trust_opt.init_with_adapter(
            get_prop_adapter(config, 'ben_trust_enabled'),
        )
        self.ben_period_opt.init_with_adapter(
            get_prop_adapter(config, 'ben_trust_period'),
        )
        self.quest_opt.init_with_adapter(
            get_prop_adapter(config, 'quest_runner_enabled'),
        )
        if bool(getattr(config, 'quest_allow_imported', False)):
            self.quest_opt.setContent(
                self.quest_content + ' ⚠ 配置文件已允许导入档案（quest_allow_imported），仅限你审核过的 JSON'
            )
