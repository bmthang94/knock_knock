"""被动新奇记录：只看不碰，绝不抛异常、绝不发输入。

用途：把运行中遇到的「没见过/不确定的画面文字」追加进 JSONL 证据文件，
供离线校准用。安全底线：

- 一切 IO 失败静默降级（load_error / 返回 None），绝不阻断玩法、绝不崩溃；
- 已损坏的既有文件绝不覆盖、绝不截断；
- 纯 stdlib，无 cv2/numpy/OD 依赖。
"""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
import time
import uuid
from pathlib import Path
from typing import Callable

from .textnorm import normalize

VALID_PROVENANCE = ('plugin', 'manual', 'owner_screenshot', 'fixture', 'guide', 'manual_user')
MAX_LABELS = 60
MAX_LABEL_LEN = 80


def _trunc_labels(labels: list) -> list[str]:
    """去掉 UID 标签后，截断到 60 条 x 80 字符的干净字符串列表（指纹/落盘前统一过滤）。"""
    out: list[str] = []
    for label in labels or []:
        if 'uid' in str(label).casefold():
            continue
        if len(out) >= MAX_LABELS:
            break
        out.append(str(label)[:MAX_LABEL_LEN])
    return out


def fingerprint_of(phase: str, labels: list[str]) -> str:
    """相位 + 排序后的归一化标签集合：同一 UI 换了选项文字就是新指纹。"""
    normed = sorted(normalize(t) for t in labels)
    raw = phase + '|' + '|'.join(normed)
    return hashlib.sha1(raw.encode('utf-8')).hexdigest()[:16]


class NoveltyLog:
    """追加式 JSONL 新奇记录。永不抛异常。"""

    def __init__(self, path: Path, run_id: str,
                 frame_saver: Callable[[object, str], str | None] | None = None) -> None:
        self.path = Path(path)
        self.run_id = run_id
        self.frame_saver = frame_saver
        self.load_error: str | None = None
        self._seen_texts: set[str] = set()
        self._seen_fingerprints: set[str] = set()
        self._run_fingerprints: set[str] = set()
        self._disabled = False
        try:
            self._load()
        except Exception as exc:  # 任何读取异常都不得逃出构造函数
            self.load_error = f'load exception: {exc}'
            self._disabled = True

    def _load(self) -> None:
        if not self.path.exists():
            return
        try:
            raw = self.path.read_bytes()
        except OSError as exc:
            self.load_error = f'read error: {exc}'
            self._disabled = True
            return
        try:
            text = raw.decode('utf-8')
        except UnicodeDecodeError as exc:
            self.load_error = f'undecodable: {exc}'
            self._disabled = True
            return
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                # 坏行 = 文件不可信：不覆盖、不追加
                self.load_error = 'corrupt line'
                self._disabled = True
                return
            if not isinstance(rec, dict):
                self.load_error = 'non-dict line'
                self._disabled = True
                return
            if rec.get('type') == 'repeat':
                continue
            fp = rec.get('fingerprint')
            if isinstance(fp, str):
                self._seen_fingerprints.add(fp)
            for t in rec.get('labels', []) or []:
                if isinstance(t, str):
                    self._seen_texts.add(normalize(t))

    def observe(self, phase: str, reason: str, labels: list,
                action: str = 'none', provenance: str = 'plugin',
                frame=None, title=None, objective=None,
                observed_rank=None, target_rank=None, metrics=None):
        """观察一次画面。返回 NoveltyRecord(dict) 或 None；绝不抛异常。

        title/objective/observed_rank/target_rank 只填画面上**看到**的证据，
        看不到就 None；observed_rank（当前信赖等阶）与 target_rank（委托目标等阶）
        是两个独立字段，绝不合并 —— 等阶不是任务分类器（研究 2026-11-28）。
        """
        try:
            return self._observe(phase, reason, labels, action, provenance, frame,
                                 title=title, objective=objective,
                                 observed_rank=observed_rank, target_rank=target_rank,
                                 metrics=metrics)
        except Exception:
            return None

    def _observe(self, phase: str, reason: str, labels: list,
                 action: str, provenance: str, frame,
                 title=None, objective=None, observed_rank=None, target_rank=None,
                 metrics=None):
        if self._disabled:
            return None
        if provenance not in VALID_PROVENANCE:
            return None
        clean = _trunc_labels(labels)
        fp = fingerprint_of(phase or 'unknown', clean)
        if fp in self._run_fingerprints:
            return None  # 同一次运行内完全重复：整行省略
        is_repeat = fp in self._seen_fingerprints
        ts = round(time.time(), 3)
        if is_repeat:
            # 跨运行第一次复现：只追加一行 tiny 引用，不存图
            line = json.dumps({
                'type': 'repeat', 'of': fp, 'run_id': self.run_id, 'ts': ts,
            }, ensure_ascii=False, separators=(',', ':'))
            if not self._append(line):
                return None
            self._run_fingerprints.add(fp)
            return {'type': 'repeat', 'of': fp, 'run_id': self.run_id, 'ts': ts}
        normed = [normalize(t) for t in clean]
        novel = sorted({t for t in normed if t and t not in self._seen_texts})
        record = {
            'id': uuid.uuid4().hex[:12],
            'ts': ts,
            'run_id': self.run_id,
            'phase': phase or 'unknown',
            'reason': str(reason)[:120],
            'labels': clean,
            'action': str(action)[:60],
            'provenance': provenance,
            'fingerprint': fp,
            'novel_texts': novel,
            'frame_ref': None,
            'title': title if isinstance(title, str) else None,
            'objective': objective if isinstance(objective, str) else None,
            'observed_rank': observed_rank if isinstance(observed_rank, str) else None,
            'target_rank': target_rank if isinstance(target_rank, str) else None,
            'metrics': metrics if isinstance(metrics, dict) else None,
        }
        frame_ref = None
        if frame is not None and self.frame_saver is not None:
            try:
                frame_ref = self.frame_saver(frame, record['id'])
            except Exception:
                frame_ref = None
        record['frame_ref'] = frame_ref
        line = json.dumps(record, ensure_ascii=False, separators=(',', ':'))
        if not self._append(line):
            return None
        self._seen_fingerprints.add(fp)
        self._run_fingerprints.add(fp)
        for t in normed:
            if t:
                self._seen_texts.add(t)
        return record

    def _append(self, line: str) -> bool:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.path, 'a', encoding='utf-8') as fh:
                fh.write(line + '\n')
            return True
        except OSError:
            return False
