---
gameplay_name: knock knock 信赖邀约
involves_screens: [knock knock, 菜单, 绳网 / 日程, 大世界-普通, 地图, 对话]
last_updated: 2026-12-03
---

# knock knock 信赖邀约：本（Ben）

本文记录游戏里的状态、有效输入和退出条件。事件档案位于 `knock_knock_mac/trust/profiles.py`。

## 这是什么

在 [knock knock](screens/knock-knock.md) 里向代理人发「邀约」，选一个约会地点（短信回复）和一个时段，约会进入[日程](screens/schedule.md)。邀约消耗次数，联系人页显示「剩余邀约N/3」。赴约从现有约会接手，无需再次邀约。
到了约定时间，在约定地点找到代理人并对话，完成后信赖大幅上升。普通模式（默认）只负责发邀约，不赴约。

邀约、地点和时段由玩家或上游流程安排。接手时用当前选中任务的标题、人物和会面地点选择事件档案。[画面索引](screens/README.md) · [取证阶段](../../.od-test/README.md#trust-赴约取证)

## 光映广场：猫与狗与邦布与熊

在 PlayCover 上开启 `ben_trust_enabled`，关闭 `trust_learn_enabled` 和时钟检查模式。在「绳网 / 日程」选中该任务再启动。事件详情写着在光映广场「观景看台」见本。另一个标题按自身档案处理。 [日程画面](screens/schedule.md)

| 当前状态 | 允许的动作和后续证据 |
|---|---|
| 已选中并追踪的日程 | 点击详情左下角绿色纸飞机。确认光映广场地图右侧标题为「和本的相遇」，并同时出现「停止追踪」和「前往」。从当前任务面板点击「前往」。 |
| 从地图返回大世界 | 确认同一见面目标仍在追踪，且看到「朝露 / dew」报刊亭与目标距离，或已经看到本的互动提示。日程和地图实拍均未显示约会日期和时段。提前前往、确认窗口及不可达的返回状态仍待实拍。 |
| 落地但找不到本的互动提示 | 停在大世界。步行到本面前后可再次启动。确认当前目标仍在追踪、正前方有「本」标记且右侧互动按钮亮起，再点一次互动。第一句由「愤怒的猫咪」说出。 |
| 普通对话或黑底旁白 | 普通对话右下角与两张黑底旁白中央有各自的推进符号。选项出现时，根据当前台词和完整可读的选项作选择。未确认画面转换时停止输入。 |
| 本说完约下次散步 | 推进后识别本头像和「信赖度大幅提升」，再连续确认大世界目标追踪消失。用本地赴约记录计一次完成。 |

日程未显示日期或时段时，在插件亲自确认从大世界进入开场后建立本地记录。已确认的中途对话可用记录与当前台词恢复。中断时若无法确认最后一次点击结果，停止续跑。同标题开场无法识别旧记录对应的约会实例。完整插件 Run 仍待新约会实测。[地图与抵达](../../.od-test/milestones/05-map-and-arrival/README.md) · [互动与对话](../../.od-test/milestones/06-meet-and-talk/README.md) · [奖励与结束](../../.od-test/milestones/07-event-complete/README.md)

## 音像店路线与通用规则

本次范围：

| 项 | 本（Ben） | 安东（Anton，仅离线数据，不开放实机） |
|---|---|---|
| 内部 ID | `ben` / 事件 `needle_caviar_can` | `anton` / 事件 `full_metal_soundwave` |
| 联系人候选名 | `本·比格`（联系人实拍）/ `本`（会话实拍） | `安东`（OD agent.py:231）/ `安东·伊万诺夫`（联系人实拍） |
| 邀约短信回复 | `一起去埃珐的音像店听CD吧？` | `去「吟游唱针」听唱片吧` |
| 日程标题 | `唱针和鱼子酱罐头` | `全金属音浪` |
| 约定地点 | 六分街 / 音像店（OD `Transport` 点位 `六分街`→`音像店`） | 同上（待确认，攻略只说「六分街唱片店」） |
| 可选时段 | 上午 / 下午 / 夜晚（无凌晨） | 未知 |
| 必选对话答案 | `…自由蓝调`（最近在听「自由蓝调」） | `震撼人心的质感` |

## 标签约定

每条规则标一个来源：

- **guide**：只来自攻略，未在 PlayCover 上看到。视为候选。
- **observed**：在本机 PlayCover 实拍/OCR 里确认过。
- **unknown**：没有证据。**不允许编文字或坐标补上**；运行时遇到只能停手。

已有联系人、DM、选时段和其他本事件的日程实拍。音像店目标的当前日程、到场、对话和结束仍待实拍。[证据盘点](#证据盘点本机只读)

## 状态表

「允许的动作」是**唯一**允许发出的输入；「失败/不输入」是看不清或对不上时的去向。

| # | 状态 | 可观察证据 | 允许的动作 | 期望的下一个观察 | 失败 / 不输入 | 来源 |
|---|---|---|---|---|---|---|
| S0 | 日程里已有本的约会 | 同一日程条目中读出角色、标题和会面地点。以标题选择事件档案，核对会面地点、日期与时间 | 继续核对到点条件。0/3 也可核对 | 到点后可前往约定地点，抵达与互动分别核验 | 读到别的角色 = S2；缺字段或路线数据时停手 | [光映广场日程实拍](screens/schedule.md) |
| S1 | 日程确认没有该约会 | 观察层证实当前日程里没有该约会，返回 `empty_confirmed` | 无，等玩家准备新的日程 | 新约会出现后重新核对 | 记 `schedule_absent` 或 `possible_prior_invite` | 空态锚点待取证 |
| S2 | 日程里是别的角色的约会 | 条目可读，角色不是本 | 无 | — | 记 `schedule_different` | [日程画面](screens/schedule.md) |
| S3 | 日程读不出来 | 日程页 OCR 为空 / 缺关键区 / 页面不是日程 | 无 | — | 记 `schedule_unreadable`。**不当成缺席** | — |
| S4 | 发出邀约 | 联系人列表里整名等于目标全名（`·` 前后写法归一）；点邀约；弹出短信回复选项 | 先核对右侧卡片：卡片文字里恰好一条整串等于该角色别名、且没有任何文字整串等于其他角色别名（缺一不发）；然后点中**唯一**一条匹配 `invite_anchor` 的回复，再选**唯一一个**时段，再点「加入日程」 | 对话出现 `[待办]` + 邀约标题（`查看日程`） | 回复或时段不唯一 = 不点。点了之后结果读不出来 = 标记 `invite_unconfirmed`，**永不自动重发** | observed（[其他路线的选时段与排期](screens/knock-knock.md#dm-会话)）；目标回复文字 guide |
| S5 | 等到约定时间 / 前往地点 | 当前游戏时间与日程时间 | 传送到约定点；**不改游戏时钟** | 大世界普通画面、角色名可交互 | 传送点未解锁 / 时间未到 = 停手并报告 | 传送点 `六分街/音像店` 在 OD `map_area.yml` 已登记；从落点到交互的路线 unknown |
| S6 | 与代理人交互 | 大世界里出现该代理人交互提示，对话框出现 | 点交互 | 对话框画面（`对话` 画面文档：下方对话框 + 名字区） | 找不到提示 = 停手，不乱走 | guide；PlayCover 实拍 unknown |
| S7 | 对话中，无选项 | 对话框可见，右侧无回复条 | 点继续（对话框已确认的推进点） | 新的一句或出现回复条 | 连续 N 次推进画面不变 = 停手 | `对话.md` |
| S8 | 对话中，有回复条 | 回复区读到 ≥1 条文字 + 当前步骤有积极证据（prompt 锚点或进度步必选） | 见下方「答案规则」 | 回复条消失/变化（连续 2 帧确认） | 无证据 / 缺答案 / 多匹配 / 确认不了 = 不点 | guide |
| S9 | 对话中信赖上升 | 屏幕出现信赖增加提示 | 无动作；**不算完成** | 继续对话 | — | guide（`自由蓝调`选后上升一次） |
| S10 | 事件结束 | 事件专属的结束证据 | 无；本地记一次完成 | 回到大世界 | Ben 的结束证据当前 **unknown** → 不记完成 | unknown（需实拍） |
| S11 | 完成后重复看到结束帧 | 同一约会已记完成 | 无 | — | 不重复计数 | 本地记录 |
| S12 | 约会过期 / 取消 | 日程里变成「已过期」 | 无（交给默认的过期清理流程） | — | 不计完成 | `README-dev.md` 过期邀约 |
| S13 | 暂停 / 用户停止 | 框架运行态 = 暂停/停止 | 无 | — | 不再发任何输入 | OD 框架 |

### 答案规则（S8）

**没有积极证据绝不出手；绝不按位置选选项。** 规则按顺序：

0. **区域几何不是画面身份**。回复区/对话区里读到文字，不证明这就是对话画面
   （误放行复现：`设置` 二字落在对话区矩形里就被当成了对话）。画面身份必须由
   调用方注入的 **screen recognizer**（对每帧独立判断）给出 `encounter_dialogue` /
   `terminal` 证据；recognizer 为空、认不出、或判为 world/other → 停手 `screen_unknown`，
   零输入、不跑 OCR。**目前不存在为 PlayCover 标定的识别器**（需实拍帧校准），
   所以实机运行现在一律 unknown：不能点击、不能完成 —— 这是设计意图。
   结束画面（terminal）只能完成：没读到锚点只能等，绝不点选项也不推进；
   结束证据文字只认 terminal 画面里的结束区，对话画面里的同样文字不算。
1. 每一步都要有证据才算"当前在这一步"：
   - 步骤的 prompt 锚点（对话行文字）出现在对话区；或
   - 该步就是本地进度步（进度经确认循环防抖核实过）且它是必选步。
   - **更靠后的步骤只有 prompt 锚点才算证据**：后面步骤的答案关键词出现在选项里，不是续跑证据。
2. 两个及以上步骤同时有证据 → 停手 `step_ambiguous`。
3. 恰好一步有证据：
   - 该步没有记录任何允许答案（真实 Ben 的中性步 q1/q2/q4 就是这种 UNEVIDENCED 状态）→ 停手 `neutral_step_unevidenced`；
   - 选项里文字归一化后包含允许答案的：**0 条** → 停手 `answer_missing`；**2 条及以上** → 停手 `answer_ambiguous`；**恰好 1 条** → 点那一条的中心。
4. 一步证据都没有：已答过的步骤痕迹（prompt 或唯一答案）还在画面上 → 等 `repeat_after_answer`；否则停手 `step_not_evidenced`。
5. 回复区为空但对话框在 → 走 S7，不当成答案缺失。
6. 每次点击只点一次，点完进入确认读取：连续 2 次新画面签名一致、且不同于点击前、且被点文字已消失，才算确认；确认不了 = 停手 `unacknowledged_click`，**绝不重点击**。OCR 噪声（单一异常帧）不推进持久进度。

**现实推论**：真实 Ben 的中性步骤（q1/q2/q4）目前没有中文文字证据、prompt 锚点也未实拍，
所以真实 Ben 档案离线**走不通**这些步骤，只能停手 —— 这是设计意图，不是 bug。
补证据需要实拍：中性步骤的选项文字、每步的对话行、结束画面。

不允许：因为某条文字像「正确」就点它、按位置点（最上面/第一条）、或者「最优分支靠 OCR 推断」。Ben 的必选答案只有一个：`自由蓝调`。

## 本（Ben）事件攻略要点（候选，未实拍）

来源：米游社 [本-信赖档案](https://www.miyoushe.com/zzz/article/66054182)、
[代理人信赖爽约记录·本篇](https://www.miyoushe.com/zzz/article/57529526)、
HoYoLAB [Build your trust with Ben](https://www.hoyolab.com/article/31392580)、
Game8 [The Needle and the Caviar Can](https://game8.co/games/Zenless-Zone-Zero/archives/462047)。

- 触发：对本发短信，选 `一起去埃珐的音像店听CD吧？`（选玩具店 / 看电影会触发别的事件，**不能点错**）。
- 时段：上午、下午、夜晚。地点：六分街-音像店（门口，本在和埃珐聊天）。
- 对话共 4 段，Game8 / HoYoLAB 只给英文：第 3 段中文答案为 `最近在听「自由蓝调」`（米游社原文）；其余段攻略称选择不影响结果。
- 别名规则：同一角色的多个事件可以共享别名（都指向同一个人）；不同角色之间别名绝不许撞。邀约目标要双重核对：列表行文字整串等于别名 **且** 右侧卡片恰好一条文字整串等于同角色别名、且无其他角色别名。
- 攻略冲突：Prima / Gameland 把第 3 段推荐写成「复古爵士」，Game8 / HoYoLAB / 米游社写「自由蓝调」。**按中文米游社与 Game8，采用 `自由蓝调`；若实拍里选项文字不同，以实拍为准，并停手上报。**
- 事件结束：「信赖大幅提升」；具体结束画面文字 **unknown**。中途选对答案会有一次「信赖提升」，那不是完成。

## 安东（Anton，仅离线）

来源：[18183 安东邀约选择流程](https://www.18183.com/gonglue/202407/4893929.html)。

- 邀约时选 `去「吟游唱针」听唱片吧`，事件名 `全金属音浪`，在六分街唱片店找安东。
- 对话中选 `震撼人心的质感`，加一次好感，完成对话再提升一次。
- 用途：证明第二个唱片店事件只换数据，不换 Python 代码；不开实机开关。

## 证据盘点（本机、只读）

- 联系人、DM 回复、未选与已选时段、已排期卡片及绳网日程均有实拍。首条验证路线为「猫与狗与邦布与熊」，当天选中的日程要求与本在光映广场观景看台见面。该日程画面看不到约会的具体日期与时间。[画面和样本](screens/README.md) · [原始 capture 与引用](../../plans/reports/inventory-261202-2215-od-test-captures.md)
- 「上午」选中态有实拍。玩家手动选择，OD 的后续点击落在已选的按钮上。需要补拍 OD 使选中态改变的前帧、输入记录和稳定后帧。[选时段证据](screens/knock-knock.md#dm-会话)
- 现有配置可对照联系人区域、OD 对话框结构与已登记的「六分街/音像店」点位。后续以 PlayCover 当前事件画面校准。[插件 screen_info](../screen_info/)

### 缺失证据（保持 unverified，需要 PlayCover 实拍）

| 缺失 | 影响 | 需要的采集 |
|---|---|---|
| 当前目标日程、明确失效或消失、读不清的对照 | S0–S3 在实机上的判定 | 同一目标条目与详情、可验证的日期时间，以及过期前后帧。剩余邀约次数在联系人页读。 |
| 目标音像店选项及路线上对应的时段卡 | S4 | 目标回复帧和选中后标题一致的卡片。核验 OD 选时段时另取 OD 输入前后帧。 |
| 游戏内时钟与赴约条件的对应 | S5 | 同一约会的 HUD 与当前日程，覆盖未到和可赴约两态。 |
| 从传送落点到可交互的路线 | S6 | 落点帧 + 交互提示帧 |
| 回复条在 PlayCover 触控界面的真实位置 | S8 的区域（观察层无默认区域，不配齐就失败关闭、零输入） | 对话含选项帧（OD 区域是 Windows 版） |
| 中性步骤 q1/q2/q4 的选项文字与每步对话行 | 真实 Ben 离线走不通中性步（`neutral_step_unevidenced`），只能停手 | 每步各一帧含选项 + 对话行 |
| 安东被选中的右侧卡片 | 安东数据仅用于离线，联系人行已实拍 | 同帧记录选中联系人和右侧卡片。 |
| encounter 对话/结束画面的 screen recognizer | 没有它实机一律 unknown，不能点击不能完成 | 对话画面、结束画面实拍帧各若干，用于校准识别规则 |
| 事件结束专属画面（终止 vs 对话中） | S10 | 结束前后各一帧 |
| 对话 1、2、4 的中文文字 | 仅文档完整性（中性规则不依赖文字） | 对话帧 |

## 状态到验收检查的对应

| 状态 | 验收检查 | 状态 |
|---|---|---|
| S0 | `test_trust_app_target`、`test_trust_engine`：日程选择事件；使用旧路线时，日期与时段缺失即停手 | 日程标题、角色和会面地点有实拍 |
| S1 | `test_trust_engine`：确认缺席时零输入停手 | 离线；实机 unverified |
| S2 / S3 | 别的约会 / 读不出 → `STOP`，零输入 | 离线；实机 unverified |
| S4 | 唯一回复 + 唯一时段 + 重启后不重发 | 离线；实机 unverified |
| S5 | 实机 Transport，无离线等价物 | unverified（路线 unknown） |
| S6 | 无离线等价物 | unverified |
| S7 | `test_trust_flow`：无回复条时只点推进点 | 离线（合成帧） |
| S8 | `test_trust_decisions`、`test_trust_flow`：乱序 / 缺失 / 重复答案、无证据零点击、确认循环、点击不确认不记进度 | 离线（合成文字 + 真 OCR 合成帧）；实机 unverified |
| S9 | 中途信赖上升不记完成 | 离线 |
| S10 / S11 | 重复结束帧只计一次；重启后只计一次；后来的另一个约会可以再计一次 | 离线（合成结束锚点）；Ben 真实结束锚点 unknown |
| S12 / S13 | 不计完成 / 零输入 | 离线 |

合成测试**不证明**传送、触控命中范围或游戏完成；真实 OCR 的合成帧只证明 OCR 对测试里渲染的字有效，不是 PlayCover 实拍。

## 目标模式集成（Phase 3，opt-in，默认关）

`ben_trust_enabled` 默认关闭。开启后先从「绳网 / 日程」选中当前约会。入口读取当前画面，
因此光映广场路线也可从已追踪目标的大世界或已核对的中途对话接手。
`ben_trust_period` 用于邀约流程。关闭目标模式时走普通多角色邀约流程。

### 实机证据端口（TrustPorts）

赴约模式的 `read_schedule` 读取右侧唯一同名信赖行、左侧标题及同一详情中的角色和会面地点。
该条目决定使用哪份本的事件档案。选择「猫与狗与邦布与熊」时，会面地点为光映广场观景看台。
接手日程会保留未确认邀约记录。光映广场使用当前日程的纸飞机和地图面板。
音像店走原来的日期／时段和地图点位校验。
[日程画面与对照样本](screens/schedule.md)

### 学习模式单次邀约前的会话扫描

会话扫描用于学习模式的已授权单次邀约前检查，读取的是会话中的待办证据。
实拍观察：已有约会的预览行以「[待办]」开头（行距名字行 33~35px）；联系人 tab 有
「剩余邀约N/3」而会话 tab 没有；联系人真实显示名有长名（卢西娅·艾洛温）也有短名
（南宫羽）——所以 Ben 别名集保持「本」和「本·比格」仅相等匹配。

列表读取不是只看第一屏：`trust/list_scan.py` 做有界双向扫描（默认每方向步长 2、
总滚动预算 14、末端要连续 2 次读到同一签名）。它不假设 macOS/PlayCover 滚轮符号：
先 `+step` 再 `-step`，哪边真的移动由视口签名变化证明。完整性必须同时满足：
至少移动过一次、两个方向都到稳定端、相邻不同视口至少共享一个行名（无跳页缺口）、
两个端点签名不同、预算没耗尽。静止视口永远不算完整 —— 短列表一屏放下和滚轮坏了
在证据上无法区分，所以失败关闭。扫描不完整时仍保留已读到的 `[待办]` 正向条目
（他人约会仍 => DIFFERENT/停手），但 `empty_confirmed=False`；只有完整扫描且没有
`[待办]` 行时，empty_confirmed 才表示「完整证据扫描无待办行」并允许进入邀约分支。
每次滚动前都过 pause/stop 闸门。会话预览没有日期/时段，赴约接手的身份来自当前日程。

**实机标定更新（2026-11-28 PlayCover 真跑）**：在这台机器上正 delta 在列表顶端是
no-op、负 delta 揭示后面的行（每 -2 约走 1~2 行/5 行视口）——但扫描仍不假设符号，
`first_moving_sign`（+1/-1/0）只是每次运行学到的证据并写进日志。真实列表远长于
14 步，所以参数调整为步长 3、总预算 45、稳定读数 2（`TRUST_SCAN_STEP/
TRUST_SCAN_MAX_SCROLLS/TRUST_SCAN_STABLE_READS`）。两条实测噪声对策：
- **待办条目跨视口累积**（`ScheduleEntryAccumulator`）：早期视口读到的 `[待办]` 行，
  之后同名行被边缘裁切/空预览再现绝不会删掉它（真实缺陷：南宫羽的待办曾被
  latest-wins 冲刷成 entries []）。限制：如果之后同一行清晰显示的是另一个非待办预览，
  我们仍保留早前的待办证据（trace 里会记 preview updated）——宁可保守停手也不丢证据。
- **OCR 噪声容忍**：'…'/'...'/'[图片]' 开头的消息残段不进签名/重叠集合（保留在原始行
  供日志）；重叠判断用宽松行名相等（归一化去括号标点后相等，或长度>=3 仅差一字，
  覆盖 克垃蕾/克拉蕾、「牧主人/「牧羊人」）。

**第二次实机扫描（2026-11-28 08:28）证据与对策**：列表很长（60+ 会话），step3/45
到不了底部 => 参数升为 **步长 4 / 预算 70**（每步约走 2 行，仍保有重叠；一旦真产生
跳页，overlap 规则报 'gap' 失败关闭）。初始视口的 '0' 是图标 OCR（无预览行），
它的消失曾造成伪移动 first_moving_sign=+1 => 现行规则：单字符纯 ASCII 数字/符号
永远不算行；其他单字符名（真实角色 哲 存在）只有带非空预览才算行。
已完成约会的标记是 **[已办]**（如 [已办]繁星之下、[已办]在电影院约会吧），只作证据
日志，绝不进 entries。**Ben 的行「本」真实存在**（约第 30 滚处，附近还有安东）——
所以扫描加了 `stop_when`：任何视口出现 Ben 别名整名相等行即停扫（永不 complete），
唯一匹配时对该行名字中心点**一次**（read-only 会话查看，绝不碰邀约/确认按钮、不在
DM 里滚动），随后记录右侧 CHAT_AREA 全部文字并存调试图（knock_knock_trust_ben_dm）。
0 个或 >=2 个匹配 => 不点。扫描同时记录 Ben/Anton 行在各视口的预览集合和
[待办]/[已办] 统计（名字+标题）作证据。

**Ben 专属缺席证明（2026-11-28 09:03 实机）**：Ben 的 DM 可以完整读到底
（结尾标记「以上为最新」，实机 OCR 常带前缀如 '-以上为最新'，按归一化包含判）
且没有任何约会卡片/入口文字（[待办]/开始邀约同行/查看日程/加入日程/赴约对象）
=> 结合全表扫描也没看到任何 [待办] 行，证明「Ben 今天没有约会」= ABSENT。
注意：这**不是**聊天列表底部的证明 —— 列表底部仍未到，但 Ben 的行已找到，
其余行与 Ben 有无约会无关。结尾标记读不到会重读一次（最多 2 次）。
反例全部失败关闭：DM 里有约会相关文字、读不到结尾、或别人有 [待办] 行。

**旧邀约节点的联系人查找（实机证据）**：切到联系人 tab 后列表回顶、选中不保留，
所以联系人查找用同一个方向无关扫描找 Ben 别名行（`_target_seek_contact`，
替代 legacy 滚顶+翻页 —— legacy 正 delta 在这台 PlayCover 上根本不翻页，但
默认模式路径一字未动）。命中唯一在线别名行点一次（只选卡片）；重名/忙碌/
找不到/阻断全部停手零点击。旧邀约节点没有下游端口时会报 `invite_gates_unavailable`。

**底边行状态遮挡（实机 2026-11-28 09:19）**：联系人列表里目标行可能停在视口底边、
状态行被「全部联系人」底栏遮住（实机帧：本·比格 y845、无状态行、底栏 y892）——
这也确认了 Ben 的联系人为长名「本·比格」。状态读不到 ≠ 忙碌：目标模式最多做 2 次
小步 nudge(-1) 把行推上来重读（每次滚动前过暂停/停止闸门），露出状态后按新位置
点击；2 次后仍读不到或行消失/不唯一 => `target_status_unreadable` 零点击停手。
状态读不到时绝不点击。

除上述 PlayCover 光映广场适配外，旧赴约路线的端口仍需注入：

| 端口 | 缺的实机证据 |
|---|---|
| `screen_recognizer` | 赴约对话/结束画面识别器（需实拍帧校准） |
| `encounter_regions` | 对话选项/对话行/结束区几何（PlayCover 未标定） |
| `advance_point` | ADVANCE 推进对话的点击点 |
| `travel_gate` | 游戏时钟/约定时间证据（到点才出发） |

音像店的结束画面证据与中性步骤文字仍待实拍。时段 ✓ 有实拍，OD 主动改变选中态仍待验证。

### 端口补充（Phase 3 复审后）

新增 inert-by-default 端口：`open_schedule`（导航到日程页，核对邀约结果用）、
`period_buttons`（时段按钮文字+位置+选中态证据）。严格化：邀约按钮只认按钮区唯一
文字证据（无兜底坐标）；邀约回复必须落在检测到的白色选项条内部、点过一次绝不重点；
时段按按钮选中态验收、DISABLED 不点、别的按钮已选中不点；加入日程不计数 —— 计数在
「目标-核对邀约结果」用日程页证据双重核对后（时间必须等于配置时段）。目标模式终态
全部汇入零输入的「目标-结束」，绝不进 legacy「结束」（它会点关闭/取消）；
暂停与停止都阻断目标模式一切输入。

## 事故 2026-11-28：邀约中途窗口关不掉；禁止链式坐标点击

实机事故：Ben 邀约进行到一半，DM 里挂着待回复的 REPLY 选项组。此时 knock knock
窗口**用 X 关不掉** —— 点 X 界面原样留着。一次本意点大世界「...」按钮的坐标点击
(1425,892) 因此落在了回复条上，误选了一个目的地选项，把对话带偏。

由此定下目标模式的硬规则（仅 `ben_trust_enabled` 时生效，默认模式一字不动）：

1. **绝不链式坐标点击**：任何依赖上一次点击结果的后续输入，必须先对**当前画面**
   取得正向身份，并用 `_confirm_transition`（有界 fresh 截图、暂停/停止闸门）
   确认预期转移已经发生；确认不到 => 停手，零后续输入。
2. **待回复 = 全局禁输入**：knock knock 会话区出现 `REPLY` 标签（待回复组）时，
   开始节点 / 唤出节点 / 核对日程节点一律停止 `pending_invite_dialogue`，
   零点击（不点 tab、不扫描、不点行、不调 Transport）。重跑在真实跑偏帧
   （step3/step4 fixtures）上也不发任何输入、绝不碰任一选项。
3. **世界入口点击需要大世界正向身份**（OD 既有画面识别 `大世界-普通`，认不出 =>
   `world_not_identified` 零点击）；点完必须确认进 knock knock，否则
   `open_not_confirmed`。
4. knock knock 已打开时开始节点**不调 Transport**（Transport 的回大世界逻辑会发点击）。
5. Ben 缺席证明在 DM 文本含 `REPLY`/`[回复]` 时**不成立**；扫描/寻人循环在
   待回复可见时绝不点击。
6. 目的地步骤（实机帧证据「在哪见面？」）里目标锚点（音像店选项）**不存在** =>
   `destination_option_absent` 零点击 —— 实机观察到目的地步只给了
   「去看电影吧！.../暂时没想好呢」两个选项，没有「一起去埃珐的音像店听CD吧？」。
   注意区分：攻略记载「暂时没想好呢」映射到另一个事件「猫与狗与邦布与熊」，
   电影院也是别的事件 —— 观察证据与攻略映射保持分开，不互相推证。
7. 开场/措辞等中性 REPLY 步骤（step1/step2）插件**绝不自主点击** =>
   `invite_step_not_evidenced`。这些步骤当时是 probe 驱动的，单次观察不足以
   标定中性开场，禁止据此校准。

真实帧存档：`tests/fixtures/live_ben_invite_step1_openings_ocr.json`（开场）、
`step2_phrasing`（措辞）、`step3_destination_no_target`（目的地步无目标选项）、
`step4_diverted`（跑偏后）。

## 2026-11-28：信赖里程碑 vs 邀约 —— DM 回复是路线不是奖励（owner 定稿）

- 邀约 DM 里的回复选项是**路线选择**：不直接给信赖值，所以「直接奖励」对 DM 回复
  **不适用**（not_applicable，既不是零也不是未知），DM 回复绝不按信赖排名。
- 已识别的 NPC 遭遇里奖励可以观察；读不到读数 = unknown，绝不是零。
- 不同信赖里程碑机制可能不同：milestone 是上下文 key 的一部分，未知 milestone
  恒 'unknown'，绝不继承已知里程碑的结果。研究问题（未解）：里程碑怎么识别。
- 等阶（rank）不是任务分类器：observed_rank（当前信赖等阶）与 target_rank
  （委托目标等阶）是分开的证据字段，绝不合并。
- 活动家族（talk/fetch/deliver/other）在有 title/objective + 识别证据之前恒
  'unknown'；邀约 DM 的路线**不足以**分类后续活动。反例（攻略，非实测）：
  Anton「旧梦」是 对话+取水+送还 的混合，不是纯对话。不实现任何取物逻辑。

## 学习模式（trust_learn_enabled，opt-in 默认关）

- 被动新奇记录 `trust_novelty.jsonl`：画面文字指纹去重，新文字/新选项组合才记，
  重复只留 tiny repeat 引用；文件坏了绝不覆盖、绝不炸。
- 路线历史 `trust_routes.json`：意图在点击**之前**持久化；确认不到转移意图停在
  pending，重试/重启零点击，绝不自动重发。冲突观察全部保留。
- owner 误触证据（暂时没想好呢 → 猫与狗与邦布与熊）以 manual_probe_error 留存，
  不算策略 trial。
- 学习循环只在 Ben 的待回复 DM（头区精确别名 + REPLY 卡）里跑：新奇记录先于
  一切输入，每次至多一个剧情选择（每轮上限 12），REPLY 卡消失后只读停手，
  绝不点日程/邀约/时段。日程/时段处理需要目前不存在的实拍证据。

## 实机观察 2026-11-28：学习模式首次 live 跑通 + 约会日程卡

学习模式 live 结果（real）：循环点了归一化序第一的回复「我每天都身心俱疲」，
4 次 settle 读后收尾；Ben DM 随后出现**约会日程卡**（real 帧
`.od-test/evidence/p4_03_after_learn.png`，fixture
`tests/fixtures/live_ben_cat_dog_bumbo_bear_card_ocr.json`）：

- 卡标题「猫与狗与邦布与熊」在蓝色卡头里 —— 即 owner 误触证据链的同一事件，
  学习循环复走了同一路线。绑定只用观察到的标题（observed:猫与狗与邦布与熊），
  绝不是配置的音像店事件。
- 时段标签：上午/下午/夜晚 可点；**凌晨灰置（带图钉徽标）= 不可选**，绝不点。
- 「加入日程」在未选时段前灰置；选中后的可选视觉证据**尚未标定** ——
  学习-选时段点完时段就只读停手（learn_period_clicked_calibrating），
  绝不点加入日程，等 real after 帧校准。
- period_intent 先于点击持久化；period_clicked 已存在永不重点；
  intent 无 clicked（重启/未验收）零点击。

同时证实：DM 回复选择的路线与邀约流程汇合在同一日程卡 ——
「DM 回复是路线不是奖励」语义进一步成立。

## 实机观察 2026-11-28（2）：选中/可用视觉证据阈值

**修正（owner 确认，2026-11-28）：上午 是 owner 自己手动点的，不存在
"游戏自动选中第一个可用时段"。** 此前本节的自动选中因果叙述作废。
OD 在 11:57 那次点击 上午 (872,680) 落在 owner 已选中的时段上，是 no-op ——
**OD 主动改时段的行为至今没有 live 覆盖，标记 UNVERIFIED**。

现行行为（修正后）：配置时段未选中（无选中或别的时段被选中）=> OD 必须
主动点配置时段一次，点后在 fresh 帧上验收"配置时段选中 + 其余未选 +
加入日程可用"，缺一不可，否则停手不重试；已正确选中 => 跳过冗余点击，
只记录 verified_selected_source_unknown（不断言是谁选的）；两个及以上
选中或分类歧义 => 零点击停手。绝不假设默认选中，绝不等待任何自动选中。

观察事实保留（这些是 real 像素证据，与谁点的无关）：p4_03 刚出现时无选中、
加入日程灰置；p4_04..06 上午带对勾徽章和黄绿高亮、加入日程变可用。

real 帧标定的视觉证据（UID 涂黑 PNG 存 tests/fixtures/）：

- 选中证据：时段按钮区（标签 x±80, y−125..+25）黄绿高亮像素占比
  （R>150 且 G>170 且 B<120）：选中 0.368/0.38，未选 0.042/0.035/0.0。
  卡有脉冲边框 => 阈值宽松：selected >= 0.20，unselected <= 0.10，中间带 ambiguous。
- 加入日程可用证据：条区（x±200, y±35）灰度 max>=200 且 >150 占比 >= 0.015
  （实机 255/0.031）；不可用 max<=130 且占比 0（实机 105/0.0）。
- 注意：插件 screenshot 管线输出 RGB 转 BGR；cv2.imread 读 PNG 已是 BGR，
  测试 harness 必须实例级覆写 screenshot，否则红蓝颠倒、颜色证据全废。

## 实机观察 2026-11-28（3）：已排期卡 + 查看日程（real 帧 p4_09）

加入日程成功后，日程卡变为已排期状态：标题 猫与狗与邦布与熊 仍在卡头 (1158,512)，
时段按钮和 加入日程 全部消失，卡内只剩一个 查看日程 按钮 (1155,587)；
左侧列表行显示 [待办]猫与狗与邦布与。real 帧与 OCR 存
tests/fixtures/live_ben_card_scheduled.{png,ocr.json}（UID 已涂黑）。

学习-查看日程（owner 批准的仅一次只读查看）：意图先落盘，恰一次点击 OCR 条目中心，
点后 4 次 fresh 读零输入，绝不点关闭/X/返回/前往；只按 OCR 原文摘录
evidence_quotes（含 月/日/星期/时/分/地点/沿江/步道/剩余/已到/过期 等词的标签），
到期状态绝不推断，非字面写出即 unknown。查看后画面原样保留。

## Luồng thẻ danh bạ `邀约同行` (Accompany invitation): Nangong Yu và Lucia (quan sát live 2026-12-03)

Mục này dành cho gói quest (Companion Quest Runner, nhánh quest-only). Luồng legacy (`日程` (Schedule) rồi nút máy bay, nhánh Ben ở trên) giữ nguyên hành vi hiện có; mục này không thay đổi nó. Nguồn: `plans/reports/observation-261203-nangong-yu-companion-flow.md`, `plans/reports/observation-261203-lucia-trust-flow.md`, ảnh/OCR trong `tests/fixtures/quest/` (xem `tests/fixtures/quest/MANIFEST.md`). Nhãn nguồn như phần trên: **observed** = đã thấy ở PlayCover, **unknown** = chưa có bằng chứng. Tọa độ hệ 1920×1080.

### Điều kiện bắt đầu (observed, chủ dự án + live 2026-12-03)

- Knock Knock mở được từ world thường bất kỳ (ở Lumina Square/Chenghui Ping); không cần `录像店` (Video store). Chỉ áp dụng cho quest-only.
- Mở bằng nút `...` ở khoảng (1417,901) (crop `evidence_lucia/knock_entry_zoom.png`; giá trị cũ trong `AGENTS.local.md` của repo OD là (1425,892), lệch ~8 px, chưa phân định).

### Chuỗi bước theo thứ tự

| # | Màn | Hành động | Vị trí | Bằng chứng / độ chắc |
|---|---|---|---|---|
| 1 | Danh bạ, tab nhân vật, chọn người có thẻ `[待办]` (To-do) | Chỉ đọc: thẻ có tiêu đề (`特供食谱` (Special-supply recipe) cho Lucia, `大富翁南宫羽` (Tycoon Nangong Yu) cho Nangong Yu) và `赴约对象` (Date partner) | — | observed, ảnh `L02`, `N01` |
| 2 | Thẻ | Bấm `开始邀约同行` (Start inviting companion) | ~(1154,769) | MỘT lần (Nangong Yu). Lucia: có bấm, báo cáo không ghi tọa độ |
| 3 | Hộp xác nhận `是否向…发出邀约同行？` (Send a companion invitation to …?) với `取消` (Cancel) / `确认` (Confirm); không nhắc trừ lượt/tiền/tài nguyên | Bấm `确认` (Confirm) | ~(1151,650) | MỘT lần (Nangong Yu). Lucia: có bấm `确认` (Confirm), không ghi tọa độ. Ảnh hộp chỉ có của Lucia (`L03`); của Nangong Yu chỉ có văn bản |
| 4 | Loading `NOW LOADING` rồi vào world mới gần NPC; Lucia có thêm màn đen kể chuyện `和卢西娅在澄辉坪随便观门口见面了` (Met Lucia at the entrance of a Chenghui Ping shop) | Chờ, không input | — | observed hai nhân vật; ảnh intertitle `L04` |
| 5 | World: HUD `邀约同行 ACCOMPANY` (Accompany), tracker `和…见面` (Meet …), dấu sao tím trên minimap | Đi tới NPC bằng minimap (xem `plans/reports/prototype-261203-minimap-navigator.md`) | joystick tâm ~(381,778) | observed; một lần mỗi nhân vật |
| 6 | NPC có nhãn kèm mũi tên `◀名字▶` (name with arrows) | Bấm tương tác | (1577,803) | HAI lần thành công, hai nhân vật (khi nhãn có mũi tên). Với Nangong Yu hai click lúc nhãn KHÔNG có mũi tên không vào hội thoại |
| 7 | Hội thoại | Tiếp tục bằng nút `»` | ~(1524,960) (Lucia), ~(1545,977)–(1555,980) (Nangong Yu) | hai vùng gần nhau, chưa chốt một điểm |
| 8 | Lựa chọn | Nangong Yu: lựa chọn đầu ở ~(1500,560) (ở lượt 2 lựa chọn đầu mở đầu: (1579,657) và (1500,565)); Lucia: không ghi tọa độ | — | Nangong Yu: các lựa chọn là hỏi làm rõ, chọn theo quy tắc "đầu tiên"; ảnh hưởng tới Trust: unknown |
| 9 | Toast `信赖度提升` (Trust increased) hoặc `信赖度大幅提升` (Trust greatly increased) + `Good job!` ở trên giữa | Chỉ ghi nhận | — | Nangong Yu: ảnh `N09`. Lucia: chỉ OCR, ảnh không hiển thị toast |
| 10 | Về world, tracker thành `自由同行` (Free companion), HUD `邀约同行` (Accompany) còn | Có thể thoát đồng hành | — | observed hai nhân vật (Nangong Yu: tracker không đổi trong lúc chưa xong, rồi đổi sau hội thoại) |
| 11 | Bấm nút cam (mũi tên quay lại) ở HUD | Mở panel `ACCOMPANY LOG` (Accompany log); toggle `代理人是否跟随` (Whether the agent follows) OFF | ~(362,71) (không phải (410,70)) | MỘT lần tọa độ (Nangong Yu); trình tự giống ở Lucia |
| 12 | Panel | Bấm `退出同行` (Exit companion mode) | ~(970,735) | MỘT lần tọa độ (Nangong Yu); Lucia cùng trình tự |
| 13 | Hộp `是否结束与…的同行邀约？` (End the companion invitation with …?) với `取消` (Cancel) / `确认` (Confirm) | Bấm `确认` (Confirm) | ~(1114,625) | MỘT lần tọa độ (Nangong Yu); Lucia cùng trình tự; không có chữ mất lượt/tài nguyên |
| 14 | Loading rồi world thường: HUD mất `邀约同行` (Accompany), góc trái trở lại ngày/giờ | Kết thúc | — | observed hai nhân vật; ảnh `L15`, `N15` |

Độ chắc tọa độ: chỉ (1577,803) được xác nhận thành công hai lần ở hai nhân vật. Các tọa độ còn lại mới có một quan sát tọa độ (Nangong Yu), trình tự được xác nhận hai lần. Chưa tọa độ nào được xác nhận hai lần bằng hai lần bấm cùng một điểm có ghi tọa độ.

### Phát hiện phụ

- Nút máy bay trong `日程` (Schedule) bị chặn khi đang đồng hành: hộp `正在邀约同行中，功能暂时无法使用` (Currently accompanying; function temporarily unavailable) với `确认` (Confirm). Quest-only không dùng nút này.
- Nhãn NPC trơn (không mũi tên) chưa chắc tương tác được; mũi tên là điều kiện quan trọng hơn mẫu nút tròn (mẫu `ben-interact.png` khớp 0.97 cả khi chưa lấy nét). Ở Lucia, một nudge joystick rất nhỏ (~5 px) làm mũi tên hiện ra; ở Nangong Yu, hai xung rất ngắn.
- Trước khi hội thoại xong, minimap có dấu sao; sau khi vào `自由同行` (Free companion) không còn dấu sao (crop `extra_*_free_no_marker.png`).
- Lucia: vật cản là tượng `环状命运` (Ring of Fate), tường BOOBOX, cầu thang lên tầng trên; intertitle `和卢西娅一起去了咖啡铺。` (Went to the coffee shop with Lucia) sau lựa chọn quán. `+#20` trên bảng quán cà phê là hình vẽ, không phải Trust hay thanh toán.

### So sánh ba nhánh

| Nhánh | Cấu trúc | Trust | Kết thúc | Ghi chú |
|---|---|---|---|---|
| Ben | Vào từ `日程` (Schedule) rồi `前往` (Go to); NPC/hội thoại tương đối tĩnh (theo báo cáo Ben cũ; chưa kiểm lại hôm nay) | Có thông báo Trust | Game về world sau 4 cú bấm thoại; không có bằng chứng về `自由同行` (Free companion) | nhánh baseline, không có chế độ `自由同行` (Free companion) theo báo cáo Ben cũ |
| Nangong Yu | Thẻ danh bạ, mời, đi bộ tới NPC, 3 lựa chọn (cộng 2 lựa chọn mở đầu), toast Trust | `信赖度提升` (Trust increased) | `自由同行` (Free companion) rồi thoát | nhánh hội thoại chuẩn |
| Lucia | Thẻ danh bạ, mời, intertitle, theo NPC qua chợ và lên cầu thang, lấy nét khó, intertitle, chọn quán cà phê, cảnh nếm | `信赖度大幅提升` (Trust greatly increased) | `自由同行` (Free companion) rồi thoát | cần follow + nudge lấy nét + intertitle + lựa chọn quán |

### Điều chưa chắc (unknown)

- Mỗi nhân vật mới chạy MỘT lần; thẻ chỉ chạy được một lần mỗi lần mời (tối đa 3 lời mời/ngày), nên chưa kiểm lặp lại.
- Điểm hẹn và vật cản có thể đổi giữa các lần (NPC di chuyển, người qua lại, vật cản nhỏ có thể chặn một hướng).
- Lựa chọn hội thoại khi NPC đứng giữa phố/lối đi (chắn đường, ở chân cầu thang): chưa có quan sát; báo cáo Lucia chỉ ghi NPC "ở đầu cầu thang" (`level_mismatch`).
- Ảnh hưởng của đáp án lên mức Trust: unknown (hai lựa chọn mở đầu của Nangong Yu chưa có ảnh; hộp xác nhận mời của Nangong Yu chưa có ảnh).
- Ben không có chế độ `自由同行` (Free companion) theo báo cáo Ben cũ; chưa kiểm lại.

## Companion Quest Runner (quest-only)

Phần này mô tả nhánh quest-only ở Phase 8. Nhánh này **không** `Transport` (teleport), **không** đọc `剩余邀约` (remaining invitation count), và chỉ chạy được khi người chơi đã có thẻ danh bạ `[待办]` (to-do) phù hợp.

### Bật/tắt

- `quest_runner_enabled`: công tắc duy nhất hiện trong flyout cài đặt. Mặc định tắt. Bật = quest-only: bỏ qua luồng legacy và chỉ chạy nhiệm vụ đồng hành.
- Các cờ sau chỉ sửa trong file cấu hình, không có UI ở v1:
  - `quest_character_ids`: danh sách `character_id` được phép; rỗng = mọi hồ sơ đóng gói sẵn.
  - `max_quests_per_run`: tối đa mỗi lượt, kẹp 1..3, mặc định 3.
  - `quest_allow_imported`: mặc định tắt; Phase 8 chỉ giữ cờ/cảnh báo UI, chưa có loader hồ sơ nhập. Chỉ bật cho JSON bạn đã tự audit.
  - `quest_dry_run`: chỉ đọc đúng một khung, ghi intent `dry_run`, không input.
  - `quest_perception_probe`: chỉ chụp/đo shift/heading/marker tối đa 5 phút, không input.
  - `quest_dry_run` + `quest_perception_probe` cùng bật ⇒ `config_conflict`.

### Chuỗi node quest-only

Khi cờ bật, `传送到录像店` (Teleport to video store) không teleport mà trả `同行模式` (Companion mode):

1. `传送到录像店` (Teleport to video store) → `同行-运行` (Companion run) với `同行模式` (Companion mode).
2. `同行-运行` (Companion run) kết thúc bình thường ⇒ `同行完成` (Companion run done) → `同行-确认` (Companion confirm).
3. `同行-确认` (Companion confirm) chỉ đọc danh bạ, đối chiếu `[已办]` (done) và đóng khóa; xong ⇒ `同行已确认` (Companion confirmed) → `结束` (End).
4. Mọi mã dừng nhóm C/D, từ bất kỳ node quest nào, ⇒ `同行停止` (Companion stop) → `同行-停止` (Companion stop). Node này không click, không joystick, không đi qua `结束` (End), và trả `round_fail(<mã>)`.

Seam `转同行` (To companion) đã được định nghĩa nhưng **chưa nối thật** vào luồng legacy; việc nối/xóa entry quest-only tạm thời thuộc Phase 11.

### Đọc trạng thái khóa trong `quest_progress.json`

Mỗi mục là một khóa `<character_id>|<event_id>`:

- `INVITE_UNCONFIRMED` (`invite_unconfirmed`): đã ghi ý định mời nhưng chưa xác nhận được là game thật sự vào đồng hành. Nếu gặp lại, runner dừng `possible_prior_invite` để tránh mời trùng.
- `IN_PROGRESS` (`in_progress`): đang trong nhiệm vụ đồng hành.
- `COMPLETED` (`completed`) / `PENDING_VERIFY` (`pending_verify`): phần chơi chính đã xong hoặc xong nhưng chưa thấy Trust; chờ đối chiếu `[已办]` (done).
- `CLOSED_DONE` (`closed_done`): đã thấy `[已办]` (done) và đóng khóa.
- `CLOSED_EXPIRED` (`closed_expired`): reserved cho hết hạn; v1 chưa phát sinh.

Không có UI reset ở v1. Lối thoát cuối cùng: kiểm tra game thật đã không còn lời mời/tình trạng treo, rồi **tự tay xóa đúng mục** trong `quest_progress.json`. Không xóa cả file nếu còn mục khác cần giữ.

### Hướng xử lý khi dừng C/D

| Mã | Hướng dẫn cho người chơi |
|---|---|
| `config_conflict` | Tắt bớt một trong quest/Ben/học/clock; không bật đồng thời dry-run và probe. |
| `dry_run` | Đây là chế độ chỉ kiểm tra; tắt `quest_dry_run`/`quest_perception_probe` nếu muốn chạy thật. |
| `user_stop` | Bạn đã pause/stop; game giữ nguyên, xử lý xong rồi chạy lại. |
| `possible_prior_invite` | Có dấu hiệu một lời mời cũ chưa kết thúc; tự kiểm tra game, kết thúc thủ công nếu cần, rồi xóa đúng mục khóa. |
| `progress_unreadable` | `quest_progress.json` hoặc thư mục dữ liệu không đọc/ghi được; giữ lại file lỗi để đối chiếu, sửa quyền/đường dẫn rồi chạy lại. |
| `runlog_unwritable` | Không ghi được `quest_runs/`; kiểm tra quyền thư mục và dung lượng đĩa. |
| `profile_invalid` | Không có hồ sơ hợp lệ; kiểm tra `quest_character_ids` hoặc file hồ sơ. |
| `unknown_choice` / `unknown_single_option` | Game đưa lựa chọn chưa có trong hồ sơ; tự chọn trong game, ghi lại ảnh/OCR để bổ sung hồ sơ. |
| `unexpected_screen` / `unsafe_screen` | Màn hình không đúng kỳ vọng; đưa game về world thường rồi chạy lại. |
| `consume_text` | Phát hiện chữ tiêu hao/thanh toán trong vùng xác nhận hoặc thẻ; runner đã không click. Kiểm tra tay trước khi chạy lại. |
| `confirm_name_mismatch` / `exit_name_mismatch` | Tên trong hộp xác nhận không khớp hồ sơ; không click xác nhận. Kiểm tra đúng nhân vật/thẻ. |
| `forbidden_screen` | Màn hình bị cấm input (shop, payment, mini-game, combat, unknown…); tự thoát về world. |
| `input_failed` | Controller từ chối input; kiểm tra cửa sổ game/PlayCover/quyền input. |
| `timeout_*`, `max_steps`, `interact_no_effect`, `unacknowledged_click` | Automation không xác nhận được tiến triển; game giữ nguyên để bạn xử lý, sau đó chạy lại hoặc xóa đúng mục khóa nếu là lời mời treo. |
| Các mã C/D khác | Mặc định: game giữ nguyên; tự xem màn hình, xử lý an toàn rồi chạy lại. |


## 小地图层级箭头

2026-12-04 实测：当任务目标是头像式标记（紫色头像环）且目标位于玩家上方一层时，头像右下角会显示一个小的白色上箭头。样本中目标被钳制在小地图圆边缘时箭头仍可能可见。

没有箭头表示同层或至少没有“上方”证据；不能反推出肯定同层。目标低于玩家时是否显示对称的白色下箭头从未实测，向下箭头目前属于未知。导航器现在还不使用这个箭头；它只作为后续识别“需要上楼/已到达屋顶”的感知证据。

- 游戏内时钟与时段限制见 [game-clock.md](game-clock.md)。

## 导航运动机制（2026-12-04）

- HUD 有两种 minimap 位置：普通大世界在 `(1486,153,1696,408)`，邀约同行在 `(1552,153,1762,408)`。插件按橙色玩家箭头质心自动识别；识别失败才回退到旧的同行位置。
- 小地图紫色虚线是可走路线提示。`quest.route` 只读取 201×201 minimap 里的路线点并按链前瞻约 30 px；`PX_PER_M=5.3` 是 57 张屋顶帧的实测中位数，带有上下层 3D 距离偏差。
- 小地图线段只是可走区域边界；楼梯不画，小物件/NPC 不画。被挡方向记忆只是按任务步、时段和粗位置键控的提示，必须靠再次移动验证，不能当永久地图。
- `touch_drag` 摇杆不会转镜头。`controller.drag_to` 的 0.2 秒水平拖动可转镜头，但成功率只有约 50–100%，所以每次都必须重新测量；该功能由 `nav_camera_face` 控制，默认关。
- 左上角 `NE` logo 有动画帧，不能作为世界画面唯一判据；导航对弱证据的非世界帧会复核最多两次，但明确对话/选项/过场证据仍立即停手。
- 橙色箭头的尖端表示角色身体朝向；黄色扇区表示镜头视野。摇杆计算仍用镜头朝向。当前离线样本不足以稳定分离箭头尖端，所以导航不直接读箭头；它把上一次摇杆推动的世界方向作为身体朝向估计（角色即使被挡住也会转向摇杆方向），镜头转动不改变身体朝向。近距离交互前若估计面向偏离目标超过 25°，会先用 0.08 秒满偏短脉冲朝目标转身，最多 4 次；只有面向误差不大于 25°，或面向未知但游戏已显示双箭头和交互按钮时，才判定可交互。该功能 `face_before_interact` / `nav_face_before_interact` 默认开。
