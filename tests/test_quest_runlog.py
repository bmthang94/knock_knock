"""Phase 7 runlog/resume 测试：writer、读取、resume 决策表、ghi-trước、崩溃矩阵。

合成部分（TỔNG HỢP）：runlog 全部由 RunLogWriter 现写；崩溃用 Crash(BaseException)
在 ScriptedGame.click 内注入，不真实杀进程。画面观察全部走既有 fixture。
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent))

from quest_harness import (  # noqa: E402
    ScriptedGame,
    cache_build_observation,  # noqa: F401
    fake_navigate,
    frame,
    jsonl_ocr,
    lucia_exit_scenes,
    lucia_full_game,
    ocr,
    synth_advance_frame,
)
from knock_knock_mac.quest.errors import REASON_GROUPS, ReasonCode, ReasonGroup  # noqa: E402
from knock_knock_mac.quest.observer import build_observation  # noqa: E402
from knock_knock_mac.quest.ports import QuestPorts  # noqa: E402
from knock_knock_mac.quest.profile_loader import load_bundled_profiles  # noqa: E402
from knock_knock_mac.quest.progress import LockState, QuestProgressStore  # noqa: E402
from knock_knock_mac.quest.runlog import (  # noqa: E402
    IntentKind,
    ResumeAction,
    RunLogWriter,
    RunlogUnwritable,
    classify_intent,
    find_resume_source,
    mask_uid,
    plan_resume,
    prune_runs,
    quest_run_path,
    quest_runs_dir,
    read_run,
    run_logged,
    summarize,
)
from knock_knock_mac.quest.screens import QuestScreen, choice_options, classify  # noqa: E402

PROFILES = load_bundled_profiles()
LUCIA = PROFILES['lucia_special_recipe']


def make_store(tmp_path: Path, name: str = 'quest_progress.json') -> QuestProgressStore:
    return QuestProgressStore(tmp_path / name)


def write_log(path: Path, run_id: str, rows: list[tuple[str, dict]], corrupt_tail: bool = False) -> Path:
    """用真 writer 造一段 runlog；corrupt_tail 追加半行模拟写到一半断电。"""
    writer = RunLogWriter(path, run_id)
    writer.open()
    writer.write('run_start', dry_run=False, perception_probe=False, resume_from=None)
    for kind, fields in rows:
        writer.write(kind, **fields)
    writer.close()
    if corrupt_tail:
        with open(path, 'ab') as file:
            file.write(b'{"flow":"quest","kind":"result","intent_id":')
    return path


def intent_row(intent_id: int = 1, **fields) -> tuple[str, dict]:
    base = {
        'intent_id': intent_id,
        'input': 'click',
        'intent_kind': 'other',
        'screen': None,
        'x': 100,
        'y': 100,
        'text': '',
        'label': None,
        'options': [],
        'character_id': '',
        'event_id': '',
    }
    base.update(fields)
    return ('intent', base)


def observe_of(frame_name: str, ocr_rel: str):
    obs = build_observation(frame(frame_name), ocr(ocr_rel))
    return lambda: obs


# ---------------------------------------------------------------- writer


def test_writer_flush_fsync_seq_flow(tmp_path: Path) -> None:
    fsyncs: list[int] = []
    path = tmp_path / 'run.jsonl'
    writer = RunLogWriter(path, 'run-1', fsync_fn=lambda fd: fsyncs.append(fd))
    writer.open()
    assert writer.write('run_start', dry_run=False) == 1
    assert writer.write('intent', text='我们大城市是这样的') == 2
    assert writer.write('result', intent_id=1, ok=True) == 3
    writer.close()
    assert len(fsyncs) == 3  # 每行一次 fsync
    lines = path.read_text(encoding='utf-8').splitlines()
    assert len(lines) == 3
    for index, line in enumerate(lines):
        data = json.loads(line)
        assert data['flow'] == 'quest'
        assert data['seq'] == index + 1
        assert data['run_id'] == 'run-1'
    assert json.loads(lines[1])['text'] == '我们大城市是这样的'  # ensure_ascii=False


def test_writer_unwritable_path(tmp_path: Path) -> None:
    blocker = tmp_path / 'blocker'
    blocker.write_text('x')
    writer = RunLogWriter(blocker / 'sub' / 'run.jsonl', 'run-1')
    with pytest.raises(RunlogUnwritable):
        writer.open()
    assert writer.failed


def test_writer_fsync_failure_latches(tmp_path: Path) -> None:
    calls = {'n': 0}

    def fsync(fd: int) -> None:
        calls['n'] += 1
        if calls['n'] >= 2:
            raise OSError('disk full')

    writer = RunLogWriter(tmp_path / 'run.jsonl', 'run-1', fsync_fn=fsync)
    writer.open()
    writer.write('run_start')
    with pytest.raises(RunlogUnwritable):
        writer.write('intent')
    assert writer.failed
    with pytest.raises(RunlogUnwritable):
        writer.write('intent')  # 落锁后立刻失败
    writer.close()


def test_quest_run_path_rejects_bad_run_id(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        quest_run_path(tmp_path, '../etc/passwd')
    with pytest.raises(ValueError):
        quest_run_path(tmp_path, '')


# ---------------------------------------------------------------- 读取


def test_read_run_tail_and_middle_corrupt(tmp_path: Path) -> None:
    path = tmp_path / 'run.jsonl'
    good = json.dumps({'flow': 'quest', 'seq': 1, 'kind': 'run_start'}, ensure_ascii=False)
    good2 = json.dumps({'flow': 'quest', 'seq': 3, 'kind': 'intent'}, ensure_ascii=False)
    legacy = json.dumps({'flow': 'legacy', 'seq': 9, 'kind': 'intent'}, ensure_ascii=False)
    path.write_text('\n'.join([good, '{坏行', legacy, good2]) + '\n', encoding='utf-8')
    run = read_run(path)
    assert len(run.events) == 2  # legacy 行被丢弃
    assert run.skipped == 1  # 中间坏行计入 skipped
    assert not run.tail_corrupt
    # 最后一行坏
    with open(path, 'ab') as file:
        file.write(b'{"flow":"quest","kind":"resu')
    run = read_run(path)
    assert run.tail_corrupt
    assert len(run.events) == 2
    # 不存在的文件：空读，不 corrupt
    run = read_run(tmp_path / 'missing.jsonl')
    assert run.events == () and not run.tail_corrupt and run.skipped == 0


def test_summarize_from_run_result_and_outcome(tmp_path: Path) -> None:
    path = tmp_path / 'r1.jsonl'
    write_log(path, 'r1', [
        ('quest_outcome', {'character_id': 'lucia', 'event_id': 'e1', 'status': 'completed'}),
    ])
    summary = summarize(path)
    assert summary.run_id == 'r1'
    assert [r.status for r in summary.results] == [ReasonCode.COMPLETED]
    # run_result 优先，陌生 status 被丢弃，dry_run/probe 从 run_start 读
    path2 = tmp_path / 'r2.jsonl'
    write_log(path2, 'r2', [])
    with open(path2, 'ab') as file:
        file.write((json.dumps({
            'flow': 'quest', 'kind': 'run_result',
            'results': [
                {'character_id': 'lucia', 'event_id': 'e1', 'status': 'completed', 'warnings': ['trust_not_observed', 'bogus'], 'legacy_run_id': None},
                {'character_id': 'x', 'event_id': 'y', 'status': 'not_a_reason', 'warnings': [], 'legacy_run_id': None},
            ],
            'dry_run': False, 'perception_probe': False,
        }, ensure_ascii=False) + '\n').encode('utf-8'))
        file.write(b'{"truncated')
    summary = summarize(path2)
    assert len(summary.results) == 1
    assert summary.results[0].warnings == (ReasonCode.TRUST_NOT_OBSERVED,)
    # dry_run 标志取自 run_start
    path3 = tmp_path / 'r3.jsonl'
    writer = RunLogWriter(path3, 'r3')
    writer.open()
    writer.write('run_start', dry_run=True, perception_probe=True, resume_from=None)
    writer.close()
    summary = summarize(path3)
    assert summary.dry_run and summary.perception_probe


# ---------------------------------------------------------------- resume source / prune / mask


def _touch(path: Path, mtime_ns: int, rows: list[tuple[str, dict]] | None = None) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    if rows is None:
        path.write_text(json.dumps({'flow': 'quest', 'kind': 'run_start'}) + '\n', encoding='utf-8')
    else:
        write_log(path, path.stem, rows)
    os.utime(path, ns=(mtime_ns, mtime_ns))
    return path


def test_find_resume_source(tmp_path: Path) -> None:
    runs = quest_runs_dir(tmp_path)
    _touch(runs / 'a.jsonl', 100)
    new = _touch(runs / 'b.jsonl', 200)
    assert find_resume_source(tmp_path) == new
    # 最新文件已有 run_result ⇒ None（即使更旧的还没结束）
    with open(new, 'ab') as file:
        file.write((json.dumps({'flow': 'quest', 'kind': 'run_result', 'results': []}) + '\n').encode())
    assert find_resume_source(tmp_path) is None
    # legacy_runs/ 里更新鲜的未完成文件不被读取
    _touch(tmp_path / 'legacy_runs' / 'z.jsonl', 300)
    assert find_resume_source(tmp_path) is None
    # quest_runs 里只有 flow=legacy 行的文件被跳过
    for path in runs.glob('*.jsonl'):
        path.unlink()
    only_legacy = runs / 'c.jsonl'
    only_legacy.write_text(json.dumps({'flow': 'legacy', 'kind': 'x'}) + '\n', encoding='utf-8')
    os.utime(only_legacy, ns=(400, 400))
    assert find_resume_source(tmp_path) is None
    # exclude 生效
    good = _touch(runs / 'd.jsonl', 500)
    assert find_resume_source(tmp_path) == good
    assert find_resume_source(tmp_path, exclude=good) is None


def test_prune_runs(tmp_path: Path) -> None:
    runs = quest_runs_dir(tmp_path)
    runs.mkdir(parents=True)
    for index in range(35):
        path = runs / f'run{index:02d}.jsonl'
        path.write_text('{}\n')
        os.utime(path, ns=(index + 1, index + 1))
        if index < 3:
            (runs / f'run{index:02d}-stop.png').write_bytes(b'png')
    prune_runs(runs, keep=30)
    left = sorted(p.name for p in runs.glob('*.jsonl'))
    assert len(left) == 30
    assert 'run00.jsonl' not in left and 'run04.jsonl' not in left
    assert 'run05.jsonl' in left
    assert not list(runs.glob('run0*-stop.png'))  # 同名 png 一起删
    # protect 不会被删
    for index in range(5):
        extra = runs / f'zz{index}.jsonl'
        extra.write_text('{}\n')
        os.utime(extra, ns=(100 + index, 100 + index))
    protect = runs / 'run05.jsonl'
    prune_runs(runs, keep=30, protect=protect)
    assert protect.exists()


def test_mask_uid() -> None:
    original = frame('L01_world_normal_before_open.png')
    before = original.copy()
    masked = mask_uid(original)
    assert np.array_equal(original, before)  # 原图未动
    assert masked is not original
    assert (masked[1010:1080, 1380:1920] == 0).all()
    # 区域外不变
    assert np.array_equal(masked[:1010], original[:1010])
    assert np.array_equal(masked[:, :1380], original[:, :1380])


def test_classify_intent() -> None:
    assert classify_intent(None, 'interact') is IntentKind.INTERACT
    assert classify_intent(None, 'exit_hud') is IntentKind.EXIT_STEP
    assert classify_intent(None, 'exit_button') is IntentKind.EXIT_STEP
    assert classify_intent(None, 'exit_confirm') is IntentKind.EXIT_CONFIRM
    assert classify_intent(QuestScreen.DIALOGUE, None) is IntentKind.ADVANCE
    assert classify_intent(QuestScreen.INTERTITLE, None) is IntentKind.ADVANCE
    assert classify_intent(QuestScreen.CHOICE, None) is IntentKind.CLICK_OPTION
    assert classify_intent(QuestScreen.CARD, None) is IntentKind.INVITE
    assert classify_intent(QuestScreen.INVITE_CONFIRM, None) is IntentKind.INVITE_CONFIRM
    assert classify_intent(QuestScreen.WORLD_PLAIN, None) is IntentKind.OTHER
    assert classify_intent(None, None) is IntentKind.OTHER


# ---------------------------------------------------------------- ghi-trước 集成


def test_run_logged_lucia_write_before_input(tmp_path: Path) -> None:
    game = lucia_full_game()
    store = make_store(tmp_path)
    log_path = quest_run_path(tmp_path, 'run-1')
    violations: list[str] = []
    original_click = game.click

    def checking_click(x: int, y: int, wait: float = 0.0) -> bool:
        # 点击进入游戏时，日志里必须已经有这条 intent（ghi-trước）
        try:
            events = read_run(log_path).events
            intents = [e for e in events if e.get('kind') == 'intent']
            if not intents:
                violations.append(f'({x},{y}) 没有 intent')
            else:
                last = intents[-1]
                if last.get('x') != x or last.get('y') != y:
                    violations.append(f'({x},{y}) 最后 intent 是 ({last.get("x")},{last.get("y")})')
                elif any(e.get('kind') == 'result' and e.get('intent_id') == last.get('intent_id') for e in events):
                    violations.append(f'({x},{y}) intent 已有 result')
        except Exception as exc:  # noqa: BLE001
            violations.append(f'读日志异常: {exc}')
        return original_click(x, y, wait)

    game.click = checking_click
    summary = run_logged(game.ports(), PROFILES, store, base_dir=tmp_path, run_id='run-1', navigate=fake_navigate())
    assert violations == []
    assert summary.results[0].status in (ReasonCode.COMPLETED, ReasonCode.PENDING_VERIFY)

    events = read_run(log_path).events
    intents = [e for e in events if e.get('kind') == 'intent']
    results = {e.get('intent_id') for e in events if e.get('kind') == 'result'}
    assert intents
    assert all(e['intent_id'] in results for e in intents)  # 每条 intent 都有 result
    interact = [e for e in intents if e.get('label') == 'interact']
    assert len(interact) == 1
    assert interact[0]['intent_kind'] == 'interact'
    assert interact[0]['character_id'] == 'lucia'
    # 选项 intent 带 options
    option_intents = [e for e in intents if e.get('intent_kind') == 'click_option']
    assert option_intents and all(e['options'] for e in option_intents)
    # run_result 行存在且 summarize 与返回一致
    assert any(e.get('kind') == 'run_result' for e in events)
    disk = summarize(log_path)
    assert [r.status for r in disk.results] == [r.status for r in summary.results]
    assert [ (r.character_id, r.event_id) for r in disk.results ] == [ (r.character_id, r.event_id) for r in summary.results ]
    # joystick intent 不在这条链路里（navigate 是假的）
    assert all(e.get('input') == 'click' for e in intents)


def test_run_logged_stop_image_masked(tmp_path: Path) -> None:
    """停止在 C 组原因时存遮 UID 的停手帧。"""
    game = lucia_full_game()
    store = make_store(tmp_path)
    summary = run_logged(game.ports(), PROFILES, store, base_dir=tmp_path, run_id='run-1', navigate=fake_navigate())
    # 干净 replay 的收尾：卢西娅完成后第二次邀约在未接线的世界失败，末条是 C 组停手
    last = summary.results[-1]
    assert REASON_GROUPS[last.status] in (ReasonGroup.STOP_FOR_HUMAN, ReasonGroup.CLICK_FORBIDDEN)
    import cv2

    image_path = quest_runs_dir(tmp_path) / 'run-1-stop.png'
    assert image_path.exists()
    image = cv2.imread(str(image_path))
    assert image is not None
    assert (image[1010:1080, 1380:1920] == 0).all()
    events = read_run(quest_run_path(tmp_path, 'run-1')).events
    run_result = [e for e in events if e.get('kind') == 'run_result'][-1]
    assert run_result.get('image', '').endswith('run-1-stop.png')


def test_run_logged_unwritable_mid_run_stops_input(tmp_path: Path) -> None:
    game = lucia_full_game()
    store = make_store(tmp_path)
    calls = {'n': 0}
    clicks_at_failure: list[int] = []

    def fsync(fd: int) -> None:
        calls['n'] += 1
        if calls['n'] == 25:
            clicks_at_failure.append(len(game.clicks))
            raise OSError('disk full')
        os.fsync(fd)

    summary = run_logged(
        game.ports(), PROFILES, store, base_dir=tmp_path, run_id='run-1',
        navigate=fake_navigate(), fsync_fn=fsync,
    )
    assert clicks_at_failure, 'fsync 没有真的失败'
    assert len(game.clicks) == clicks_at_failure[0]  # 失败后再没有任何输入进游戏
    assert summary.results[-1].status is ReasonCode.RUNLOG_UNWRITABLE


def test_run_logged_unwritable_from_start_touches_nothing(tmp_path: Path) -> None:
    blocker = tmp_path / 'blocker'
    blocker.write_text('x')
    game = lucia_full_game()
    store = make_store(tmp_path)
    summary = run_logged(
        game.ports(), PROFILES, store, base_dir=blocker, run_id='run-1', navigate=fake_navigate(),
    )
    assert summary.results[-1].status is ReasonCode.RUNLOG_UNWRITABLE
    assert game.screenshot_count == 0
    assert game.clicks == []


# ---------------------------------------------------------------- resume 决策表


def verdict_for(tmp_path: Path, rows: list[tuple[str, dict]], observe, store: QuestProgressStore,
                corrupt_tail: bool) -> object:
    path = write_log(quest_run_path(tmp_path, 'old-run'), 'old-run', rows, corrupt_tail)
    return plan_resume(read_run(path), PROFILES, store, observe)


def explode_observe():
    raise AssertionError('这行决策不该读画面')


@pytest.mark.parametrize('corrupt_tail', [False, True])
def test_resume_pulse_remeasure(tmp_path: Path, corrupt_tail: bool) -> None:
    store = make_store(tmp_path)
    rows = [intent_row(1, input='joystick', intent_kind='pulse', params=[0.5, 0.0, 0.4, 0.1])]
    verdict = verdict_for(tmp_path, rows, explode_observe, store, corrupt_tail)
    assert verdict.action is ResumeAction.CONTINUE
    assert verdict.note == 'remeasure'


@pytest.mark.parametrize('corrupt_tail', [False, True])
def test_resume_advance_reobserve(tmp_path: Path, corrupt_tail: bool) -> None:
    store = make_store(tmp_path)
    rows = [intent_row(1, intent_kind='advance', screen='dialogue', x=1543, y=977)]
    verdict = verdict_for(tmp_path, rows, explode_observe, store, corrupt_tail)
    assert verdict.action is ResumeAction.CONTINUE
    assert verdict.note == 'reobserve'


def _l06_options() -> list[str]:
    obs = build_observation(frame('L06_choice_single_option_a.png'), ocr('lucia/dlg03.json'))
    assert classify(obs)[0] is QuestScreen.CHOICE
    return [item.text for item in choice_options(obs)]


@pytest.mark.parametrize('corrupt_tail', [False, True])
def test_resume_click_option_same_screen_unacknowledged(tmp_path: Path, corrupt_tail: bool) -> None:
    store = make_store(tmp_path)
    options = _l06_options()
    rows = [intent_row(
        1, intent_kind='click_option', screen='choice', x=1530, y=650,
        text='我们大城市是这样的', options=options,
        character_id='lucia', event_id='lucia_special_recipe',
    )]
    observe = observe_of('L06_choice_single_option_a.png', 'lucia/dlg03.json')
    verdict = verdict_for(tmp_path, rows, observe, store, corrupt_tail)
    assert verdict.action is ResumeAction.STOP
    assert verdict.reason is ReasonCode.UNACKNOWLEDGED_CLICK


@pytest.mark.parametrize('corrupt_tail', [False, True])
def test_resume_click_option_anchor_matched(tmp_path: Path, corrupt_tail: bool) -> None:
    store = make_store(tmp_path)
    store.mark_pending('lucia', 'lucia_special_recipe', LUCIA.card_title)
    store.mark_in_progress('lucia', 'lucia_special_recipe')
    rows = [intent_row(
        1, intent_kind='click_option', screen='choice', x=1530, y=650,
        text='我们大城市是这样的', options=['我们大城市是这样的'],
        character_id='lucia', event_id='lucia_special_recipe',
    )]
    # 画面已经进入对话（点击生效了）⇒ 按答案文字锚定步骤
    obs = build_observation(synth_advance_frame('x'), jsonl_ocr('lucia', 1))
    assert classify(obs)[0] is QuestScreen.DIALOGUE
    verdict = verdict_for(tmp_path, rows, lambda: obs, store, corrupt_tail)
    assert verdict.action is ResumeAction.CONTINUE
    assert verdict.note == 'anchor_matched:opening_big_city'
    record = store.get('lucia', 'lucia_special_recipe')
    assert 'opening_big_city' in record.stage


@pytest.mark.parametrize('corrupt_tail', [False, True])
def test_resume_click_option_unknown_choice(tmp_path: Path, corrupt_tail: bool) -> None:
    store = make_store(tmp_path)
    store.mark_pending('lucia', 'lucia_special_recipe', LUCIA.card_title)
    store.mark_in_progress('lucia', 'lucia_special_recipe')
    rows = [intent_row(
        1, intent_kind='click_option', screen='choice', x=1530, y=650,
        text='完全不搭界的答案', options=['完全不搭界的答案'],
        character_id='lucia', event_id='lucia_special_recipe',
    )]
    obs = build_observation(synth_advance_frame('x'), jsonl_ocr('lucia', 1))
    verdict = verdict_for(tmp_path, rows, lambda: obs, store, corrupt_tail)
    assert verdict.action is ResumeAction.STOP
    assert verdict.reason is ReasonCode.UNKNOWN_CHOICE


@pytest.mark.parametrize('corrupt_tail', [False, True])
def test_resume_invite_marks_in_progress(tmp_path: Path, corrupt_tail: bool) -> None:
    store = make_store(tmp_path)
    store.mark_pending('lucia', 'lucia_special_recipe', LUCIA.card_title)
    rows = [intent_row(1, intent_kind='invite_confirm', screen='invite_confirm', x=1149, y=648)]
    observe = observe_of('L05_world_hud_accompany_label_arrows.png', 'lucia/trans01.json')
    verdict = verdict_for(tmp_path, rows, observe, store, corrupt_tail)
    assert verdict.action is ResumeAction.CONTINUE
    assert verdict.note == 'marked_in_progress'
    assert store.state('lucia', 'lucia_special_recipe') is LockState.IN_PROGRESS
    assert verdict.character_id == 'lucia'


@pytest.mark.parametrize('corrupt_tail', [False, True])
def test_resume_invite_wrong_screen_stops(tmp_path: Path, corrupt_tail: bool) -> None:
    store = make_store(tmp_path)
    rows = [intent_row(1, intent_kind='invite', screen='card', x=1154, y=766)]
    # 还停在通讯录/卡片/loading 等 ⇒ 可能邀约已发出，停手
    observe = observe_of('L02_contacts_card_lucia_todo.png', 'lucia/contacts.json')
    verdict = verdict_for(tmp_path, rows, observe, store, corrupt_tail)
    assert verdict.action is ResumeAction.STOP
    assert verdict.reason is ReasonCode.POSSIBLE_PRIOR_INVITE


def test_resume_invite_already_in_progress_continues(tmp_path: Path) -> None:
    store = make_store(tmp_path)
    store.mark_pending('lucia', 'lucia_special_recipe', LUCIA.card_title)
    store.mark_in_progress('lucia', 'lucia_special_recipe')
    rows = [intent_row(1, intent_kind='invite', screen='card', x=1154, y=766)]
    observe = observe_of('L05_world_hud_accompany_label_arrows.png', 'lucia/trans01.json')
    verdict = verdict_for(tmp_path, rows, observe, store, False)
    assert verdict.action is ResumeAction.CONTINUE
    assert verdict.note == 'already_in_progress'


@pytest.mark.parametrize('corrupt_tail', [False, True])
def test_resume_interact_table(tmp_path: Path, corrupt_tail: bool) -> None:
    store = make_store(tmp_path)
    rows = [intent_row(1, intent_kind='interact', screen='world_companion', x=1577, y=803, label='interact')]
    # 对话画面 ⇒ 点击生效，继续
    obs = build_observation(synth_advance_frame('x'), jsonl_ocr('lucia', 1))
    verdict = verdict_for(tmp_path / 'a', rows, lambda: obs, store, corrupt_tail)
    assert verdict.action is ResumeAction.CONTINUE
    # 还在世界 ⇒ 点击没生效
    store2 = make_store(tmp_path / 'b')
    observe = observe_of('L05_world_hud_accompany_label_arrows.png', 'lucia/trans01.json')
    verdict = verdict_for(tmp_path / 'b', rows, observe, store2, corrupt_tail)
    assert verdict.action is ResumeAction.STOP
    assert verdict.reason is ReasonCode.INTERACT_NO_EFFECT
    # 别的画面 ⇒ 意外
    store3 = make_store(tmp_path / 'c')
    observe = observe_of('L02_contacts_card_lucia_todo.png', 'lucia/contacts.json')
    verdict = verdict_for(tmp_path / 'c', rows, observe, store3, corrupt_tail)
    assert verdict.action is ResumeAction.STOP
    assert verdict.reason is ReasonCode.UNEXPECTED_SCREEN


@pytest.mark.parametrize('corrupt_tail', [False, True])
def test_resume_exit_confirm_table(tmp_path: Path, corrupt_tail: bool) -> None:
    rows = [intent_row(1, intent_kind='exit_confirm', screen='exit_confirm', x=1149, y=648, label='exit_confirm')]
    # 确认框还在 ⇒ 未确认点击
    exit_scenes = lucia_exit_scenes()
    obs = build_observation(*exit_scenes['exit_confirm'])
    assert classify(obs)[0] is QuestScreen.EXIT_CONFIRM
    verdict = verdict_for(tmp_path / 'a', rows, lambda: obs, make_store(tmp_path / 'a'), corrupt_tail)
    assert verdict.action is ResumeAction.STOP
    assert verdict.reason is ReasonCode.UNACKNOWLEDGED_CLICK
    # loading ⇒ 生效，继续走退出规则
    obs = build_observation(frame('N14_loading_after_exit_confirm.png'), ocr('nangong/exit_final.json'))
    assert classify(obs)[0] is QuestScreen.LOADING
    verdict = verdict_for(tmp_path / 'b', rows, lambda: obs, make_store(tmp_path / 'b'), corrupt_tail)
    assert verdict.action is ResumeAction.CONTINUE
    assert verdict.note == 'apply_exit_rule'
    # 普通世界 ⇒ 同样适用
    obs = build_observation(frame('L01_world_normal_before_open.png'), ocr('lucia/start.json'))
    assert classify(obs)[0] is QuestScreen.WORLD_PLAIN
    verdict = verdict_for(tmp_path / 'c', rows, lambda: obs, make_store(tmp_path / 'c'), corrupt_tail)
    assert verdict.action is ResumeAction.CONTINUE
    # 其他画面 ⇒ 意外
    other = build_observation(synth_advance_frame('x'), jsonl_ocr('lucia', 1))
    verdict = verdict_for(tmp_path / 'd', rows, lambda: other, make_store(tmp_path / 'd'), corrupt_tail)
    assert verdict.action is ResumeAction.STOP
    assert verdict.reason is ReasonCode.UNEXPECTED_SCREEN


@pytest.mark.parametrize('corrupt_tail', [False, True])
def test_resume_exit_step_table(tmp_path: Path, corrupt_tail: bool) -> None:
    rows = [intent_row(1, intent_kind='exit_step', screen='world_free', x=362, y=71, label='exit_hud')]
    # 画面没变 ⇒ 未确认点击
    obs = build_observation(frame('L11_world_free_companion.png'), ocr('lucia/dlg23.json'))
    assert classify(obs)[0] is QuestScreen.WORLD_FREE
    verdict = verdict_for(tmp_path / 'a', rows, lambda: obs, make_store(tmp_path / 'a'), corrupt_tail)
    assert verdict.action is ResumeAction.STOP
    assert verdict.reason is ReasonCode.UNACKNOWLEDGED_CLICK
    # 画面变了 ⇒ 生效，继续
    exit_scenes = lucia_exit_scenes()
    obs2 = build_observation(*exit_scenes['exit_panel'])
    verdict = verdict_for(tmp_path / 'b', rows, lambda: obs2, make_store(tmp_path / 'b'), corrupt_tail)
    assert verdict.action is ResumeAction.CONTINUE
    assert verdict.note == 'reobserve'


# ---------------------------------------------------------------- resume 负例与杂项


def test_resume_progress_unreadable(tmp_path: Path) -> None:
    path = tmp_path / 'quest_progress.json'
    path.write_text('不是 json', encoding='utf-8')
    store = QuestProgressStore(path)
    assert store.load_error
    rows = [intent_row(1, intent_kind='advance', screen='dialogue')]
    verdict = verdict_for(tmp_path, rows, explode_observe, store, False)
    assert verdict.action is ResumeAction.STOP
    assert verdict.reason is ReasonCode.PROGRESS_UNREADABLE


def test_resume_log_store_contradiction(tmp_path: Path) -> None:
    store = make_store(tmp_path)  # store 里完全没有这把锁
    rows = [
        ('checkpoint', {
            'character_id': 'lucia', 'event_id': 'lucia_special_recipe',
            'state': 'main', 'completed': ['opening_big_city'], 'main_done': False, 'trust_seen': False,
        }),
        intent_row(2, intent_kind='advance', screen='dialogue'),
    ]
    verdict = verdict_for(tmp_path, rows, explode_observe, store, False)
    assert verdict.action is ResumeAction.STOP
    assert verdict.reason is ReasonCode.PROGRESS_UNREADABLE


def test_resume_legacy_lines_ignored(tmp_path: Path) -> None:
    store = make_store(tmp_path)
    path = write_log(quest_run_path(tmp_path, 'old-run'), 'old-run', [
        intent_row(1, intent_kind='advance', screen='dialogue'),
        ('result', {'intent_id': 1, 'ok': True, 'ack': 'screen_changed'}),
    ])
    with open(path, 'ab') as file:
        file.write((json.dumps({'flow': 'legacy', 'kind': 'intent', 'intent_id': 99}) + '\n').encode())
    verdict = plan_resume(read_run(path), PROFILES, store, explode_observe)
    assert verdict.action is ResumeAction.CONTINUE
    assert verdict.note == 'no_unresolved_intent'


def test_resume_no_unresolved_intent_tail_note(tmp_path: Path) -> None:
    store = make_store(tmp_path)
    rows = [
        intent_row(1, intent_kind='advance', screen='dialogue'),
        ('result', {'intent_id': 1, 'ok': True, 'ack': 'screen_changed'}),
    ]
    verdict = verdict_for(tmp_path, rows, explode_observe, store, True)
    assert verdict.action is ResumeAction.CONTINUE
    assert 'tail_corrupt' in verdict.note


# ---------------------------------------------------------------- 崩溃矩阵


class Crash(BaseException):
    """模拟进程在 click 前后猝死。"""


def _run1_crash(base_dir: Path, game: ScriptedGame, k: int, mode: str) -> list[tuple[str, int, int]]:
    """第一次运行：第 k 次点击 'before'/'after' 崩溃。返回 run1 实际应用的 (scene,x,y)。"""
    store = QuestProgressStore(base_dir / 'quest_progress.json')
    applied: list[tuple[str, int, int]] = []
    original_click = game.click
    count = {'n': 0}

    def crashing_click(x: int, y: int, wait: float = 0.0) -> bool:
        index = count['n']
        count['n'] += 1
        if index == k and mode == 'before':
            raise Crash()
        scene = game.scene
        # 只记真正命中转移矩形的点击：没接线的点击在 harness 里无效果，
        # resume 后靠画面重观察决策，重点它是正确行为（真实游戏里也靠屏幕区分）
        hit = any(
            rect[0] <= x <= rect[2] and rect[1] <= y <= rect[3]
            for rect, _target in game.transitions.get(scene, [])
        )
        result = original_click(x, y, wait)
        if hit:
            applied.append((scene, x, y))
        if index == k and mode == 'after':
            raise Crash()
        return result

    game.click = crashing_click
    try:
        run_logged(game.ports(), PROFILES, store, base_dir=base_dir, run_id='run-1', navigate=fake_navigate())
    except Crash:
        pass
    else:
        raise AssertionError(f'k={k} mode={mode} 没有崩溃')
    game.click = original_click
    return applied


def _run2_resume(base_dir: Path, game: ScriptedGame) -> tuple[list, list[tuple[str, int, int]]]:
    """模拟重启：同文件重开 store，新 run_id 再跑。返回 (statuses, run2 clicks)。"""
    store = QuestProgressStore(base_dir / 'quest_progress.json')
    clicks2: list[tuple[str, int, int]] = []
    original_click = game.click

    def tracking_click(x: int, y: int, wait: float = 0.0) -> bool:
        scene = game.scene
        result = original_click(x, y, wait)
        clicks2.append((scene, x, y))
        return result

    game.click = tracking_click
    summary = run_logged(game.ports(), PROFILES, store, base_dir=base_dir, run_id='run-2', navigate=fake_navigate())
    game.click = original_click
    return [r.status for r in summary.results], clicks2


def _valid_final(status: ReasonCode) -> bool:
    if status in (ReasonCode.COMPLETED, ReasonCode.PENDING_VERIFY):
        return True
    return status in REASON_GROUPS  # 任何落表的停手/结果码都算正常收尾，关键是不挂死不崩溃


def test_crash_matrix_no_double_click(tmp_path: Path) -> None:
    # 先干净跑一次测出总点击数
    probe_dir = tmp_path / 'probe'
    probe_dir.mkdir()
    probe_game = lucia_full_game()
    run_logged(
        probe_game.ports(), PROFILES, QuestProgressStore(probe_dir / 'quest_progress.json'),
        base_dir=probe_dir, run_id='probe', navigate=fake_navigate(),
    )
    total = len(probe_game.clicks)
    assert total >= 10

    seen_statuses: set[ReasonCode] = set()
    repeats: list[str] = []
    failures: list[str] = []
    for k in range(total):
        for mode in ('before', 'after'):
            case_dir = tmp_path / f'case_{k}_{mode}'
            case_dir.mkdir()
            game = lucia_full_game()
            applied = _run1_crash(case_dir, game, k, mode)
            try:
                statuses, clicks2 = _run2_resume(case_dir, game)
            except Exception as exc:  # noqa: BLE001
                failures.append(f'k={k} {mode}: {type(exc).__name__} {exc}')
                continue
            # (i) 没有异常;(iii) 收尾状态全部落表
            if not statuses or not all(_valid_final(s) for s in statuses):
                failures.append(f'k={k} {mode}: 收尾状态异常 {statuses}')
            seen_statuses.update(statuses)
            # (ii) after 模式:run2 不得重复 run1 同画面已应用的点击
            if mode == 'after':
                overlap = set(clicks2) & set(applied)
                if overlap:
                    repeats.append(f'k={k}: {sorted(overlap)[:3]}')
    assert failures == []
    assert repeats == []
    # (iv) 矩阵里至少出现一次表格预期的停手码
    assert ReasonCode.POSSIBLE_PRIOR_INVITE in seen_statuses
    assert ReasonCode.UNACKNOWLEDGED_CLICK in seen_statuses


# ---------------------------------------------------------------- Phase 8 dry-run/probe 行


def test_run_logged_dry_run_intent_result_and_no_resume(tmp_path: Path) -> None:
    from knock_knock_mac.quest.runner import QuestConfig

    game = lucia_full_game()
    store = make_store(tmp_path)
    summary = run_logged(
        game.ports(), PROFILES, store,
        base_dir=tmp_path, run_id='dry-1',
        config=QuestConfig(dry_run=True), navigate=fake_navigate(),
    )
    assert summary.results[0].status is ReasonCode.DRY_RUN
    assert game.clicks == [] and game.joystick_calls == []
    path = quest_run_path(tmp_path, 'dry-1')
    rows = read_run(path).events
    intents = [row for row in rows if row.get('kind') == 'intent']
    assert len(intents) == 1
    assert intents[0]['input'] == 'none'
    assert intents[0]['intent_kind'] == 'other'
    assert intents[0]['dry_run'] is True
    assert intents[0]['label'] == 'dry_run_first_input'
    results = [row for row in rows if row.get('kind') == 'result']
    assert any(row.get('intent_id') == intents[0]['intent_id'] and row.get('ack') == 'dry_run' for row in results)
    assert any(row.get('kind') == 'run_result' for row in rows)
    assert find_resume_source(tmp_path) is None
    disk = summarize(path)
    assert disk.dry_run is True
    assert disk.results[0].status is ReasonCode.DRY_RUN


def test_run_logged_probe_rows_and_no_resume(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import knock_knock_mac.quest.probe as probe_module
    from knock_knock_mac.quest.observer import QuestObservation
    from knock_knock_mac.quest.runner import QuestConfig

    cheap_obs = QuestObservation((), (), None, None, None, False)
    monkeypatch.setattr(probe_module, 'build_observation', lambda frame_obj, ocr_obj: cheap_obs)
    monkeypatch.setattr(probe_module, 'camera_heading', lambda frame_obj: None)
    monkeypatch.setattr(probe_module, 'find_marker', lambda frame_obj: None)
    monkeypatch.setattr(probe_module, 'measure', lambda a, b: (_ for _ in ()).throw(ValueError('synthetic')))

    game = lucia_full_game()
    store = make_store(tmp_path)
    summary = run_logged(
        game.ports(), PROFILES, store,
        base_dir=tmp_path, run_id='probe-1',
        config=QuestConfig(perception_probe=True), navigate=fake_navigate(),
    )
    assert summary.results[0].status is ReasonCode.DRY_RUN
    assert game.clicks == [] and game.joystick_calls == []
    rows = read_run(quest_run_path(tmp_path, 'probe-1')).events
    probes = [row for row in rows if row.get('kind') == 'probe']
    assert len(probes) == 300
    assert probes[0]['n'] == 1
    assert {'n', 't', 'screen', 'heading', 'marker', 'shift'} <= set(probes[0])
    assert find_resume_source(tmp_path) is None
    disk = summarize(quest_run_path(tmp_path, 'probe-1'))
    assert disk.perception_probe is True


def test_probe_rows_and_none_intent_do_not_change_resume(tmp_path: Path) -> None:
    path = quest_run_path(tmp_path, 'resume-1')
    rows = [
        ('probe', {'n': 1, 't': 0.0, 'screen': 'unknown', 'heading': None, 'marker': None, 'shift': None}),
        intent_row(1, input='none', intent_kind='other', dry_run=True, label='dry_run_first_input'),
        ('result', {'intent_id': 1, 'ok': True, 'ack': 'dry_run'}),
    ]
    write_log(path, 'resume-1', rows)
    store = make_store(tmp_path)
    verdict = plan_resume(read_run(path), PROFILES, store, lambda: (_ for _ in ()).throw(AssertionError('不应观察')))
    assert verdict.action is ResumeAction.CONTINUE


def test_wrap_ports_hold_row_shape(tmp_path: Path) -> None:
    """hold 输入在日志里 input='hold' 且带 hold_s；intent 先于输入落盘。"""
    import numpy as np

    from knock_knock_mac.quest.runlog import QuestRunLog

    calls: list[tuple] = []
    frame = np.zeros((1080, 1920, 3), dtype=np.uint8)
    log_handle = QuestRunLog(tmp_path, 'hold-run')
    log_handle.start(dry_run=False)
    seen: list[str] = []

    def hold_port(x: int, y: int, seconds: float) -> bool:
        events = read_run(log_handle.path).events
        intents = [e for e in events if e.get('kind') == 'intent']
        if not intents or intents[-1].get('input') != 'hold':
            seen.append('missing intent before input')
        calls.append((x, y, seconds))
        return True

    ports = QuestPorts(
        screenshot=lambda: frame,
        ocr=lambda f, rect=None: {'ocr_texts': []},
        click=lambda x, y, wait=0.0: True,
        hold=hold_port,
        sleep=lambda s: None,
        is_stopped=lambda: False,
        now=lambda: 0.0,
    )
    wrapped = log_handle.wrap_ports(ports)
    assert wrapped.hold is not None
    assert wrapped.hold(1746, 77, 1.5) is True
    assert calls == [(1746, 77, 1.5)]
    assert seen == []
    frame[0, 0] = (255, 255, 255)  # 画面变化 -> 下一次截图补写 ack result
    wrapped.screenshot()

    events = read_run(log_handle.path).events
    intents = [e for e in events if e.get('kind') == 'intent' and e.get('input') == 'hold']
    assert len(intents) == 1
    assert intents[0]['hold_s'] == 1.5
    assert intents[0]['x'] == 1746 and intents[0]['y'] == 77
    results = [e for e in events if e.get('kind') == 'result' and e.get('intent_id') == intents[0]['intent_id']]
    assert results


def test_wrap_ports_without_hold_passes_none(tmp_path: Path) -> None:
    import numpy as np

    from knock_knock_mac.quest.runlog import QuestRunLog

    frame = np.zeros((1080, 1920, 3), dtype=np.uint8)
    log_handle = QuestRunLog(tmp_path, 'nohold-run')
    log_handle.start(dry_run=False)
    ports = QuestPorts(
        screenshot=lambda: frame,
        ocr=lambda f, rect=None: {'ocr_texts': []},
        click=lambda x, y, wait=0.0: True,
        sleep=lambda s: None,
        is_stopped=lambda: False,
        now=lambda: 0.0,
    )
    wrapped = log_handle.wrap_ports(ports)
    assert wrapped.hold is None
