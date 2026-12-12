"""信赖邀约纯决策测试：档案别名、邀约目标双重核对、日程分类、开局决策、对话决策。

无任何 OD/cv2/numpy 依赖，任意 python + pytest 可跑。
"""
from __future__ import annotations

import dataclasses

import pytest

from knock_knock_mac.trust.decisions import (
    EncounterAction,
    ScreenKind,
    EncounterObservation,
    OcrItem,
    ScheduleEntry,
    ScheduleObservation,
    ScheduleState,
    StartAction,
    choose_unique,
    classify_schedule,
    decide_encounter,
    decide_invite,
    decide_start,
    match_contact_rows,
    verify_invite_target,
)
from knock_knock_mac.trust.profiles import (
    ANTON,
    BEN,
    BEN_LUMINA_SQUARE,
    PROFILES,
    ContactName,
    Source,
    Step,
    get_profile,
)
from knock_knock_mac.trust.progress import AppointmentRecord, Stage
from knock_knock_mac.trust.textnorm import contains, equals, normalize


def opt(text: str, x: int = 1600, y: int = 600) -> OcrItem:
    return OcrItem(text=text, x=x, y=y)


def entry(character: str, title: str, time_text: str = '上午') -> ScheduleEntry:
    return ScheduleEntry(character=character, title=title, time_text=time_text)


def encounter_obs(
    options=(),
    dialogue_visible=True,
    terminal_texts=(),
    trust=False,
    prompt_texts=(),
    screen_kind=ScreenKind.ENCOUNTER_DIALOGUE,
) -> EncounterObservation:
    return EncounterObservation(
        dialogue_visible=dialogue_visible,
        options=tuple(options),
        terminal_texts=tuple(terminal_texts),
        trust_increase_seen=trust,
        prompt_texts=tuple(prompt_texts),
        screen_kind=screen_kind,
    )


# ─── textnorm ───────────────────────────────────────────────


class TestTextNorm:
    def test_whitespace_and_quotes(self) -> None:
        assert normalize(' 最近在听「自由蓝调」… ') == '最近在听自由蓝调'

    def test_middle_dots_between_chars_dropped(self) -> None:
        assert normalize('本·比格') == normalize('本・比格') == normalize('本 · 比格')

    def test_trailing_dot_kept_so_short_alias_not_matched(self) -> None:
        # '本·' 的 · 不在两个字之间，归一化后保留 → 不等于 '本'
        assert normalize('本·') != normalize('本')

    def test_punctuation(self) -> None:
        assert normalize('去「吟游唱针」听唱片吧') == normalize('去吟游唱针听唱片吧')

    def test_contains_empty_needle_false(self) -> None:
        assert contains('abc', '') is False
        assert contains('abc', '。。。') is False

    def test_lowercase(self) -> None:
        assert equals('ABC', 'abc') is True


# ─── 档案形状与别名 ─────────────────────────────────────────


class TestProfiles:
    def test_lookup(self) -> None:
        assert get_profile('needle_caviar_can') is BEN
        assert get_profile('full_metal_soundwave') is ANTON
        assert get_profile('不存在') is None

    def test_contacts_have_source_and_origin(self) -> None:
        for profile in PROFILES.values():
            assert profile.contacts
            for c in profile.contacts:
                assert isinstance(c, ContactName)
                assert c.text and c.origin
        # contact_names 属性保持向后兼容
        assert '本' in BEN.contact_names
        assert '本·比格' in BEN.contact_names
        assert '安东' in ANTON.contact_names
        assert '安东·伊万诺夫' in ANTON.contact_names

    def test_od_agent_alias_labelled(self) -> None:
        ben_od = [c for c in BEN.contacts if c.text == '本']
        assert len(ben_od) == 1 and ben_od[0].source == Source.OD_AGENT
        anton_od = [c for c in ANTON.contacts if c.text == '安东']
        assert len(anton_od) == 1 and anton_od[0].source == Source.OD_AGENT

    def test_aliases_unique_per_character_across_profiles(self) -> None:
        # 同一角色的多个事件可以共享别名；不同角色之间绝不许撞别名
        seen: dict[str, str] = {}
        for event_id, profile in PROFILES.items():
            for c in profile.contacts:
                n = normalize(c.text)
                if n in seen:
                    assert seen[n] == profile.character_id, \
                        f'别名 {c.text} 同时属于 {seen[n]} 与 {profile.character_id}'
                seen[n] = profile.character_id

    def test_steps_shape(self) -> None:
        fb = BEN.steps[2]
        assert fb.answers == ('自由蓝调',) and fb.required is True
        assert BEN.steps[0].answers == () and BEN.steps[0].required is False
        assert BEN.steps[0].source == Source.UNKNOWN  # 中性步骤无证据
        tex = ANTON.steps[0]
        assert tex.answers == ('震撼人心的质感',) and tex.required is True
        # 真实档案没有 prompt 锚点（未实拍）
        for p in (BEN, ANTON):
            for s in p.steps:
                assert s.prompt_anchors == ()

    def test_ben_terminal_unverified(self) -> None:
        assert BEN.terminal_anchors == ()
        assert BEN.steps_verified is False


# ─── 联系人匹配（等长归一，绝不子串） ────────────────────────


class TestContactMatch:
    @pytest.mark.parametrize('good', ['本', '本·比格', '本 · 比格', '本・比格'])
    def test_ben_aliases_match(self, good: str) -> None:
        assert match_contact_rows(BEN, [opt(good)]) is not None

    def test_anton_short_alias_matches(self) -> None:
        assert match_contact_rows(ANTON, [opt('安东')]) is not None

    @pytest.mark.parametrize('bad', ['本田', 'XX本·比格', '本人', '安东尼', '本·', '', 'Ben', '本·比'])
    def test_non_matches(self, bad: str) -> None:
        assert match_contact_rows(BEN, [opt(bad)]) is None
        assert match_contact_rows(ANTON, [opt(bad)]) is None

    def test_zero_or_two_rows_none(self) -> None:
        assert match_contact_rows(BEN, []) is None
        assert match_contact_rows(BEN, [opt('本'), opt('本·比格')]) is None


# ─── 邀约目标双重核对 ───────────────────────────────────────


class TestVerifyInviteTarget:
    def test_row_none_not_ok(self) -> None:
        check = verify_invite_target(BEN, None, ['本'])
        assert check.ok is False
        assert check.reason == 'row_mismatch'

    def test_row_text_must_equal_own_alias(self) -> None:
        # 复现的误放行：行文字是安东、卡片是本，不能发
        check = verify_invite_target(BEN, opt('安东'), ['本'])
        assert check.ok is False
        assert check.reason == 'row_mismatch'

    def test_row_short_card_long_ok(self) -> None:
        assert verify_invite_target(BEN, opt('本'), ['本·比格']).ok is True

    def test_row_long_card_short_ok(self) -> None:
        assert verify_invite_target(BEN, opt('本·比格'), ['本']).ok is True

    def test_same_character_second_event_never_conflicts(self) -> None:
        # SYNTHETIC 第二个本事件（测试编造 event_id/标题）：同角色不构成跨档案冲突
        second_ben = dataclasses.replace(
            BEN, event_id='synthetic_second_ben_event', title='<SYNTHETIC>',
        )
        profiles = list(PROFILES.values()) + [second_ben]
        check = verify_invite_target(BEN, opt('本'), ['本'], profiles=profiles)
        assert check.ok is True
        # 但卡片写着别的角色还是冲突
        conflict = verify_invite_target(BEN, opt('本'), ['安东'], profiles=profiles)
        assert conflict.ok is False
        assert conflict.reason == 'card_conflict'

    def test_card_unreadable(self) -> None:
        check = verify_invite_target(BEN, opt('本'), [])
        assert check.ok is False
        assert check.reason == 'card_unreadable'

    def test_card_shows_other_character(self) -> None:
        # 列表点的是本，右侧卡片却是安东 → 绝不发
        check = verify_invite_target(BEN, opt('本'), ['安东·伊万诺夫'])
        assert check.ok is False
        assert check.reason == 'card_conflict'

    def test_card_mismatch_no_alias_text(self) -> None:
        check = verify_invite_target(BEN, opt('本'), ['一些无关文字'])
        assert check.ok is False
        assert check.reason == 'card_mismatch'

    def test_card_exactly_one_alias_ok(self) -> None:
        check = verify_invite_target(BEN, opt('本'), ['本·比格', '在线'])
        assert check.ok is True

    def test_card_two_own_alias_texts_not_ok(self) -> None:
        # 卡片同时读出两个别名文本 = 不是「恰好一个」
        check = verify_invite_target(BEN, opt('本'), ['本', '本·比格'])
        assert check.ok is False

    def test_card_substring_does_not_count(self) -> None:
        check = verify_invite_target(BEN, opt('本'), ['XX本·比格YY'])
        assert check.ok is False


class TestDecideInvite:
    def _invite_start(self) -> object:
        return decide_start(BEN, ScheduleState.ABSENT, 3, None, False)

    def test_verified_invite(self) -> None:
        start = self._invite_start()
        assert start.action == StartAction.INVITE
        dec = decide_invite(BEN, start, opt('本'), ['本·比格'])
        assert dec.action == StartAction.INVITE

    def test_wrong_card_stops(self) -> None:
        dec = decide_invite(BEN, self._invite_start(), opt('本'), ['安东'])
        assert dec.action == StartAction.STOP
        assert dec.reason.startswith('target_unverified:')

    def test_unreadable_card_stops(self) -> None:
        dec = decide_invite(BEN, self._invite_start(), opt('本'), [])
        assert dec.action == StartAction.STOP
        assert dec.reason == 'target_unverified:card_unreadable'

    def test_profiles_param_passthrough(self) -> None:
        second_ben = dataclasses.replace(
            BEN, event_id='synthetic_second_ben_event', title='<SYNTHETIC>',
        )
        profiles = list(PROFILES.values()) + [second_ben]
        dec = decide_invite(BEN, self._invite_start(), opt('本'), ['本'], profiles=profiles)
        assert dec.action == StartAction.INVITE

    def test_non_invite_passthrough(self) -> None:
        resume = decide_start(BEN, ScheduleState.MATCHING, 0, None, False)
        assert decide_invite(BEN, resume, None, []) is resume
        stop = decide_start(BEN, ScheduleState.DIFFERENT, 3, None, False)
        assert decide_invite(BEN, stop, opt('本'), ['本']) is stop


class TestChooseUnique:
    def test_unique_containment(self) -> None:
        items = [opt('一起去埃珐的音像店听CD吧？', y=600), opt('去看电影吧', y=700)]
        hit = choose_unique(items, BEN.invite_anchor)
        assert hit is not None and hit.y == 600

    def test_duplicate_anchor_none(self) -> None:
        items = [opt('一起去埃珐的音像店听CD吧？', y=600), opt('一起去埃珐的音像店听CD吧', y=700)]
        assert choose_unique(items, BEN.invite_anchor) is None


# ─── 日程分类与开局决策 ─────────────────────────────────────


class TestClassifySchedule:
    def test_not_readable(self) -> None:
        obs = ScheduleObservation(readable=False, entries=(), empty_confirmed=False)
        assert classify_schedule(BEN, obs) == ScheduleState.UNREADABLE

    def test_matching_short_and_long_alias(self) -> None:
        for name in ('本', '本·比格'):
            obs = ScheduleObservation(
                readable=True, entries=(entry(name, '唱针和鱼子酱罐头'),), empty_confirmed=False,
            )
            assert classify_schedule(BEN, obs) == ScheduleState.MATCHING

    def test_wrong_event_title_is_different(self) -> None:
        obs = ScheduleObservation(
            readable=True, entries=(entry('本·比格', 'unique event'),), empty_confirmed=False,
        )
        assert classify_schedule(BEN, obs) == ScheduleState.DIFFERENT

    def test_empty_confirmed_absent(self) -> None:
        obs = ScheduleObservation(readable=True, entries=(), empty_confirmed=True)
        assert classify_schedule(BEN, obs) == ScheduleState.ABSENT

    def test_empty_not_confirmed_unreadable(self) -> None:
        obs = ScheduleObservation(readable=True, entries=(), empty_confirmed=False)
        assert classify_schedule(BEN, obs) == ScheduleState.UNREADABLE

    def test_other_entries_different(self) -> None:
        obs = ScheduleObservation(
            readable=True, entries=(entry('安东·伊万诺夫', '全金属音浪'),), empty_confirmed=False,
        )
        assert classify_schedule(BEN, obs) == ScheduleState.DIFFERENT

    def test_two_matching_different_times_unreadable(self) -> None:
        obs = ScheduleObservation(
            readable=True,
            entries=(
                entry('本·比格', '唱针和鱼子酱罐头', '上午'),
                entry('本·比格', '唱针和鱼子酱罐头', '夜晚'),
            ),
            empty_confirmed=False,
        )
        assert classify_schedule(BEN, obs) == ScheduleState.UNREADABLE


class TestDecideStart:
    def test_matching_resumes_at_zero_quota(self) -> None:
        dec = decide_start(BEN, ScheduleState.MATCHING, 0, None, False)
        assert dec.action == StartAction.RESUME
        assert dec.reason == 'existing_appointment'

    def test_absent_zero_quota_stops(self) -> None:
        dec = decide_start(BEN, ScheduleState.ABSENT, 0, None, False)
        assert dec.action == StartAction.STOP
        assert dec.reason == 'no_quota'

    def test_absent_quota_three_invites(self) -> None:
        dec = decide_start(BEN, ScheduleState.ABSENT, 3, None, False)
        assert dec.action == StartAction.INVITE

    def test_absent_unknown_quota_stops(self) -> None:
        dec = decide_start(BEN, ScheduleState.ABSENT, -1, None, False)
        assert dec.action == StartAction.STOP
        assert dec.reason == 'quota_unknown'

    def test_different_stops(self) -> None:
        dec = decide_start(BEN, ScheduleState.DIFFERENT, 3, None, False)
        assert dec.action == StartAction.STOP
        assert dec.reason == 'schedule_different'

    def test_unreadable_stops_not_invite(self) -> None:
        dec = decide_start(BEN, ScheduleState.UNREADABLE, 3, None, False)
        assert dec.action == StartAction.STOP
        assert dec.reason == 'schedule_unreadable'

    def test_possible_prior_invite_no_resend(self) -> None:
        dec = decide_start(BEN, ScheduleState.ABSENT, 3, None, True)
        assert dec.action == StartAction.STOP
        assert dec.reason == 'possible_prior_invite'

    def test_pending_progress_no_resend(self) -> None:
        pending = AppointmentRecord(
            key='pending|ben|needle_caviar_can', character_id='ben',
            event_id='needle_caviar_can', slot_text='', stage=Stage.INVITE_UNCONFIRMED,
            answered_steps=0,
        )
        dec = decide_start(BEN, ScheduleState.ABSENT, 3, pending, False)
        assert dec.action == StartAction.STOP

    def test_completed_same_key_matching_stops(self) -> None:
        done = AppointmentRecord(
            key='ben|needle_caviar_can|d|s', character_id='ben',
            event_id='needle_caviar_can', slot_text='s', stage=Stage.COMPLETED,
            answered_steps=4,
        )
        dec = decide_start(BEN, ScheduleState.MATCHING, 3, done, False)
        assert dec.action == StartAction.STOP
        assert dec.reason == 'already_completed'


# ─── encounter 决策：真实 Ben（无证据 → 零点击） ────────────


class TestEncounterRealBenFailsClosed:
    def test_screen_unknown_stops_before_everything(self) -> None:
        obs = encounter_obs(
            options=[opt('最近在听「自由蓝调」')],
            terminal_texts=('whatever',),
            screen_kind=ScreenKind.UNKNOWN,
        )
        dec = decide_encounter(BEN, obs, 2)
        assert dec.action == EncounterAction.STOP
        assert dec.reason == 'screen_unknown'
        assert dec.target is None

    def test_neutral_step_options_zero_click(self) -> None:
        # 真实 Ben 的 q1 是中性且无证据：任何选项都不能按位置点
        obs = encounter_obs(options=[opt('低一点', y=700), opt('最上面', y=560)])
        dec = decide_encounter(BEN, obs, 0)
        assert dec.action == EncounterAction.STOP
        assert dec.target is None

    def test_later_keyword_alone_is_not_resume_proof(self) -> None:
        # answered_steps=0 时画面出现自由蓝调：后面步骤的关键词不是进度证据
        obs = encounter_obs(options=[opt('最近在听「自由蓝调」', y=720), opt('其他', y=600)])
        dec = decide_encounter(BEN, obs, 0)
        assert dec.action == EncounterAction.STOP
        assert dec.reason == 'step_not_evidenced'
        assert dec.target is None

    def test_current_step_unique_answer_clicks(self) -> None:
        # answered_steps=2（进度步就是自由蓝调步）+ 唯一匹配 → 点
        obs = encounter_obs(options=[
            opt('随便听听', y=640),
            opt('最近在听「自由蓝调」', y=720),
            opt('沉默不语', y=560),
        ])
        dec = decide_encounter(BEN, obs, 2)
        assert dec.action == EncounterAction.CLICK_OPTION
        assert dec.reason == 'evidenced_answer'
        assert dec.target is not None and dec.target.y == 720
        assert dec.step_index == 2

    def test_shuffled_order_same_click(self) -> None:
        for options in (
            [opt('最近在听「自由蓝调」', y=560), opt('随便听听', y=640)],
            [opt('随便听听', y=560), opt('最近在听「自由蓝调」', y=640)],
        ):
            dec = decide_encounter(BEN, encounter_obs(options=options), 2)
            assert dec.action == EncounterAction.CLICK_OPTION
            assert dec.target is not None
            assert contains(dec.target.text, '自由蓝调')

    def test_two_matching_options_ambiguous(self) -> None:
        obs = encounter_obs(options=[
            opt('最近在听自由蓝调', y=640),
            opt('最近在听「自由蓝调」哦', y=720),
        ])
        dec = decide_encounter(BEN, obs, 2)
        assert dec.action == EncounterAction.STOP
        assert dec.reason == 'answer_ambiguous'

    def test_missing_answer(self) -> None:
        obs = encounter_obs(options=[opt('随便听听', y=640), opt('沉默不语', y=560)])
        dec = decide_encounter(BEN, obs, 2)
        assert dec.action == EncounterAction.STOP
        assert dec.reason == 'answer_missing'

    def test_repeat_after_answer_waits(self) -> None:
        # 进度已过自由蓝调步（answered=3），同一答案选项还挂着 → 等，不重点
        obs = encounter_obs(options=[opt('最近在听「自由蓝调」', y=720)])
        dec = decide_encounter(BEN, obs, 3)
        assert dec.action == EncounterAction.WAIT
        assert dec.reason == 'repeat_after_answer'

    def test_no_options_dialogue_advances(self) -> None:
        dec = decide_encounter(BEN, encounter_obs([], dialogue_visible=True), 1)
        assert dec.action == EncounterAction.ADVANCE
        assert dec.target is None

    def test_nothing_visible_waits(self) -> None:
        dec = decide_encounter(BEN, encounter_obs([], dialogue_visible=False), 1)
        assert dec.action == EncounterAction.WAIT
        assert dec.reason == 'no_dialogue'

    def test_real_ben_never_completes(self) -> None:
        dec = decide_encounter(
            BEN,
            encounter_obs([], dialogue_visible=False,
                          terminal_texts=('信赖大幅提升', '任意结束文字'), trust=True),
            4,
        )
        assert dec.action != EncounterAction.COMPLETE

    def test_trust_increase_never_completes(self) -> None:
        dec = decide_encounter(BEN, encounter_obs([], dialogue_visible=True, trust=True), 1)
        assert dec.action != EncounterAction.COMPLETE


# ─── encounter 决策：SYNTHETIC 档案（prompt 锚点 + 中性答案） ─
# 下面的 SYNTHETIC_PROMPT_* / SYNTHETIC_NEUTRAL_* 全是测试编造的文字，
# 只用于验证规则逻辑，不代表任何真实游戏文本。

SYNTHETIC_P1 = '测试第一步提示'
SYNTHETIC_P2 = '测试第二步提示'
SYNTHETIC_P4 = '测试第四步提示'
SYNTHETIC_NEUTRAL_A = '测试中性答案甲'
SYNTHETIC_NEUTRAL_B = '测试中性答案乙'
SYNTHETIC_TERMINAL = '<SYNTHETIC-TERMINAL>'

BEN_T = dataclasses.replace(
    BEN, terminal_anchors=(SYNTHETIC_TERMINAL,), terminal_source=Source.GUIDE,
)

BEN_SYN = dataclasses.replace(
    BEN,
    steps=(
        Step('q1', (SYNTHETIC_NEUTRAL_A, SYNTHETIC_NEUTRAL_B), Source.GUIDE,
             prompt_anchors=(SYNTHETIC_P1,)),
        Step('q2', (SYNTHETIC_NEUTRAL_A,), Source.GUIDE, prompt_anchors=(SYNTHETIC_P2,)),
        Step('freedom_blues', ('自由蓝调',), Source.GUIDE, required=True),
        Step('q4', (SYNTHETIC_NEUTRAL_A,), Source.GUIDE, prompt_anchors=(SYNTHETIC_P4,)),
    ),
    terminal_anchors=(SYNTHETIC_TERMINAL,),
    terminal_source=Source.GUIDE,
)


class TestEncounterSyntheticProfile:
    def test_neutral_step_clicks_unique_allowed_option(self) -> None:
        # SYNTHETIC：中性步有证据（prompt 锚点）+ 恰好一个允许答案 → 点它
        obs = encounter_obs(
            options=[opt(f'选项{SYNTHETIC_NEUTRAL_A}', y=560), opt('别的', y=640)],
            prompt_texts=(f'对话{SYNTHETIC_P1}文字',),
        )
        dec = decide_encounter(BEN_SYN, obs, 0)
        assert dec.action == EncounterAction.CLICK_OPTION
        assert dec.reason == 'evidenced_answer'
        assert dec.target is not None and dec.target.y == 560
        assert dec.step_index == 0

    def test_neutral_step_two_allowed_matches_ambiguous(self) -> None:
        obs = encounter_obs(
            options=[
                opt(f'{SYNTHETIC_NEUTRAL_A}', y=560),
                opt(f'{SYNTHETIC_NEUTRAL_B}', y=640),
            ],
            prompt_texts=(SYNTHETIC_P1,),
        )
        dec = decide_encounter(BEN_SYN, obs, 0)
        assert dec.action == EncounterAction.STOP
        assert dec.reason == 'answer_ambiguous'

    def test_neutral_step_zero_match_missing(self) -> None:
        obs = encounter_obs(
            options=[opt('无关', y=560)],
            prompt_texts=(SYNTHETIC_P1,),
        )
        dec = decide_encounter(BEN_SYN, obs, 0)
        assert dec.action == EncounterAction.STOP
        assert dec.reason == 'answer_missing'

    def test_prompt_anchor_evidences_later_step_resume(self) -> None:
        # SYNTHETIC：进度 0，但画面出现第 3 步（index 2）的 prompt 锚点 + 唯一答案 → 点
        obs = encounter_obs(
            options=[opt('最近在听「自由蓝调」', y=720), opt('其他', y=600)],
            prompt_texts=(SYNTHETIC_P2,),  # q2 的锚点 → index 1 evidenced
        )
        # q2 evidenced by prompt；q2 answers=(SYNTHETIC_NEUTRAL_A,) 无匹配 → answer_missing
        dec = decide_encounter(BEN_SYN, obs, 0)
        assert dec.action == EncounterAction.STOP
        assert dec.reason == 'answer_missing'

    def test_prompt_anchor_later_step_click(self) -> None:
        obs = encounter_obs(
            options=[opt(f'选{SYNTHETIC_NEUTRAL_A}', y=600), opt('其他', y=680)],
            prompt_texts=(SYNTHETIC_P2,),
        )
        dec = decide_encounter(BEN_SYN, obs, 0)
        assert dec.action == EncounterAction.CLICK_OPTION
        assert dec.step_index == 1

    def test_two_prompt_anchors_visible_step_ambiguous(self) -> None:
        obs = encounter_obs(
            options=[opt(f'{SYNTHETIC_NEUTRAL_A}', y=600)],
            prompt_texts=(f'{SYNTHETIC_P1}和{SYNTHETIC_P2}',),
        )
        dec = decide_encounter(BEN_SYN, obs, 0)
        assert dec.action == EncounterAction.STOP
        assert dec.reason == 'step_ambiguous'

    def test_neutral_step_unevidenced_answers(self) -> None:
        # 步骤无答案记录（真实 Ben 中性步）即便 prompt 可见也停
        ben_q_unknown = dataclasses.replace(
            BEN,
            steps=(
                Step('q1', (), Source.GUIDE, prompt_anchors=(SYNTHETIC_P1,)),
                *BEN.steps[1:],
            ),
        )
        obs = encounter_obs(
            options=[opt('任何选项', y=560)],
            prompt_texts=(SYNTHETIC_P1,),
        )
        dec = decide_encounter(ben_q_unknown, obs, 0)
        assert dec.action == EncounterAction.STOP
        assert dec.reason == 'neutral_step_unevidenced'

    def test_terminal_anchor_completes(self) -> None:
        obs = encounter_obs(
            [], dialogue_visible=True,
            terminal_texts=(f'前缀{SYNTHETIC_TERMINAL}后缀',),
        )
        dec = decide_encounter(BEN_SYN, obs, 4)
        assert dec.action == EncounterAction.COMPLETE
        assert dec.reason == 'terminal_evidence'

    def test_screen_unknown_beats_terminal(self) -> None:
        obs = encounter_obs(
            [], terminal_texts=(SYNTHETIC_TERMINAL,), screen_kind=ScreenKind.OTHER,
        )
        dec = decide_encounter(BEN_SYN, obs, 4)
        assert dec.action == EncounterAction.STOP
        assert dec.reason == 'screen_unknown'


# ─── encounter 决策：Anton（同一代码，只换数据） ────────────


class TestEncounterAnton:
    def test_current_step_unique_answer_clicks(self) -> None:
        obs = encounter_obs(options=[
            opt('没什么感觉', y=560),
            opt('震撼人心的质感', y=700),
        ])
        dec = decide_encounter(ANTON, obs, 0)
        assert dec.action == EncounterAction.CLICK_OPTION
        assert dec.target is not None and dec.target.y == 700
        assert dec.step_index == 0

    def test_missing_answer_no_click(self) -> None:
        dec = decide_encounter(ANTON, encounter_obs([opt('别的', y=560)]), 0)
        assert dec.action == EncounterAction.STOP
        assert dec.reason == 'answer_missing'

    def test_duplicate_answer_no_click(self) -> None:
        obs = encounter_obs(options=[
            opt('震撼人心的质感', y=560), opt('震撼人心的质感！', y=640),
        ])
        dec = decide_encounter(ANTON, obs, 0)
        assert dec.action == EncounterAction.STOP
        assert dec.reason == 'answer_ambiguous'

    def test_screen_unknown_zero_click(self) -> None:
        obs = encounter_obs(options=[opt('震撼人心的质感', y=560)], screen_kind=ScreenKind.WORLD)
        dec = decide_encounter(ANTON, obs, 0)
        assert dec.action == EncounterAction.STOP
        assert dec.reason == 'screen_unknown'

class TestEncounterBenLuminaSquare:
    @pytest.mark.parametrize(
        ('prompt', 'answer', 'other_answer', 'step_index'),
        [
            ('有话可以好好说！', '发生什么事了！', '你们头上好多感叹号！', 0),
            ('狗真是没教养的动物！', '本听得懂猫说话啊？', None, 1),
            ('有教养的动物才不会嚼别人舌根呢！', '你还听得懂狗说话啊？', None, 2),
            ('本来是想和您一起来散散步，没想到摊上了这种混乱的局面',
             '这就是新艾利都的日常', '这比散步有意思多了', 3),
        ],
    )
    def test_observed_reply_requires_matching_dialogue(self, prompt, answer, other_answer, step_index):
        options = [opt(answer, y=660)]
        if other_answer is not None:
            options.insert(0, opt(other_answer, y=560))

        obs = encounter_obs(options=options, prompt_texts=(prompt,))
        decision = decide_encounter(BEN_LUMINA_SQUARE, obs, 0)
        assert decision.action == EncounterAction.CLICK_OPTION
        assert decision.target == options[-1]
        assert decision.step_index == step_index

        without_prompt = encounter_obs(options=options)
        assert decide_encounter(BEN_LUMINA_SQUARE, without_prompt, 0).reason == 'step_not_evidenced'


# ─── 画面种类门禁（screen identity 是注入证据，不是区域几何） ─────────────


class TestScreenKindGating:
    def test_terminal_screen_no_anchor_waits_never_clicks(self) -> None:
        # TERMINAL 画面没读到锚点：等，绝不点选项也不推进（即使 fixture 给了选项）
        obs = encounter_obs(
            options=[opt('最近在听「自由蓝调」', y=720)],
            dialogue_visible=True,
            terminal_texts=('一些无关文字',),
            screen_kind=ScreenKind.TERMINAL,
        )
        dec = decide_encounter(BEN_T, obs, 2)
        assert dec.action == EncounterAction.WAIT
        assert dec.reason == 'terminal_screen_no_anchor'
        assert dec.target is None

    def test_terminal_screen_with_anchor_completes(self) -> None:
        obs = encounter_obs(
            terminal_texts=(f'前缀{SYNTHETIC_TERMINAL}后缀',),
            screen_kind=ScreenKind.TERMINAL,
        )
        dec = decide_encounter(BEN_T, obs, 4)
        assert dec.action == EncounterAction.COMPLETE

    @pytest.mark.parametrize('kind', [ScreenKind.UNKNOWN, ScreenKind.WORLD, ScreenKind.OTHER])
    def test_non_encounter_kinds_stop_first(self, kind: ScreenKind) -> None:
        obs = encounter_obs(
            options=[opt('最近在听「自由蓝调」', y=720)],
            terminal_texts=(SYNTHETIC_TERMINAL,),
            screen_kind=kind,
        )
        dec = decide_encounter(BEN_T, obs, 2)
        assert dec.action == EncounterAction.STOP
        assert dec.reason == 'screen_unknown'
        assert dec.target is None

    def test_screen_known_is_derived(self) -> None:
        assert encounter_obs(screen_kind=ScreenKind.ENCOUNTER_DIALOGUE).screen_known is True
        assert encounter_obs(screen_kind=ScreenKind.TERMINAL).screen_known is True
        assert encounter_obs(screen_kind=ScreenKind.WORLD).screen_known is False
        assert encounter_obs(screen_kind=ScreenKind.UNKNOWN).screen_known is False
