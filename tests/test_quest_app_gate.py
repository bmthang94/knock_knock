"""Phase 8 端口适配器/门禁/配置测试：全部合成，不触真游戏。"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent))

from quest_harness import frame, ocr, text_ocr, synth_advance_frame  # noqa: E402
from knock_knock_mac.quest.adapter import make_quest_ports  # noqa: E402
from knock_knock_mac.quest.chain import read_settings, settings_conflict, QuestSettings  # noqa: E402
from knock_knock_mac.quest.errors import ReasonCode  # noqa: E402
from knock_knock_mac.quest.guard import ClickExpectation, deny_click, gated_click  # noqa: E402
from knock_knock_mac.quest.observer import build_observation  # noqa: E402
from knock_knock_mac.quest.runlog import mask_uid, save_masked_frame  # noqa: E402
from knock_knock_mac.quest.screens import QuestScreen, classify  # noqa: E402

OD_ROOT = Path(os.environ.get('OD_ROOT', '/Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac'))
OD_SRC = OD_ROOT / 'src'
if str(OD_SRC) not in sys.path:
    sys.path.insert(0, str(OD_SRC))


class P:
    def __init__(self, x: int, y: int) -> None:
        self.x = x
        self.y = y

    def __iter__(self):
        yield self.x
        yield self.y


def make_point(x: int, y: int) -> P:
    return P(x, y)


class FakeController:
    """记录所有被调用的输入方法；key_tap/btn_tap 也显式存在以便检测误用。"""

    def __init__(self, click_ok: bool = True) -> None:
        self.click_ok = click_ok
        self.calls: list[tuple[str, tuple]] = []

    def click(self, point: P, pc_alt: bool = False, press_time: float | None = None) -> bool:
        if press_time is None:
            self.calls.append(('click', (point.x, point.y, pc_alt)))
        else:
            self.calls.append(('click', (point.x, point.y, pc_alt, press_time)))
        return self.click_ok

    def touch_drag_hold(self, start: P, end: P, move_time: float, hold_time: float) -> bool:
        self.calls.append(('touch_drag_hold', ((start.x, start.y), (end.x, end.y), move_time, hold_time)))
        return True

    def key_tap(self, key: str) -> None:
        self.calls.append(('key_tap', (key,)))

    def btn_tap(self, key: str) -> None:
        self.calls.append(('btn_tap', (key,)))


def ports_for(controller: FakeController, frame_obj, ocr_obj, stopped: bool = False):
    sleeps: list[float] = []
    ports = make_quest_ports(
        screenshot=lambda: frame_obj,
        ocr=lambda f, rect=None: ocr_obj,
        controller=controller,
        is_stopped=lambda: stopped,
        sleep=sleeps.append,
        now=lambda: 0.0,
        make_point=make_point,
        pc_alt_for=lambda x, y: abs(x - 1425) <= 40 and abs(y - 892) <= 40,
    )
    return ports, sleeps


# ---------------------------------------------------------------- adapter click/joystick


def test_adapter_click_point_pc_alt_wait_and_stop() -> None:
    controller = FakeController()
    ports, sleeps = ports_for(controller, np.zeros((1080, 1920, 3), dtype=np.uint8), {'ocr_texts': []})
    assert ports.click(1425, 892, 0.25)
    assert controller.calls == [('click', (1425, 892, True))]
    assert sleeps == [0.25]
    controller.calls.clear()
    assert ports.click(100, 100, 0.0)
    assert controller.calls == [('click', (100, 100, False))]

    stopped_ports, _ = ports_for(controller, None, {'ocr_texts': []}, stopped=True)
    controller.calls.clear()
    assert stopped_ports.click(100, 100) is False
    assert controller.calls == []


def test_adapter_click_controller_false_is_false() -> None:
    controller = FakeController(click_ok=False)
    ports, _ = ports_for(controller, None, {'ocr_texts': []})
    assert ports.click(100, 100) is False
    assert len(controller.calls) == 1


def test_adapter_joystick_world_companion_uses_touch_drag_hold() -> None:
    controller = FakeController()
    ports, _ = ports_for(controller, frame('L05_world_hud_accompany_label_arrows.png'), ocr('lucia/trans01.json'))
    assert ports.joystick(461.2, 779.8, 0.1, 0.9) is True
    assert controller.calls == [
        ('touch_drag_hold', ((381, 779), (461, 780), 0.1, 0.9)),
    ]


@pytest.mark.parametrize(
    'frame_name,ocr_rel',
    [
        ('L01_world_normal_before_open.png', 'lucia/start.json'),
        ('L06_choice_single_option_a.png', 'lucia/dlg03.json'),
    ],
)
def test_adapter_joystick_wrong_screen_sends_nothing(frame_name: str, ocr_rel: str) -> None:
    controller = FakeController()
    ports, _ = ports_for(controller, frame(frame_name), ocr(ocr_rel))
    assert ports.joystick(461, 779, 0.1, 0.9) is False
    assert controller.calls == []


def test_adapter_never_calls_key_or_button() -> None:
    controller = FakeController()
    ports, _ = ports_for(controller, frame('L05_world_hud_accompany_label_arrows.png'), ocr('lucia/trans01.json'))
    ports.click(100, 100)
    ports.joystick(461, 779, 0.1, 0.9)
    assert controller.calls
    assert {call[0] for call in controller.calls} <= {'click', 'touch_drag_hold'}


# ---------------------------------------------------------------- deny/gated qua adapter


def _black():
    return np.zeros((1080, 1920, 3), dtype=np.uint8)


def _assert_gated_denies(ocr_obj, expect_screen: QuestScreen, names: tuple[str, ...] = ()) -> None:
    controller = FakeController()
    ports, _ = ports_for(controller, _black(), ocr_obj)
    code = gated_click(ports, ClickExpectation(expect_screen, None, names), 1000, 500)
    assert code is not None
    assert controller.calls == []


@pytest.mark.parametrize(
    'texts',
    [
        ('消耗1次数',),
        ('¥ 68',),
        ('充值中心',),
        ('支付订单',),
        ('商城',),
        ('战斗结算',),
        ('小游戏',),
        ('',),
    ],
)
def test_group_d_or_unknown_never_reaches_controller(texts: tuple[str, ...]) -> None:
    items = [(text, 900, 450, 300, 50) for text in texts if text]
    _assert_gated_denies(text_ocr(items), QuestScreen.UNKNOWN)


def test_invite_and_exit_name_mismatch_never_reaches_controller() -> None:
    invite = text_ocr([('是否向陌生人发出邀约同行？', 850, 450, 500, 50)])
    _assert_gated_denies(invite, QuestScreen.INVITE_CONFIRM, ('卢西娅·艾洛温',))
    exit_box = text_ocr([('是否结束与陌生人的同行邀约？', 850, 450, 500, 50)])
    _assert_gated_denies(exit_box, QuestScreen.EXIT_CONFIRM, ('卢西娅·艾洛温',))


def test_dialogue_bottom_count_text_is_not_consume_evidence() -> None:
    """次数 出现在底部对白区不算消费证据；同一画面本身不被 deny_click 拦。"""
    obs = build_observation(
        synth_advance_frame('gate-dialogue'),
        text_ocr([('这一次数不算消耗', 600, 860, 500, 40)]),
    )
    assert deny_click(obs, ClickExpectation(QuestScreen.DIALOGUE, None, ())) is None


# ---------------------------------------------------------------- config/settings


def _yaml_config(tmp_path: Path):
    from one_dragon.base.config.yaml_operator import YamlOperator

    from knock_knock_mac.config import KnockKnockConfig

    config = KnockKnockConfig.__new__(KnockKnockConfig)
    YamlOperator.__init__(config, file_path=str(tmp_path / 'knock_knock_mac.yml'))
    return config


def test_quest_config_defaults_and_roundtrip(tmp_path: Path) -> None:
    config = _yaml_config(tmp_path)
    assert config.quest_runner_enabled is False
    assert config.quest_character_ids == []
    assert config.max_quests_per_run == 3
    assert config.quest_allow_imported is False
    assert config.quest_dry_run is False
    assert config.quest_perception_probe is False

    config.quest_runner_enabled = True
    config.quest_character_ids = ['lucia', ' nangong ', '']
    config.max_quests_per_run = 99
    config.quest_allow_imported = True
    config.quest_dry_run = True
    config.quest_perception_probe = True
    config2 = _yaml_config(tmp_path)
    assert config2.quest_runner_enabled is True
    assert config2.quest_character_ids == ['lucia', 'nangong']
    assert config2.max_quests_per_run == 3
    assert config2.quest_allow_imported is True
    assert config2.quest_dry_run is True
    assert config2.quest_perception_probe is True


def test_read_settings_missing_attrs_and_clamp() -> None:
    class Empty:
        pass

    assert read_settings(Empty()) == QuestSettings()

    class Cfg:
        quest_runner_enabled = True
        quest_character_ids = 'lucia, nangong'
        max_quests_per_run = 0
        quest_allow_imported = True

    settings = read_settings(Cfg())
    assert settings.enabled is True
    assert settings.character_ids == ('lucia', 'nangong')
    assert settings.max_quests_per_run == 1
    assert settings.allow_imported is True


def test_camera_bearing_setting_roundtrips_and_defaults_off(tmp_path: Path) -> None:
    config = _yaml_config(tmp_path)
    assert read_settings(config).nav_camera_bearing is False
    config.nav_camera_bearing = True
    assert read_settings(_yaml_config(tmp_path)).nav_camera_bearing is True


def test_settings_conflict_matrix() -> None:
    base = QuestSettings(enabled=True)
    assert not settings_conflict(base, ben=False, learn=False, clock=False)
    for kwargs in ({'ben': True}, {'learn': True}, {'clock': True}):
        merged = {'ben': False, 'learn': False, 'clock': False, **kwargs}
        assert settings_conflict(base, **merged)
    both = QuestSettings(enabled=True, dry_run=True, perception_probe=True)
    assert settings_conflict(both, ben=False, learn=False, clock=False)
    disabled = QuestSettings(enabled=False, dry_run=True, perception_probe=True)
    assert not settings_conflict(disabled, ben=True, learn=True, clock=True)


# ---------------------------------------------------------------- UID mask


def test_mask_uid_exact_region_and_save(tmp_path: Path) -> None:
    img = np.full((1080, 1920, 3), 255, dtype=np.uint8)
    masked = mask_uid(img)
    assert int(masked[1010, 1380, 0]) == 0
    assert int(masked[1079, 1919, 0]) == 0
    assert int(masked[1009, 1380, 0]) == 255
    assert int(masked[1010, 1379, 0]) == 255
    assert int(img[1010, 1380, 0]) == 255  # 不改原图
    out = tmp_path / 'masked.png'
    assert save_masked_frame(img, out)
    assert out.exists()


# ---------------------------------------------------------------- joystick_screens 选项


def ports_with_screens(controller: FakeController, frame_obj, ocr_obj, screens):
    return make_quest_ports(
        screenshot=lambda: frame_obj,
        ocr=lambda f, rect=None: ocr_obj,
        controller=controller,
        is_stopped=lambda: False,
        sleep=lambda s: None,
        now=lambda: 0.0,
        make_point=make_point,
        joystick_screens=screens,
    )


def test_joystick_default_rejects_plain_world() -> None:
    """默认行为不变：普通大世界（无同行 HUD）不发摇杆。"""
    controller = FakeController()
    ports, _ = ports_for(controller, frame('L01_world_normal_before_open.png'), ocr('lucia/start.json'))
    assert ports.joystick(461, 779, 0.1, 0.9) is False
    assert controller.calls == []


def test_joystick_plain_world_allowed_accepts_plain_rejects_companion() -> None:
    plain_frame = frame('L01_world_normal_before_open.png')
    plain_ocr = ocr('lucia/start.json')
    controller = FakeController()
    ports = ports_with_screens(controller, plain_frame, plain_ocr, (QuestScreen.WORLD_PLAIN,))
    assert ports.joystick(461.2, 779.8, 0.1, 0.9) is True
    assert controller.calls == [
        ('touch_drag_hold', ((381, 779), (461, 780), 0.1, 0.9)),
    ]

    controller = FakeController()
    ports = ports_with_screens(
        controller, frame('L05_world_hud_accompany_label_arrows.png'), ocr('lucia/trans01.json'),
        (QuestScreen.WORLD_PLAIN,),
    )
    assert ports.joystick(461, 779, 0.1, 0.9) is False
    assert controller.calls == []


@pytest.mark.parametrize(
    'frame_name,ocr_rel',
    [
        ('L06_choice_single_option_a.png', 'lucia/dlg03.json'),
        (None, None),
    ],
)
def test_joystick_plain_world_allowed_still_rejects_dialogue_and_unknown(frame_name, ocr_rel) -> None:
    frame_obj = frame(frame_name) if frame_name else np.zeros((1080, 1920, 3), dtype=np.uint8)
    ocr_obj = ocr(ocr_rel) if ocr_rel else {'ocr_texts': []}
    controller = FakeController()
    ports = ports_with_screens(controller, frame_obj, ocr_obj, (QuestScreen.WORLD_PLAIN,))
    assert ports.joystick(461, 779, 0.1, 0.9) is False
    assert controller.calls == []


def test_joystick_rejects_missing_frame_even_with_world_ocr() -> None:
    controller = FakeController()
    ports = ports_with_screens(controller, None, ocr('lucia/start.json'), (QuestScreen.WORLD_PLAIN,))
    assert ports.joystick(461, 779, 0.1, 0.9) is False
    assert controller.calls == []


# ---------------------------------------------------------------- hold port / gated hold


def test_adapter_hold_calls_controller_click_with_press_time() -> None:
    controller = FakeController()
    ports, _ = ports_for(controller, frame('L05_world_hud_accompany_label_arrows.png'), ocr('lucia/trans01.json'))
    assert ports.hold is not None
    assert ports.hold(1746, 77, 1.5) is True
    assert controller.calls == [('click', (1746, 77, False, 1.5))]


def test_adapter_hold_clamps_seconds() -> None:
    controller = FakeController()
    ports, _ = ports_for(controller, frame('L05_world_hud_accompany_label_arrows.png'), ocr('lucia/trans01.json'))
    assert ports.hold is not None
    ports.hold(100, 100, 99.0)
    assert controller.calls[-1][1][3] == 3.0
    ports.hold(100, 100, 0.01)
    assert controller.calls[-1][1][3] == 0.2


def test_adapter_hold_stopped_sends_nothing() -> None:
    controller = FakeController()
    ports, _ = ports_for(controller, None, {'ocr_texts': []}, stopped=True)
    assert ports.hold is not None
    assert ports.hold(100, 100, 1.0) is False
    assert controller.calls == []


def test_gated_hold_rejected_on_wrong_screen() -> None:
    controller = FakeController()
    ports, _ = ports_for(controller, _black(), text_ocr([('随便', 900, 500, 100, 40)]))
    code = gated_click(ports, ClickExpectation(QuestScreen.DIALOGUE, None, ()), 100, 100, hold_s=1.0)
    assert code is not None
    assert controller.calls == []


def test_gated_hold_accepted_on_expected_screen() -> None:
    controller = FakeController()
    ports, _ = ports_for(controller, frame('L06_choice_single_option_a.png'), ocr('lucia/dlg03.json'))
    screen, _ = classify(build_observation(frame('L06_choice_single_option_a.png'), ocr('lucia/dlg03.json')))
    code = gated_click(ports, ClickExpectation(screen, None, ()), 1746, 77, hold_s=1.5)
    assert code is None
    assert controller.calls == [('click', (1746, 77, False, 1.5))]


def test_gated_hold_missing_port_fails_closed() -> None:
    controller = FakeController()
    ports = make_quest_ports(
        screenshot=lambda: frame('L05_world_hud_accompany_label_arrows.png'),
        ocr=lambda f, rect=None: ocr('lucia/trans01.json'),
        controller=controller,
        is_stopped=lambda: False,
        make_point=make_point,
    )
    object.__setattr__(ports, 'hold', None)
    screen, _ = classify(build_observation(frame('L05_world_hud_accompany_label_arrows.png'), ocr('lucia/trans01.json')))
    code = gated_click(ports, ClickExpectation(screen, None, ()), 100, 100, hold_s=1.0)
    assert code is ReasonCode.INPUT_FAILED
    assert controller.calls == []
