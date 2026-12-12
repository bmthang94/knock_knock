"""knock knock 邀约的配置。

只放真正需要玩家改的东西：一天邀约几次、邀约到好感已满时要不要继续往下翻。
坐标和等待时间不在这里 —— 那些是实机标定值，归 screen 常量文件。
"""

from one_dragon.base.operation.application.application_config import ApplicationConfig

from . import const


class KnockKnockConfig(ApplicationConfig):

    def __init__(self, instance_idx: int, group_id: str) -> None:
        ApplicationConfig.__init__(
            self,
            app_id=const.APP_ID,
            instance_idx=instance_idx,
            group_id=group_id,
        )

    @property
    def daily_invite_limit(self) -> int:
        """一天要成功邀约几个代理人。游戏上限是 3，配置只允许 1-3。"""
        value = self.get('daily_invite_limit', 3)
        try:
            limit = int(value)
        except (TypeError, ValueError):
            return 3
        return max(1, min(3, limit))

    @daily_invite_limit.setter
    def daily_invite_limit(self, new_value: int) -> None:
        self.update('daily_invite_limit', max(1, min(3, int(new_value))))

    @property
    def max_invite_attempts(self) -> int:
        """一轮最多尝试邀约几个代理人（点几次「邀约」）。

        为什么需要这个上限：一天只能成功邀约 3 次，但如果角色信赖全满、或者
        卡着升阶任务，那些人是**点不动**的 —— 脚本会一路往下把所有代理人都点
        一遍。用这个数收手，默认 5 次（比 3 次多两次余量，能跨过一两个点不动的）。

        和 daily_invite_limit 的区别：那个是"成功几次就停"，这个是"尝试几次就停"。
        """
        value = self.get('max_invite_attempts', 5)
        try:
            count = int(value)
        except (TypeError, ValueError):
            return 5
        return max(1, min(30, count))

    @max_invite_attempts.setter
    def max_invite_attempts(self, new_value: int) -> None:
        self.update('max_invite_attempts',
                    max(1, min(30, int(new_value))))

    @property
    def continue_after_trust_full(self) -> bool:
        """信赖等阶已满时，要不要继续发起邀约。

        **两种"点不动"要区分开**：
        - 这个开关关着（默认）：点「取消」，换下一个代理人。适合信赖已满就不想
          再浪费次数的情况。
        - 这个开关开着：点「确认」继续邀约。信赖满级只是拿不到更多信赖值，
          邀约本身还能正常完成 —— 想刷聊天内容/凑次数的人会开这个。
        """
        return bool(self.get('continue_after_trust_full', False))

    @continue_after_trust_full.setter
    def continue_after_trust_full(self, new_value: bool) -> None:
        self.update('continue_after_trust_full', bool(new_value))

    @property
    def ben_trust_enabled(self) -> bool:
        """Ben 信赖赴约模式（实验性，opt-in，默认关）。

        开启后从玩家打开的日程接手。日程缺失、不同或无法核对时停手。
        关闭时走普通多角色邀约流程。
        """
        return bool(self.get('ben_trust_enabled', False))

    @ben_trust_enabled.setter
    def ben_trust_enabled(self, new_value: bool) -> None:
        self.update('ben_trust_enabled', bool(new_value))

    @property
    def trust_learn_enabled(self) -> bool:
        """学习模式（实验性，opt-in，默认关）：被动记录新奇画面 + 在 Ben 的待回复
        DM 里按路线历史学习和试选剧情回复。绝不邀约、绝不赴约、绝不点日程。
        关着（默认）= 完全不进学习节点，动作序列与之前一字不差。优先级高于
        ben_trust_enabled。"""
        return bool(self.get('trust_learn_enabled', False))

    @trust_learn_enabled.setter
    def trust_learn_enabled(self, new_value: bool) -> None:
        self.update('trust_learn_enabled', bool(new_value))

    @property
    def trust_clock_check_enabled(self) -> bool:
        """世界时钟只读检查（实验性，opt-in，默认关）：从当前画面只走正向识别的
        返回控件回到大世界，读 HUD 星期/AM-PM 原文，绝不传送、绝不进 knock knock、
        绝不点除返回外的任何东西。关着（默认）= 动作序列与之前一字不差。
        优先级高于 trust_learn_enabled / ben_trust_enabled。"""
        return bool(self.get('trust_clock_check_enabled', False))

    @trust_clock_check_enabled.setter
    def trust_clock_check_enabled(self, new_value: bool) -> None:
        self.update('trust_clock_check_enabled', bool(new_value))

    @property
    def trust_invite_once_id(self) -> str:
        """一次性新邀约授权编号（实验性，opt-in，默认空 = 关）。非空时，学习模式在联系人页
        检查通过后才会尝试至多一次 Ben 新邀约：必须有同编号的授权记录、同轮日程预检和
        邀约意图单次落盘；编号用过一次（无论结果）就永不再发。只读配置文件，不进设置页。"""
        return str(self.get('trust_invite_once_id', '') or '').strip()

    @trust_invite_once_id.setter
    def trust_invite_once_id(self, new_value: str) -> None:
        self.update('trust_invite_once_id', str(new_value or '').strip())

    @property
    def ben_trust_period(self) -> str:
        """目标模式下邀约 Ben 选的时段。存了不合法的值时返回 ''（= 无效配置，停手）。"""
        from .trust.profiles import BEN

        value = str(self.get('ben_trust_period', '上午'))
        return value if value in BEN.periods else ''

    @ben_trust_period.setter
    def ben_trust_period(self, new_value: str) -> None:
        self.update('ben_trust_period', str(new_value))

    @property
    def quest_runner_enabled(self) -> bool:
        """同行任务模式（实验性，opt-in，默认关）：开启后只跑同行任务，
        需要玩家先有可邀约的待办卡片。此开关会显示在设置页。"""
        return bool(self.get('quest_runner_enabled', False))

    @quest_runner_enabled.setter
    def quest_runner_enabled(self, new_value: bool) -> None:
        self.update('quest_runner_enabled', bool(new_value))

    @property
    def quest_character_ids(self) -> list[str]:
        """同行角色过滤（只在配置文件里改，不进设置页）。空列表 = 全部随包档案。"""
        from .quest.chain import parse_character_ids

        return list(parse_character_ids(self.get('quest_character_ids', [])))

    @quest_character_ids.setter
    def quest_character_ids(self, new_value: list[str] | tuple[str, ...] | str) -> None:
        from .quest.chain import parse_character_ids

        self.update('quest_character_ids', list(parse_character_ids(new_value)))

    @property
    def max_quests_per_run(self) -> int:
        """一轮最多跑几个同行任务（只在配置文件里改，不进设置页），范围 1-3。"""
        from .quest.chain import parse_max_quests

        return parse_max_quests(self.get('max_quests_per_run', 3))

    @max_quests_per_run.setter
    def max_quests_per_run(self, new_value: int) -> None:
        from .quest.chain import parse_max_quests

        self.update('max_quests_per_run', parse_max_quests(new_value))

    @property
    def quest_auto_message_tab(self) -> bool:
        """Switch from contacts to messages when enabled in the config file."""
        return bool(self.get('quest_auto_message_tab', True))

    @quest_auto_message_tab.setter
    def quest_auto_message_tab(self, new_value: bool) -> None:
        self.update('quest_auto_message_tab', bool(new_value))

    @property
    def quest_allow_imported(self) -> bool:
        """是否允许导入档案（只在配置文件里改，不进设置页；默认关，v1 尚未接导入器）。"""
        return bool(self.get('quest_allow_imported', False))

    @quest_allow_imported.setter
    def quest_allow_imported(self, new_value: bool) -> None:
        self.update('quest_allow_imported', bool(new_value))

    @property
    def quest_dry_run(self) -> bool:
        """同行 dry-run（只在配置文件里改，不进设置页）：只读一帧并报告门禁，绝不输入。"""
        return bool(self.get('quest_dry_run', False))

    @quest_dry_run.setter
    def quest_dry_run(self, new_value: bool) -> None:
        self.update('quest_dry_run', bool(new_value))

    @property
    def trust_task_enabled(self) -> bool:
        """是否启用 Trust 日程任务执行器；只读配置文件，无界面卡片。"""
        return bool(self.get('trust_task_enabled', False))

    @trust_task_enabled.setter
    def trust_task_enabled(self, new_value: bool) -> None:
        self.update('trust_task_enabled', bool(new_value))

    @property
    def quest_perception_probe(self) -> bool:
        """同行感知探针（只在配置文件里改，不进设置页）：只截屏/测量最多 5 分钟，绝不输入。"""
        return bool(self.get('quest_perception_probe', False))

    @quest_perception_probe.setter
    def quest_perception_probe(self, new_value: bool) -> None:
        self.update('quest_perception_probe', bool(new_value))

    @property
    def nav_route_dots(self) -> bool:
        """导航使用紫色路线点前瞻（只在配置文件里改，默认关）。"""
        return bool(self.get('nav_route_dots', False))

    @nav_route_dots.setter
    def nav_route_dots(self, new_value: bool) -> None:
        self.update('nav_route_dots', bool(new_value))

    @property
    def nav_blocked_memory(self) -> bool:
        """导航使用被挡方向记忆（只在配置文件里改，默认关）。"""
        return bool(self.get('nav_blocked_memory', False))

    @nav_blocked_memory.setter
    def nav_blocked_memory(self, new_value: bool) -> None:
        self.update('nav_blocked_memory', bool(new_value))

    @property
    def nav_camera_face(self) -> bool:
        """导航远距离先转镜头面向目标（只在配置文件里改，默认关）。"""
        return bool(self.get('nav_camera_face', False))

    @nav_camera_face.setter
    def nav_camera_face(self, new_value: bool) -> None:
        self.update('nav_camera_face', bool(new_value))

    @property
    def nav_camera_bearing(self) -> bool:
        """Allow camera turns based on minimap bearing when explicitly enabled."""
        return bool(self.get('nav_camera_bearing', False))

    @nav_camera_bearing.setter
    def nav_camera_bearing(self, new_value: bool) -> None:
        self.update('nav_camera_bearing', bool(new_value))

    @property
    def nav_face_before_interact(self) -> bool:
        """交互前显式面向目标（只在配置文件里改，默认开）。"""
        return bool(self.get('nav_face_before_interact', True))

    @nav_face_before_interact.setter
    def nav_face_before_interact(self, new_value: bool) -> None:
        self.update('nav_face_before_interact', bool(new_value))
