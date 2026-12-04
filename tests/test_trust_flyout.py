"""设置弹窗 UI 测试（OD venv + offscreen Qt）。配置是纯内存 fake，不写任何文件。"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest

OD_ROOT = Path(os.environ.get('OD_ROOT', '/Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac'))
OD_SRC = OD_ROOT / 'src'
if str(OD_SRC) not in sys.path:
    sys.path.insert(0, str(OD_SRC))
if not OD_SRC.is_dir():
    pytest.skip('missing_prereq', allow_module_level=True)

try:
    from PySide6.QtWidgets import QApplication
except ImportError:
    pytest.skip('missing_prereq: PySide6', allow_module_level=True)

from knock_knock_mac.setting_flyout import KnockKnockSettingFlyout


class FakeConfig:
    """纯内存 fake：属性名与 KnockKnockConfig 一致，不写文件。"""

    def __init__(self):
        self._data = {
            'max_invite_attempts': 5,
            'continue_after_trust_full': False,
            'ben_trust_enabled': False,
            'ben_trust_period': '上午',
            'quest_runner_enabled': False,
            'quest_allow_imported': False,
        }

    def get(self, key, default=None):
        return self._data.get(key, default)

    def update(self, key, value):
        self._data[key] = value

    @property
    def ben_trust_enabled(self):
        return bool(self._data['ben_trust_enabled'])

    @ben_trust_enabled.setter
    def ben_trust_enabled(self, v):
        self._data['ben_trust_enabled'] = bool(v)

    @property
    def ben_trust_period(self):
        return self._data['ben_trust_period']

    @ben_trust_period.setter
    def ben_trust_period(self, v):
        self._data['ben_trust_period'] = str(v)


    @property
    def quest_runner_enabled(self):
        return bool(self._data['quest_runner_enabled'])

    @quest_runner_enabled.setter
    def quest_runner_enabled(self, v):
        self._data['quest_runner_enabled'] = bool(v)

    @property
    def quest_allow_imported(self):
        return bool(self._data['quest_allow_imported'])

    @quest_allow_imported.setter
    def quest_allow_imported(self, v):
        self._data['quest_allow_imported'] = bool(v)

    @property
    def max_invite_attempts(self):
        return self._data['max_invite_attempts']

    @max_invite_attempts.setter
    def max_invite_attempts(self, v):
        self._data['max_invite_attempts'] = int(v)

    @property
    def continue_after_trust_full(self):
        return self._data['continue_after_trust_full']

    @continue_after_trust_full.setter
    def continue_after_trust_full(self, v):
        self._data['continue_after_trust_full'] = bool(v)


class FakeRunContext:
    def __init__(self, config):
        self._config = config

    def get_config(self, **kw):
        return self._config


class FakeCtx:
    current_instance_idx = 1

    def __init__(self, config):
        self.run_context = FakeRunContext(config)


@pytest.fixture(scope='module')
def qapp():
    app = QApplication.instance() or QApplication([])
    yield app


def test_flyout_widgets(qapp):
    config = FakeConfig()
    flyout = KnockKnockSettingFlyout(FakeCtx(config), group_id='default')
    flyout.init_config()
    try:
        # 既有卡片仍在
        assert flyout.attempts_opt is not None
        assert flyout.continue_opt is not None
        # Ben 开关存在、不隐藏、默认关
        assert not flyout.ben_trust_opt.isHidden()
        flyout.show()
        assert flyout.ben_trust_opt.isVisible()
        # 时段下拉恰好三项，顺序与值正确
        combo = flyout.ben_period_opt.combo_box
        assert combo.count() == 3
        assert [combo.itemData(i) for i in range(3)] == ['上午', '下午', '夜晚']
        assert combo.currentData() == '上午'
        # 开关默认 off；拨动开关（真实信号路径）写入 fake config
        switch = flyout.ben_trust_opt.btn
        assert not switch.isChecked()
        switch.setChecked(True)
        assert config.ben_trust_enabled is True
    finally:
        flyout.close()
        flyout.deleteLater()


def test_flyout_writes_config(qapp):
    """开关/下拉改动写到 fake config。"""
    config = FakeConfig()
    flyout = KnockKnockSettingFlyout(FakeCtx(config), group_id='default')
    flyout.init_config()
    try:
        # 通过适配器写入（switch 信号路径在 offscreen 下不可靠）
        adapter = flyout.ben_trust_opt.adapter
        adapter.set_value(True)
        assert config.ben_trust_enabled is True
        padapter = flyout.ben_period_opt.adapter
        padapter.set_value('夜晚')
        assert config.ben_trust_period == '夜晚'
    finally:
        flyout.close()
        flyout.deleteLater()


def test_quest_runner_card_default_and_writes(qapp):
    config = FakeConfig()
    flyout = KnockKnockSettingFlyout(FakeCtx(config), group_id='default')
    flyout.init_config()
    try:
        assert flyout.quest_opt is not None
        assert not flyout.quest_opt.btn.isChecked()
        flyout.quest_opt.adapter.set_value(True)
        assert config.quest_runner_enabled is True
        flyout.quest_opt.adapter.set_value(False)
        assert config.quest_runner_enabled is False
    finally:
        flyout.close()
        flyout.deleteLater()


def test_quest_runner_card_import_warning(qapp):
    config = FakeConfig()
    config.quest_allow_imported = True
    flyout = KnockKnockSettingFlyout(FakeCtx(config), group_id='default')
    flyout.init_config()
    try:
        assert '已允许导入档案' in flyout.quest_opt.contentLabel.text()
    finally:
        flyout.close()
        flyout.deleteLater()
