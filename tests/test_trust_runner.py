"""EncounterRunner 确认逻辑测试：不重点击、停下复核、进度防抖。纯 python。"""
from __future__ import annotations

import dataclasses
from pathlib import Path

import pytest

from knock_knock_mac.trust.decisions import (
    EncounterObservation,
    OcrItem,
    ScreenKind,
)
from knock_knock_mac.trust.encounter_runner import EncounterRunner
from knock_knock_mac.trust.profiles import BEN, Source
from knock_knock_mac.trust.progress import ProgressStore, appointment_key

# SYNTHETIC 结束锚点：仅测试用，真实 Ben 结束证据 unknown
SYNTHETIC_TERMINAL = '<SYNTHETIC-TERMINAL>'
BEN_T = dataclasses.replace(
    BEN, terminal_anchors=(SYNTHETIC_TERMINAL,), terminal_source=Source.GUIDE,
)


def opt(text: str, x: int = 1600, y: int = 600) -> OcrItem:
    return OcrItem(text=text, x=x, y=y)


def obs(
    options=(),
    dialogue_visible=True,
    terminal_texts=(),
    prompt_texts=(),
    screen_kind=ScreenKind.ENCOUNTER_DIALOGUE,
) -> EncounterObservation:
    return EncounterObservation(
        dialogue_visible=dialogue_visible,
        options=tuple(options),
        terminal_texts=tuple(terminal_texts),
        trust_increase_seen=False,
        prompt_texts=tuple(prompt_texts),
        screen_kind=screen_kind,
    )


# 自由蓝调答题帧 / 答完后的问题帧 / 结束帧
FRAME_ANSWER = obs(options=[opt('最近在听「自由蓝调」', y=720), opt('其他', y=600)])
FRAME_AFTER = obs(options=[], dialogue_visible=False)  # 点完选项消失、对话未刷新
# 噪声帧：WAIT 型（无选项无对话），靠 prompt_texts 区别签名，不会在 ack 里触发 STOP
FRAME_NOISE = obs(options=[], dialogue_visible=False, prompt_texts=('噪声',))
FRAME_TERMINAL = obs(terminal_texts=(SYNTHETIC_TERMINAL,))


class Scripted:
    """脚本化观察/执行：frames 按次出队，取尽后停在最后一帧。"""

    def __init__(self, frames: list[EncounterObservation]) -> None:
        self.frames = list(frames)
        self.reads = 0
        self.acts: list = []

    def observe(self) -> EncounterObservation:
        self.reads += 1
        idx = min(self.reads - 1, len(self.frames) - 1)
        return self.frames[idx]

    def act(self, dec) -> None:
        self.acts.append(dec)


def stop_after(n: int):
    """第 n+1 次调用起返回 True 的 is_stopped。"""
    state = {'calls': 0}

    def _is_stopped() -> bool:
        state['calls'] += 1
        return state['calls'] > n

    return _is_stopped


@pytest.fixture()
def store(tmp_path: Path) -> ProgressStore:
    return ProgressStore(tmp_path / 'progress.json')


def _key(profile=BEN_T) -> str:
    key = appointment_key(profile, '11月27日', '上午')
    assert key is not None
    return key


def _runner(scripted, store, key=None, profile=BEN_T, **kwargs):
    kwargs.setdefault('max_steps', 30)
    return EncounterRunner(
        scripted.observe, scripted.act, store, profile,
        key if key is not None else _key(profile), **kwargs,
    )


def _prime_step2(store: ProgressStore, key: str) -> None:
    """把进度推到第 3 步（自由蓝调步）：当前步唯一答案是进度证据。"""
    store.record_step(key, 2)


class TestAcknowledgement:
    def test_unchanged_frame_unacknowledged_exactly_one_act(self, store) -> None:
        key = _key()
        _prime_step2(store, key)
        s = Scripted([FRAME_ANSWER])  # 画面永远不变
        result = _runner(s, store, key).run()
        assert result.status == 'stopped'
        assert result.reason == 'unacknowledged_click'
        assert len(s.acts) == 1  # 绝不重点击
        rec = store.get(key)
        assert rec is not None and rec.answered_steps == 2  # 没确认就不记进度

    def test_two_consistent_reads_target_gone_records_step(self, store) -> None:
        key = _key()
        _prime_step2(store, key)
        # 初始答题帧 → 点击 → 连续两帧选项消失（确认）→ 之后结束帧
        s = Scripted([FRAME_ANSWER, FRAME_AFTER, FRAME_AFTER, FRAME_TERMINAL])
        result = _runner(s, store, key).run()
        assert result.status == 'completed'
        rec = store.get(key)
        assert rec is not None and rec.answered_steps == 3
        assert len(s.acts) == 1

    def test_noise_read_then_revert_no_progress(self, store) -> None:
        key = _key()
        _prime_step2(store, key)
        # 第一帧不同（噪声），第二帧回到原样 → 不算确认，不记进度
        s = Scripted([FRAME_ANSWER, FRAME_NOISE, FRAME_ANSWER, FRAME_ANSWER, FRAME_ANSWER])
        result = _runner(s, store, key).run()
        assert result.reason == 'unacknowledged_click'
        rec = store.get(key)
        assert rec is not None and rec.answered_steps == 2
        assert len(s.acts) == 1

    def test_single_flipped_read_not_enough(self, store) -> None:
        key = _key()
        _prime_step2(store, key)
        # 只有一帧变了、之后又不一致抖动 → 不确认
        s = Scripted([FRAME_ANSWER, FRAME_AFTER, FRAME_NOISE, FRAME_AFTER, FRAME_NOISE])
        result = _runner(s, store, key).run()
        assert result.reason == 'unacknowledged_click'
        rec = store.get(key)
        assert rec is not None and rec.answered_steps == 2

    def test_terminal_on_first_fresh_read_completes_once(self, store) -> None:
        key = _key()
        _prime_step2(store, key)
        # 点击后第一帧就是结束帧：不能丢 → 完成且只记一次
        s = Scripted([FRAME_ANSWER, FRAME_TERMINAL, FRAME_TERMINAL])
        result = _runner(s, store, key).run()
        assert result.status == 'completed'
        assert store.completed_count('ben', 'needle_caviar_can') == 1

    def test_repeated_terminal_counts_once_and_restart(self, store, tmp_path) -> None:
        key = _key()
        s = Scripted([FRAME_TERMINAL, FRAME_TERMINAL, FRAME_TERMINAL])
        result = _runner(s, store, key).run()
        assert result.status == 'completed'
        assert len(s.acts) == 0  # COMPLETE 零输入
        assert store.completed_count('ben', 'needle_caviar_can') == 1
        # 重启：already_completed，零输入零观察之外的act
        store2 = ProgressStore(tmp_path / 'progress.json')
        s2 = Scripted([FRAME_TERMINAL])
        result2 = _runner(s2, store2, key).run()
        assert result2.status == 'already_completed'
        assert len(s2.acts) == 0


class TestStopRecheck:
    def test_stop_between_decide_and_act_zero_acts(self, store) -> None:
        key = _key()
        _prime_step2(store, key)
        s = Scripted([FRAME_ANSWER])
        # 第 1 次 is_stopped（循环顶）False，第 2 次（act 前复核）True
        runner = _runner(s, store, key, is_stopped=stop_after(1))
        result = runner.run()
        assert result.status == 'stopped'
        assert result.reason == 'user_stop'
        assert len(s.acts) == 0

    def test_stop_during_ack_reads_no_further_act(self, store) -> None:
        key = _key()
        _prime_step2(store, key)
        s = Scripted([FRAME_ANSWER, FRAME_AFTER, FRAME_AFTER])
        # 循环顶 False、act 前 False、ack 第一次读取前 True
        runner = _runner(s, store, key, is_stopped=stop_after(2))
        result = runner.run()
        assert result.status == 'stopped'
        assert result.reason == 'user_stop'
        assert len(s.acts) == 1  # 只有最初那一次
        rec = store.get(key)
        assert rec is not None and rec.answered_steps == 2  # 未确认不记

    def test_stop_at_start_zero_everything(self, store) -> None:
        key = _key()
        s = Scripted([FRAME_ANSWER])
        runner = _runner(s, store, key, is_stopped=lambda: True)
        result = runner.run()
        assert result.reason == 'user_stop'
        assert len(s.acts) == 0


class TestFailClosed:
    def test_screen_unknown_zero_acts(self, store) -> None:
        key = _key()
        _prime_step2(store, key)
        s = Scripted([obs(options=[opt('最近在听自由蓝调')], screen_kind=ScreenKind.UNKNOWN)])
        result = _runner(s, store, key).run()
        assert result.status == 'stopped'
        assert result.reason == 'screen_unknown'
        assert len(s.acts) == 0

    def test_progress_unreadable_zero_observe_zero_act(self, tmp_path) -> None:
        path = tmp_path / 'progress.json'
        path.write_text('{"records": []}', encoding='utf-8')  # 坏形状
        store = ProgressStore(path)
        assert store.load_error is True
        key = _key()
        s = Scripted([FRAME_ANSWER])
        result = _runner(s, store, key).run()
        assert result.status == 'stopped'
        assert result.reason == 'progress_unreadable'
        assert s.reads == 0
        assert len(s.acts) == 0
        # 坏文件没被覆盖
        assert path.read_text(encoding='utf-8') == '{"records": []}'

    def test_wait_loop_bounded_by_max_steps(self, store) -> None:
        key = _key()
        waiting = obs(options=[], dialogue_visible=False)  # 永远 WAIT
        s = Scripted([waiting])
        result = _runner(s, store, key, max_steps=5).run()
        assert result.status == 'timeout'
        assert len(s.acts) == 0

    def test_real_ben_neutral_frame_zero_acts(self, store) -> None:
        # 真实 Ben：中性步骤无证据 → STOP，零点击
        key = _key(BEN)
        s = Scripted([obs(options=[opt('最上面', y=560), opt('低一点', y=640)])])
        result = _runner(s, store, key, profile=BEN).run()
        assert result.status == 'stopped'
        assert len(s.acts) == 0

    def test_decide_invite_integration_corrupt_store(self, tmp_path) -> None:
        # 坏进度文件 → invite_possibly_sent True → decide_start 不发邀约
        from knock_knock_mac.trust.decisions import ScheduleState, decide_start
        path = tmp_path / 'progress.json'
        path.write_text('[]', encoding='utf-8')
        store = ProgressStore(path)
        dec = decide_start(
            BEN, ScheduleState.ABSENT, 3, None, store.invite_possibly_sent(BEN),
        )
        assert dec.action.value == 'stop'
        assert dec.reason == 'possible_prior_invite'

class TestEndToEndFailClosed:
    """复现误放行的端到端版：区域几何 + 无关文字，没有画面证据 → 全链路零输入。"""

    def _run_with_repro(self, store, recognizer):
        from knock_knock_mac.trust.decisions import ScreenEvidence
        from knock_knock_mac.trust.ocr_observer import EncounterRegions, observe_encounter

        # 复现几何：options (40,40,50,50) dialogue (10,10,30,30)，唯一文字 设置 at (20,20)
        regions = EncounterRegions(options=(40, 40, 50, 50), dialogue=(10, 10, 30, 30), terminal=())

        class FakeSvc:
            def __init__(self) -> None:
                self.calls = 0

            def get_ocr_result_list(self, screen, crop_first=False):
                self.calls += 1
                from dataclasses import dataclass as _dc

                @_dc(frozen=True)
                class _Pt:
                    x: int
                    y: int

                @_dc(frozen=True)
                class _Item:
                    data: str
                    center: _Pt

                return [_Item('设置', _Pt(20, 20))]

        svc = FakeSvc()

        def observe():
            return observe_encounter(svc, object(), regions, recognizer=recognizer)

        acts: list = []
        key = _key()
        runner = EncounterRunner(observe, acts.append, store, BEN_T, key, max_steps=10)
        return runner.run(), acts, svc

    def test_no_recognizer_screen_unknown_zero_everything(self, store, tmp_path) -> None:
        result, acts, svc = self._run_with_repro(store, None)
        assert result.status == 'stopped'
        assert result.reason == 'screen_unknown'
        assert len(acts) == 0
        assert svc.calls == 0  # OCR 一次都没跑
        assert store.completed_count('ben', 'needle_caviar_can') == 0
        # 没有任何记录落盘
        assert not (tmp_path / 'progress.json').exists()

    def test_world_recognizer_same_zero_everything(self, store, tmp_path) -> None:
        from knock_knock_mac.trust.decisions import ScreenEvidence

        def world_recognizer(frame):
            return ScreenEvidence(kind=ScreenKind.WORLD, source='synthetic-test')

        result, acts, svc = self._run_with_repro(store, world_recognizer)
        assert result.status == 'stopped'
        assert result.reason == 'screen_unknown'
        assert len(acts) == 0
        assert svc.calls == 0
        assert not (tmp_path / 'progress.json').exists()
