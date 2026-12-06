"""信赖邀约 encounter 流程测试：合成帧 + 真 OCR + FixtureController 驱动。

**所有帧都是 SYNTHETIC**：用 PIL 把文字渲染到 1920x1080 白底图上，跑真 OCR
（ppocrv6）。它们只证明 OCR 能读出测试里渲染的字、决策-执行-确认闭环正确；
不证明 PlayCover 实拍、传送或触控命中（见 docs/gameplay/knock-knock.md）。

所有区域坐标都是 SYNTHETIC 测试几何，**不是** PlayCover 实机区域；
OD 的 Windows 回复区几何在本机未验证，观察层也没有任何默认区域。
"""
from __future__ import annotations

import dataclasses
import os
import sys
from pathlib import Path

import pytest

OD_ROOT = Path(os.environ.get('OD_ROOT', '/Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac'))
OD_SRC = OD_ROOT / 'src'
OD_TEST = OD_ROOT / 'zzz-od-test'
CHECKOUT_ROOT = Path(__file__).parent.parent.resolve()

for p in (str(OD_SRC), str(OD_TEST)):
    if p not in sys.path:
        sys.path.insert(0, p)

MISSING_PREREQ = 'missing_prereq'


def _prereq_missing() -> str | None:
    """缺前置时返回原因，否则 None。"""
    if not OD_SRC.is_dir():
        return f'{MISSING_PREREQ}: OD src 不存在 {OD_SRC}'
    if not (OD_TEST / 'test' / 'harness' / 'fixture_controller.py').exists():
        return f'{MISSING_PREREQ}: zzz-od-test harness 不存在'
    if not (OD_ROOT / 'assets' / 'models' / 'onnx_ocr' / 'ppocrv6' / 'rec.onnx').exists():
        return f'{MISSING_PREREQ}: ppocrv6 OCR 模型不存在'
    try:
        import cv2  # noqa: F401
        import PIL.ImageFont  # noqa: F401
    except ImportError as e:
        return f'{MISSING_PREREQ}: {e}'
    return None


_PREREQ = _prereq_missing()
if _PREREQ is not None:
    pytest.skip(_PREREQ, allow_module_level=True)

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from knock_knock_mac.trust.decisions import ScreenEvidence, ScreenKind
from knock_knock_mac.trust.encounter_runner import EncounterRunner
from knock_knock_mac.trust.ocr_observer import EncounterRegions, observe_encounter
from knock_knock_mac.trust.profiles import ANTON, BEN, Source, Step
from knock_knock_mac.trust.progress import ProgressStore, appointment_key

from test.conftest import TestContext
from test.harness.fixture_controller import FixtureController

# ─── SYNTHETIC 测试专用文字/区域/档案：全是测试编造的，不代表真实游戏 ────
# SYNTHETIC 结束锚点：真实 Ben 结束证据 unknown。
SYNTHETIC_TERMINAL = '测试用结束锚点'
# SYNTHETIC prompt 锚点 / 中性答案：真实 Ben 的中性步骤无任何证据文字。
SYNTHETIC_P2 = '测试第二步提示'
SYNTHETIC_P4 = '测试第四步提示'
SYNTHETIC_NEUTRAL_Q4 = '测试第四步答案'

# SYNTHETIC 区域几何：仅匹配下面渲染函数摆放文字的位置，不是实机区域
OPTIONS_REGION = (1420, 552, 1918, 804)
DIALOGUE_REGION = (100, 850, 1100, 1000)
TERMINAL_REGION = ((600, 400, 1320, 600),)
REGIONS = EncounterRegions(options=OPTIONS_REGION, dialogue=DIALOGUE_REGION, terminal=TERMINAL_REGION)

# SYNTHETIC Ben：q4 中性步给了 prompt 锚点和允许答案，结束锚点也是测试文字。
# 真实 BEN 档案做不到这些（证据缺失），所以端到端 happy path 只能用合成档案。
BEN_SYN = dataclasses.replace(
    BEN,
    steps=(
        Step('q1', (), Source.UNKNOWN),
        Step('q2', (), Source.UNKNOWN, prompt_anchors=(SYNTHETIC_P2,)),
        Step('freedom_blues', ('自由蓝调',), Source.GUIDE, required=True),
        Step('q4', (SYNTHETIC_NEUTRAL_Q4,), Source.GUIDE, prompt_anchors=(SYNTHETIC_P4,)),
    ),
    terminal_anchors=(SYNTHETIC_TERMINAL,),
    terminal_source=Source.GUIDE,
)
ANTON_T = dataclasses.replace(
    ANTON, terminal_anchors=(SYNTHETIC_TERMINAL,), terminal_source=Source.GUIDE,
)

# 实测（SYNTHETIC 帧）：ヒラギノ角ゴシック 44/56px 渲染的文字会被 OCR 吃掉每行最后一字
# （'自由蓝调'→'自由」'）；ppocrv6 自带的 simfang.ttf 44px 黑字白底全部读对，故优先用它。
FONT_CANDIDATES = [
    str(OD_ROOT / 'assets' / 'models' / 'onnx_ocr' / 'ppocrv6' / 'simfang.ttf'),
    '/System/Library/Fonts/ヒラギノ角ゴシック W3.ttc',
    '/System/Library/Fonts/Hiragino Sans GB.ttc',
]


def _load_font(size: int) -> ImageFont.FreeTypeFont:
    for path in FONT_CANDIDATES:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    pytest.skip(f'{MISSING_PREREQ}: 没有可用的 CJK 字体')
    raise AssertionError('unreachable')


def render_synthetic_frame(
    option_lines: tuple[str, ...] = (),
    dialogue_line: str | None = None,
    terminal_text: str | None = None,
) -> np.ndarray:
    """渲染一张 SYNTHETIC 1920x1080 帧：白底黑字（44px），文字位置对应各 SYNTHETIC 区域。

    返回 RGB 图（与 ctx.load_screen 一致）。
    """
    img = Image.new('RGB', (1920, 1080), (255, 255, 255))
    draw = ImageDraw.Draw(img)
    font = _load_font(44)
    for i, line in enumerate(option_lines):
        draw.text((1450, 580 + i * 80), line, fill=(0, 0, 0), font=font)
    if dialogue_line:
        draw.text((140, 880), dialogue_line, fill=(0, 0, 0), font=font)
    if terminal_text:
        draw.text((640, 460), terminal_text, fill=(0, 0, 0), font=font)
    return np.array(img)


class RenderedFixtureController(FixtureController):
    """FixtureController 子类：phase['frame'] 直接是渲染好的图，不读存档截图。

    （没有真实 knock knock 帧存档，这里用 SYNTHETIC 渲染帧替代；
    推进/点击记录逻辑完全复用 FixtureController。）
    """

    @property
    def current_frame(self):
        phase = self._phases[self._phase_idx]
        return phase['frame']


@pytest.fixture(scope='module')
def ctx() -> TestContext:
    context = TestContext()
    context.env_config.is_debug = True
    context.current_instance_idx = 99  # 测试专用实例，与 zzz-od-test 一致
    context.model_config.ocr = 'ppocrv6'
    context.init()
    yield context


@pytest.fixture()
def controller(ctx: TestContext) -> RenderedFixtureController:
    c = RenderedFixtureController(ctx)
    ctx.controller = c
    return c


def _synthetic_recognizer(terminal_frames: tuple = ()):
    """SYNTHETIC 画面识别器：按帧对象身份给证据。

    这是测试脚本为渲染合成帧注入的**独立证据**，不是 PlayCover 检测器 ——
    实机没有这种识别器，实机运行一律 unknown（见 ocr_observer 模块说明）。
    """
    def recognize(frame):
        if any(frame is t for t in terminal_frames):
            return ScreenEvidence(kind=ScreenKind.TERMINAL, source='synthetic-test')
        return ScreenEvidence(kind=ScreenKind.ENCOUNTER_DIALOGUE, source='synthetic-test')
    return recognize


def _make_runner_env(controller: RenderedFixtureController, ctx: TestContext, terminal_frames: tuple = ()):
    """组装 observe/act：observe 截 controller 当前帧跑真 OCR，act 经 controller.click 记录。"""
    recognizer = _synthetic_recognizer(terminal_frames)

    def observe():
        _, frame = controller.screenshot()
        return observe_encounter(ctx.ocr_service, frame, REGIONS, recognizer=recognizer)

    def act(dec):
        if dec.target is not None:
            from one_dragon.base.geometry.point import Point
            controller.click(Point(dec.target.x, dec.target.y))
        # ADVANCE 的推进点由执行配置给出；本测试剧本不需要 ADVANCE

    return observe, act


def test_module_origin_is_feature_checkout() -> None:
    """加载的 knock_knock_mac 必须来自本特性 checkout，不是 OD plugins/ 下的活跃副本。"""
    import knock_knock_mac
    origin = Path(knock_knock_mac.__file__).resolve()
    assert str(origin).startswith(str(CHECKOUT_ROOT)), f'模块来源错误: {origin}'
    assert 'plugins' not in str(origin).replace(str(CHECKOUT_ROOT), '')


def test_ocr_sanity_synthetic_frame(ctx: TestContext) -> None:
    """SYNTHETIC 帧 + 真 OCR 冒烟：渲染的选项文字能被读出来。"""
    frame = render_synthetic_frame(
        option_lines=('最近在听「自由蓝调」', '随便听听'),
        dialogue_line='本：哦，你来了。',
    )
    results = ctx.ocr_service.get_ocr_result_list(frame, crop_first=False)
    texts = [r.data for r in results]
    assert any('自由蓝调' in t for t in texts), f'OCR 没读出自由蓝调: {texts}'


def test_ben_encounter_synthetic_shuffled_step3(ctx, controller, tmp_path) -> None:
    """SYNTHETIC：从进度第 3 步续跑，自由蓝调乱序在下方 → 点中 → q4 → 结束帧完成一次。

    全程用 SYNTHETIC 档案（q4 有编造的 prompt 锚点和答案）；真实 Ben 做不到端到端。
    """
    step3_frame = render_synthetic_frame(
        option_lines=('沉默不语', '随便听听', '最近在听「自由蓝调」'),  # 乱序：答案在最下
        dialogue_line='本：你平时听什么？',
    )
    step4_frame = render_synthetic_frame(
        option_lines=('下次再来', SYNTHETIC_NEUTRAL_Q4),
        dialogue_line=f'本：{SYNTHETIC_P4}，谢谢你的推荐。',
    )
    terminal_frame = render_synthetic_frame(
        terminal_text=f'事件完成{SYNTHETIC_TERMINAL}',
    )
    answer_line_rect = [1420, 720, 1918, 820]   # 自由蓝调所在第 3 行一带
    q4_line_rect = [1420, 640, 1918, 730]       # q4 答案所在第 2 行一带
    controller.set_phases([
        {'frame': step3_frame, 'exit': ('on_click_in', answer_line_rect)},
        {'frame': step4_frame, 'exit': ('on_click_in', q4_line_rect)},
        {'frame': terminal_frame},
    ])

    key = appointment_key(BEN_SYN, '11月27日', '上午')
    assert key is not None
    store = ProgressStore(tmp_path / 'progress.json')
    store.record_step(key, 2)  # 续跑：进度已在第 3 步（确认循环核实过的持久进度）
    observe, act = _make_runner_env(controller, ctx, terminal_frames=(terminal_frame,))
    runner = EncounterRunner(observe, act, store, BEN_SYN, key, max_steps=40)
    result = runner.run()

    assert result.status == 'completed', f'{result.status} {result.reason}'
    assert len(controller.recorded_clicks) == 2, \
        f'点击记录: {[(p.x, p.y) for p in controller.recorded_clicks]}'
    answer_click = controller.recorded_clicks[0]
    # 第一击必须落在自由蓝调那一行（第 3 行，y≈740-770）
    assert 720 <= answer_click.y <= 820, f'答案点击 y={answer_click.y}'
    assert answer_click.x >= 1420
    assert store.completed_count('ben', 'needle_caviar_can') == 1
    rec = store.get(key)
    assert rec is not None and rec.answered_steps >= 3

    # 重启后再跑：already_completed，零输入
    store2 = ProgressStore(tmp_path / 'progress.json')
    controller.recorded_clicks.clear()
    runner2 = EncounterRunner(observe, act, store2, BEN_SYN, key, max_steps=40)
    result2 = runner2.run()
    assert result2.status == 'already_completed'
    assert len(controller.recorded_clicks) == 0


def test_real_ben_neutral_frame_zero_clicks(ctx, controller, tmp_path) -> None:
    """SYNTHETIC 帧 + **真实 BEN 档案**：中性步骤无证据 → 停手零点击。"""
    frame = render_synthetic_frame(
        option_lines=('下次再来', '就这样吧'),
        dialogue_line='本：随便聊聊。',
    )
    controller.set_phases([{'frame': frame}])
    key = appointment_key(BEN, '11月27日', '上午')
    assert key is not None
    store = ProgressStore(tmp_path / 'progress.json')
    observe, act = _make_runner_env(controller, ctx)
    runner = EncounterRunner(observe, act, store, BEN, key, max_steps=10)
    result = runner.run()

    assert result.status == 'stopped'
    assert len(controller.recorded_clicks) == 0
    assert len(result.clicks) == 0


def test_anton_synthetic_same_runner(ctx, controller, tmp_path) -> None:
    """SYNTHETIC：Anton 只换数据不换代码，乱序的 震撼人心的质感 被点中。"""
    step_frame = render_synthetic_frame(
        option_lines=('没什么特别的感觉', '震撼人心的质感'),  # 乱序：答案在第 2 行
        dialogue_line='安东：这张唱片怎么样？',
    )
    terminal_frame = render_synthetic_frame(terminal_text=f'完成{SYNTHETIC_TERMINAL}')
    answer_line_rect = [1420, 640, 1918, 730]   # 第 2 行一带
    controller.set_phases([
        {'frame': step_frame, 'exit': ('on_click_in', answer_line_rect)},
        {'frame': terminal_frame},
    ])
    key = appointment_key(ANTON_T, '11月27日', '下午')
    assert key is not None
    store = ProgressStore(tmp_path / 'progress.json')
    observe, act = _make_runner_env(controller, ctx, terminal_frames=(terminal_frame,))
    runner = EncounterRunner(observe, act, store, ANTON_T, key, max_steps=40)
    result = runner.run()

    assert result.status == 'completed', f'{result.status} {result.reason}'
    assert len(controller.recorded_clicks) == 1
    click = controller.recorded_clicks[0]
    assert 640 <= click.y <= 730, f'答案点击 y={click.y}'


def test_missing_answer_frame_zero_clicks(ctx, controller, tmp_path) -> None:
    """SYNTHETIC：必选答案不在画面上 → 零点击停手。"""
    frame = render_synthetic_frame(
        option_lines=('沉默不语', '随便听听'),  # 没有自由蓝调
        dialogue_line='本：你平时听什么？',
    )
    controller.set_phases([{'frame': frame}])
    key = appointment_key(BEN, '11月27日', '夜晚')
    assert key is not None
    store = ProgressStore(tmp_path / 'progress.json')
    store.record_step(key, 2)  # 进度在第 3 步（必选答案步）
    observe, act = _make_runner_env(controller, ctx)
    runner = EncounterRunner(observe, act, store, BEN, key, max_steps=10)
    result = runner.run()

    assert result.status == 'stopped'
    assert result.reason == 'answer_missing'
    assert len(controller.recorded_clicks) == 0

def test_same_frame_without_recognizer_zero_clicks(ctx, controller, tmp_path) -> None:
    """SYNTHETIC：完全相同的渲染帧，但不注入画面证据 → screen_unknown，零点击。

    对照组：证明上面 happy path 的推进靠的是注入证据，不是区域几何碰上文字。
    """
    step3_frame = render_synthetic_frame(
        option_lines=('沉默不语', '随便听听', '最近在听「自由蓝调」'),
        dialogue_line='本：你平时听什么？',
    )
    controller.set_phases([{'frame': step3_frame}])
    key = appointment_key(BEN_SYN, '11月27日', '上午')
    assert key is not None
    store = ProgressStore(tmp_path / 'progress.json')
    store.record_step(key, 2)

    def observe_no_evidence():
        _, frame = controller.screenshot()
        return observe_encounter(ctx.ocr_service, frame, REGIONS)  # 无 recognizer

    acts: list = []

    def act(dec):
        acts.append(dec)

    runner = EncounterRunner(observe_no_evidence, act, store, BEN_SYN, key, max_steps=10)
    result = runner.run()
    assert result.status == 'stopped'
    assert result.reason == 'screen_unknown'
    assert len(acts) == 0
    assert len(controller.recorded_clicks) == 0
