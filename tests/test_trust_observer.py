"""观察层失败关闭测试：区域几何不是画面身份；没有注入证据就不 OCR、零输入。

纯 python（假 OCR 服务 + 假 recognizer）。
"""
from __future__ import annotations

from dataclasses import dataclass

from knock_knock_mac.trust.decisions import ScreenEvidence, ScreenKind
from knock_knock_mac.trust.ocr_observer import EncounterRegions, observe_encounter

# SYNTHETIC 区域坐标：仅为测试切割逻辑，不是任何真实画面几何
OPTIONS = (1400, 500, 1920, 820)
DIALOGUE = (100, 850, 1100, 1000)
TERMINAL = ((600, 400, 1320, 600),)

# 复现误放行的几何：回复区 (40,40,50,50)、对话区 (10,10,30,30)，唯一文字 设置 在 (20,20)
REPRO_OPTIONS = (40, 40, 50, 50)
REPRO_DIALOGUE = (10, 10, 30, 30)
REPRO_REGIONS = EncounterRegions(options=REPRO_OPTIONS, dialogue=REPRO_DIALOGUE, terminal=())


@dataclass(frozen=True)
class FakePoint:
    x: int
    y: int


@dataclass(frozen=True)
class FakeOcrItem:
    data: str
    center: FakePoint


class FakeOcrService:
    """假 OCR：返回预定文字，记录调用次数。"""

    def __init__(self, items: list[FakeOcrItem] | None = None) -> None:
        self.items = items or []
        self.calls = 0

    def get_ocr_result_list(self, screen, crop_first: bool = False) -> list[FakeOcrItem]:
        self.calls += 1
        return list(self.items)


def item(text: str, x: int, y: int) -> FakeOcrItem:
    return FakeOcrItem(data=text, center=FakePoint(x, y))


def evidence_recognizer(kind: ScreenKind | None):
    """固定返回某种证据的假 recognizer（测试注入用，不是真实检测器）。"""
    calls: list = []

    def recognize(frame) -> ScreenEvidence | None:
        calls.append(frame)
        return None if kind is None else ScreenEvidence(kind=kind, source='synthetic-test')

    recognize.calls = calls
    return recognize


REGIONS = EncounterRegions(options=OPTIONS, dialogue=DIALOGUE, terminal=TERMINAL)
DIALOGUE_EVIDENCE = evidence_recognizer(ScreenKind.ENCOUNTER_DIALOGUE)
TERMINAL_EVIDENCE = evidence_recognizer(ScreenKind.TERMINAL)


class TestFailClosedRegions:
    def test_regions_none_zero_ocr_screen_unknown(self) -> None:
        svc = FakeOcrService([item('自由蓝调', 1600, 700)])
        obs = observe_encounter(svc, object(), None, recognizer=DIALOGUE_EVIDENCE)
        assert svc.calls == 0
        assert obs.screen_known is False
        assert obs.screen_kind == ScreenKind.UNKNOWN
        assert obs.options == ()

    def test_options_region_none_zero_ocr(self) -> None:
        svc = FakeOcrService([item('x', 1600, 700)])
        regions = EncounterRegions(options=None, dialogue=DIALOGUE, terminal=TERMINAL)
        obs = observe_encounter(svc, object(), regions, recognizer=DIALOGUE_EVIDENCE)
        assert svc.calls == 0
        assert obs.screen_known is False

    def test_dialogue_region_none_zero_ocr(self) -> None:
        svc = FakeOcrService([item('x', 1600, 700)])
        regions = EncounterRegions(options=OPTIONS, dialogue=None, terminal=TERMINAL)
        obs = observe_encounter(svc, object(), regions, recognizer=DIALOGUE_EVIDENCE)
        assert svc.calls == 0
        assert obs.screen_known is False


class TestReproducedFalsePositive:
    """复现：几何区域碰上了无关文字 设置，没有画面证据时绝不当成对话。"""

    def _svc(self) -> FakeOcrService:
        return FakeOcrService([item('设置', 20, 20)])

    def test_no_recognizer_unknown_zero_ocr(self) -> None:
        svc = self._svc()
        obs = observe_encounter(svc, object(), REPRO_REGIONS)
        assert svc.calls == 0
        assert obs.screen_known is False
        assert obs.screen_kind == ScreenKind.UNKNOWN

    def test_recognizer_returns_none_unknown_zero_ocr(self) -> None:
        svc = self._svc()
        obs = observe_encounter(svc, object(), REPRO_REGIONS, recognizer=evidence_recognizer(None))
        assert svc.calls == 0
        assert obs.screen_known is False

    def test_world_evidence_unknown_zero_ocr(self) -> None:
        svc = self._svc()
        obs = observe_encounter(
            svc, object(), REPRO_REGIONS, recognizer=evidence_recognizer(ScreenKind.WORLD),
        )
        assert svc.calls == 0
        assert obs.screen_known is False
        assert obs.screen_kind == ScreenKind.WORLD  # 证据种类保留，便于上层诊断

    def test_other_evidence_unknown_zero_ocr(self) -> None:
        svc = self._svc()
        obs = observe_encounter(
            svc, object(), REPRO_REGIONS, recognizer=evidence_recognizer(ScreenKind.OTHER),
        )
        assert svc.calls == 0
        assert obs.screen_known is False
        assert obs.screen_kind == ScreenKind.OTHER

    def test_unknown_evidence_unknown_zero_ocr(self) -> None:
        svc = self._svc()
        obs = observe_encounter(
            svc, object(), REPRO_REGIONS, recognizer=evidence_recognizer(ScreenKind.UNKNOWN),
        )
        assert svc.calls == 0
        assert obs.screen_known is False

    def test_explicit_dialogue_evidence_makes_known(self) -> None:
        # SYNTHETIC 注入证据（测试合同）：有了证据才 OCR；无关文字落在对话区也只是
        # 一条 prompt_texts —— 证据正确性是调用方的责任，观察层只忠实切分
        svc = self._svc()
        obs = observe_encounter(svc, object(), REPRO_REGIONS, recognizer=DIALOGUE_EVIDENCE)
        assert svc.calls == 1
        assert obs.screen_known is True
        assert obs.screen_kind == ScreenKind.ENCOUNTER_DIALOGUE
        assert obs.dialogue_visible is True
        assert obs.prompt_texts == ('设置',)
        assert obs.options == ()


class TestRecognizerPerFrame:
    def test_recognizer_called_every_observe_with_current_frame(self) -> None:
        rec = evidence_recognizer(ScreenKind.ENCOUNTER_DIALOGUE)
        svc = FakeOcrService([])
        frame_a, frame_b = object(), object()
        observe_encounter(svc, frame_a, REGIONS, recognizer=rec)
        observe_encounter(svc, frame_b, REGIONS, recognizer=rec)
        assert rec.calls == [frame_a, frame_b]  # 每帧重新问，绝不缓存


class TestRegionSeparation:
    def test_dialogue_evidence_populates_dialogue_side_only(self) -> None:
        svc = FakeOcrService([
            item('回复选项甲', 1600, 600),     # options 区内
            item('对话文字乙', 200, 900),       # dialogue 区内
            item('结束证据丙', 800, 500),       # terminal 区内 —— 对话画面不进 terminal_texts
            item('无关文字丁', 960, 100),       # 所有区外
        ])
        obs = observe_encounter(svc, object(), REGIONS, recognizer=DIALOGUE_EVIDENCE)
        assert svc.calls == 1
        assert obs.screen_known is True
        assert [o.text for o in obs.options] == ['回复选项甲']
        assert obs.prompt_texts == ('对话文字乙',)
        assert obs.dialogue_visible is True
        assert obs.terminal_texts == ()  # 严格：只有 TERMINAL 画面才填结束文字
        assert obs.trust_increase_seen is False

    def test_terminal_evidence_populates_terminal_only(self) -> None:
        svc = FakeOcrService([
            item('回复选项甲', 1600, 600),
            item('对话文字乙', 200, 900),
            item('结束证据丙', 800, 500),
        ])
        obs = observe_encounter(svc, object(), REGIONS, recognizer=TERMINAL_EVIDENCE)
        assert obs.screen_kind == ScreenKind.TERMINAL
        assert obs.terminal_texts == ('结束证据丙',)
        assert obs.options == ()  # 结束画面只能完成，绝不能点
        assert obs.prompt_texts == ()
        assert obs.dialogue_visible is False

    def test_terminal_text_outside_terminal_region_ignored(self) -> None:
        svc = FakeOcrService([item('信赖大幅提升', 200, 900)])
        obs = observe_encounter(svc, object(), REGIONS, recognizer=TERMINAL_EVIDENCE)
        assert obs.terminal_texts == ()

    def test_no_terminal_regions_empty_terminal_texts(self) -> None:
        svc = FakeOcrService([item('信赖大幅提升', 800, 500)])
        regions = EncounterRegions(options=OPTIONS, dialogue=DIALOGUE, terminal=())
        obs = observe_encounter(svc, object(), regions, recognizer=TERMINAL_EVIDENCE)
        assert obs.terminal_texts == ()

    def test_empty_ocr_result_known_nothing_visible(self) -> None:
        svc = FakeOcrService([])
        obs = observe_encounter(svc, object(), REGIONS, recognizer=DIALOGUE_EVIDENCE)
        assert svc.calls == 1
        assert obs.screen_known is True
        assert obs.options == ()
        assert obs.dialogue_visible is False

    def test_option_center_coordinates(self) -> None:
        svc = FakeOcrService([item('选项', 1500, 620)])
        obs = observe_encounter(svc, object(), REGIONS, recognizer=DIALOGUE_EVIDENCE)
        assert len(obs.options) == 1
        assert obs.options[0].x == 1500 and obs.options[0].y == 620
