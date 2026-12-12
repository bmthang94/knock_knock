"""设置界面 i18n：跟随 OD 语言，zh 原文不变，en 全英文无 CJK，未知语言回退中文。"""
from __future__ import annotations

import os
import re

import pytest

import knock_knock_mac.i18n as i18n

CJK = re.compile(r'[一-鿿]')

KEYS = [
    '尝试邀约次数',
    '一天最多点几次「邀约」。成功上限仍是 3 次；这个数比 3 大是为了跨过信赖全满、卡升阶任务那些点不动的人',
    '达到信赖后继续骚扰代理人',
    '开着：信赖满级弹窗点「确认」，继续邀约（拿不到更多信赖值，但邀约流程能走完）；关着：点「取消」，换下一个',
    '实验性：Ben 信赖赴约模式',
    '在「绳网 / 日程」选中本的当前约会后启动。日程不符、缺失或读不清时停手。实验性功能，默认关闭。',
    'Ben 邀约时段',
    '用于已启用的邀约流程（上午/下午/夜晚）；赴约接手以当前日程为准。',
    '上午', '下午', '夜晚',
    '实验性：同行任务模式',
    '实验性；开启=只跑同行任务，需要玩家先有待办卡片；默认关',
    ' ⚠ 配置文件已允许导入档案（quest_allow_imported），仅限你审核过的 JSON',
]


@pytest.fixture(autouse=True)
def clear_cache(monkeypatch):
    i18n._catalog_cache.clear()
    yield
    i18n._catalog_cache.clear()


def set_lang(monkeypatch, lang):
    monkeypatch.setattr(i18n, 'current_lang', lambda: lang)


def test_zh_returns_original_strings(monkeypatch):
    set_lang(monkeypatch, 'zh')
    for key in KEYS:
        assert i18n.tr(key) == key


def test_zh_cn_returns_original_strings(monkeypatch):
    set_lang(monkeypatch, 'zh-CN')
    for key in KEYS:
        assert i18n.tr(key) == key


def test_en_returns_english_without_cjk(monkeypatch):
    set_lang(monkeypatch, 'en')
    for key in KEYS:
        out = i18n.tr(key)
        assert out and out != key
        assert not CJK.search(out), f'{key} -> {out}'


def test_unknown_language_falls_back_to_chinese(monkeypatch):
    set_lang(monkeypatch, 'fr')
    for key in KEYS:
        out = i18n.tr(key)
        assert isinstance(out, str) and out


def test_missing_language_env_does_not_raise(monkeypatch):
    monkeypatch.setattr(i18n, 'current_lang', lambda: 'xx-nope')
    assert i18n.tr(KEYS[0])


def test_flyout_strings_all_catalogued() -> None:
    """en.yml 必须覆盖 flyout 里的全部键。"""
    import yaml
    from pathlib import Path
    catalog = yaml.safe_load((Path('knock_knock_mac/assets/i18n/en.yml')).read_text(encoding='utf-8'))
    for key in KEYS:
        assert key in catalog and catalog[key]


# ---------------------------------------------------------------- 双语言构建弹窗


def _fake_ctx(config):
    class RunContext:
        def get_config(self, **kw):
            return config

    class Ctx:
        current_instance_idx = 1
        run_context = RunContext()

    return Ctx()


class _MemConfig:
    max_invite_attempts = 5
    continue_after_trust_full = False
    ben_trust_enabled = False
    ben_trust_period = '上午'
    quest_runner_enabled = False
    quest_allow_imported = False

    def get(self, key, default=None):
        return getattr(self, key, default)

    def update(self, key, value):
        setattr(self, key, value)


@pytest.fixture(scope='module')
def qapp():
    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    yield app


@pytest.mark.parametrize('lang,expect_title', [
    ('zh', '尝试邀约次数'),
    ('en', 'Invite Attempts'),
])
def test_flyout_builds_in_both_languages(monkeypatch, qapp, lang, expect_title) -> None:
    """弹窗在 zh/en 下都能构建；标题与下拉项语言正确。"""
    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    set_lang(monkeypatch, lang)
    i18n._catalog_cache.clear()
    from knock_knock_mac.setting_flyout import KnockKnockSettingFlyout

    flyout = KnockKnockSettingFlyout(_fake_ctx(_MemConfig()), group_id='default')
    flyout.init_config()
    try:
        assert flyout.attempts_opt.titleLabel.text() == expect_title
        labels = [flyout.ben_period_opt.combo_box.itemText(i) for i in range(3)]
        if lang == 'en':
            assert labels == ['Morning', 'Afternoon', 'Evening']
            assert not CJK.search(flyout.quest_opt.titleLabel.text())
        else:
            assert labels == ['上午', '下午', '夜晚']
    finally:
        flyout.close()
        flyout.deleteLater()
