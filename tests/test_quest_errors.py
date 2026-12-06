"""同伴任务原因码表双向完整性测试。"""
from __future__ import annotations

import ast
from pathlib import Path

from knock_knock_mac.quest.errors import REASON_GROUPS, RESERVED_REASONS, ReasonCode

PENDING_EMITTERS: dict[ReasonCode, int] = {}


def reason_references(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding='utf-8'))
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == 'ReasonCode':
            found.add(node.attr)
    return found


def production_reasons() -> set[ReasonCode]:
    root = Path(__file__).parent.parent
    files = list((root / 'knock_knock_mac' / 'quest').glob('*.py')) + [root / 'knock_knock_mac' / 'app.py']
    names: set[str] = set()
    for path in files:
        if path.name == 'errors.py':
            continue
        names.update(reason_references(path))
    return {getattr(ReasonCode, name) for name in names}


def test_error_table_covers_enum_exactly() -> None:
    assert set(REASON_GROUPS) == set(ReasonCode)
    assert len(REASON_GROUPS) == len(ReasonCode)


def test_reserved_set_is_exact_for_v1() -> None:
    assert RESERVED_REASONS == frozenset({ReasonCode.CLOSED_EXPIRED, ReasonCode.IMPORTED_PROFILE})


def test_reason_emitters_pending_reserved_are_bidirectionally_complete() -> None:
    emitted = production_reasons()
    assert emitted <= set(ReasonCode)
    pending = set(PENDING_EMITTERS)
    assert not emitted & pending
    assert not emitted & set(RESERVED_REASONS)
    assert not pending & set(RESERVED_REASONS)
    assert emitted | pending | set(RESERVED_REASONS) == set(ReasonCode)
    assert set(PENDING_EMITTERS.values()) <= {4, 5, 6, 7}


def test_current_phase_two_emitters_are_present() -> None:
    emitted = production_reasons()
    assert {
        ReasonCode.PROFILE_INVALID,
        ReasonCode.UNKNOWN_CHOICE,
        ReasonCode.UNKNOWN_SINGLE_OPTION,
        ReasonCode.UNVERIFIED_STEP,
        ReasonCode.CONSUME_TEXT,
        ReasonCode.CONFIRM_NAME_MISMATCH,
        ReasonCode.EXIT_NAME_MISMATCH,
        ReasonCode.FORBIDDEN_SCREEN,
        ReasonCode.INPUT_FAILED,
    } <= emitted


def test_close_expired_calls_only_in_progress_and_tests() -> None:
    root = Path(__file__).parent.parent
    callers: list[str] = []
    for path in list((root / 'knock_knock_mac').rglob('*.py')) + list((root / 'tests').glob('test_quest_*.py')):
        tree = ast.parse(path.read_text(encoding='utf-8'))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == 'close_expired':
                callers.append(path.relative_to(root).as_posix())
    assert set(callers) <= {'tests/test_quest_progress.py'}

def test_phase_four_emitters_present() -> None:
    emitted = production_reasons()
    expected = {
        ReasonCode.PULSE_NOT_MOVED,
        ReasonCode.SHIFT_AMBIGUOUS,
        ReasonCode.PULSE_BLOCKED,
        ReasonCode.FOCUS_PLAIN,
        ReasonCode.WAIT_NPC_SCRIPTED,
        ReasonCode.WAIT_HEADING,
        ReasonCode.LEVEL_MISMATCH,
        ReasonCode.BLOCKED,
        ReasonCode.NO_NET_PROGRESS,
        ReasonCode.LOST_TARGET,
        ReasonCode.FOCUS_EXHAUSTED,
        ReasonCode.HEADING_UNREADABLE,
        ReasonCode.TIMEOUT_NAV,
        ReasonCode.USER_STOP,
        ReasonCode.UNSAFE_SCREEN,
        ReasonCode.INPUT_FAILED,
    }
    assert expected <= emitted
    assert not expected & set(PENDING_EMITTERS)


def test_phase_five_emitters_present() -> None:
    emitted = production_reasons()
    expected = {
        ReasonCode.WAIT_LOADING,
        ReasonCode.TIMEOUT_LOADING,
        ReasonCode.INTERTITLE_MISMATCH,
        ReasonCode.OTHER_COMPANION_ACTIVE,
        ReasonCode.CARD_MISMATCH,
        ReasonCode.LIST_SCROLL_UNVERIFIED,
        ReasonCode.POSSIBLE_PRIOR_INVITE,
        ReasonCode.ALREADY_COMPLETED,
        ReasonCode.AWAITING_DONE,
        ReasonCode.SKIPPED_NO_PROFILE,
        ReasonCode.NO_PENDING_CARD,
        ReasonCode.MAX_QUESTS_REACHED,
        ReasonCode.LIST_TRUNCATED,
        ReasonCode.UNEXPECTED_SCREEN,
        ReasonCode.UNACKNOWLEDGED_CLICK,
        ReasonCode.COMPANION_UNKNOWN,
        ReasonCode.PROGRESS_UNREADABLE,
    }
    assert expected <= emitted
    assert not expected & set(PENDING_EMITTERS)


def test_phase_six_emitters_present() -> None:
    emitted = production_reasons()
    expected = {
        ReasonCode.WAIT_TRACKER,
        ReasonCode.WAIT_TOAST,
        ReasonCode.INTERACT_NO_EFFECT,
        ReasonCode.DIALOGUE_OWNER_UNKNOWN,
        ReasonCode.TIMEOUT_TRACKER,
        ReasonCode.TIMEOUT_RUN,
        ReasonCode.MAX_STEPS,
        ReasonCode.COMPLETED,
        ReasonCode.PENDING_VERIFY,
        ReasonCode.TRUST_NOT_OBSERVED,
        ReasonCode.CONFIG_CONFLICT,
        ReasonCode.DRY_RUN,
    }
    assert expected <= emitted
    assert not expected & set(PENDING_EMITTERS)


def test_no_direct_ports_click_in_quest_modules() -> None:
    """quest 包里除 guard.py 外一律不准直接调 ports.click。"""
    root = Path(__file__).parent.parent / 'knock_knock_mac' / 'quest'
    offenders: list[str] = []
    for path in root.glob('*.py'):
        if path.name == 'guard.py':
            continue
        tree = ast.parse(path.read_text(encoding='utf-8'))
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == 'click'
                and isinstance(node.func.value, ast.Attribute)
                and node.func.value.attr == 'ports'
            ):
                offenders.append(f'{path.name}:{node.lineno}')
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == 'click'
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id == 'ports'
            ):
                offenders.append(f'{path.name}:{node.lineno}')
    assert offenders == []


def test_phase_seven_emitters_present() -> None:
    emitted = production_reasons()
    expected = {
        ReasonCode.RUNLOG_UNWRITABLE,
    }
    assert expected <= emitted
    assert not expected & set(PENDING_EMITTERS)
