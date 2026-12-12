# Minimap elevation reader contract

日期：2026-12-04。范围：纯离线图像读取；不点击、不改 navigator、不碰游戏/OD/MCP。

## API

`knock_knock_mac/quest/minimap.py` 新增：

- `MarkerElevation`: `UP`、`NONE`、`UNKNOWN`。没有 `DOWN`，因为向下箭头从未见过。
- `read_marker_elevation(img) -> MarkerElevation`：
  - 找到紫色头像环，且右下角有符合尺寸/位置/形状的白色箭头连通块时返回 `UP`；
  - 找到紫色头像环但没有该箭头时返回 `NONE`；
  - 没有可用图像、找不到紫色头像环或证据不足时返回 `UNKNOWN`。

输入是任意大小的 BGR 裁剪；本批 fixture 是从 1920×1080 画面 `(1450..1800,100..420)` 得到的 350×320 裁剪。函数不要求先缩放成 201×201 小地图，因为这些裁剪包含小地图外圈和旁边 UI。

## 标签表

| crop | 人工标签 | reader 结果 | 备注 |
|---|---|---|---|
| `marker_avatar_up_arrow_ground_crop.png` | `arrow_up` | `UP` | 紫色头像环右下白色上箭头清楚 |
| `marker_elev_alley_2p1m.png` | `no_arrow` | `NONE` | 环清楚，无箭头 |
| `marker_elev_alley_2p1m_am.png` | `no_arrow` | `NONE` | 环被玩家箭头部分遮挡但仍可见，无箭头 |
| `marker_elev_alley_no_dist.png` | `no_arrow` | `NONE` | 环清楚，无箭头 |
| `marker_elev_arrived_1p5m.png` | `no_arrow` | `NONE` | 环清楚，无箭头 |
| `marker_elev_arrived_1p5m_am.png` | `unsure` | 不作断言，reader 为 `UNKNOWN` | 环太暗且被遮挡 |
| `marker_elev_coffee_shop_front.png` | `arrow_up` | `UP` | 右下白色上箭头可见 |
| `marker_elev_guangying_near_npc.png` | `unsure` | 不作断言，reader 为 `UNKNOWN` | 玩家箭头与头像/图标重叠 |
| `marker_elev_path_16m.png` | `unsure` | 不作断言，reader 为 `UNKNOWN` | 有类似箭头的白色形状，但紫色环太暗且目标贴边 |
| `marker_elev_stairwell_3p2m.png` | `unsure` | 不作断言，reader 为 `UNKNOWN` | 目标在裁剪下边缘且过曝/残缺 |

人工逐张查看了 1 张正样本和 9 张未标注裁剪；只有 6 张按“紫色头像环”规则足够确定，测试只断言这 6 张。`marker_elev_labels.json` 保存每张的标签和一句话理由。

## 阈值与校准

阈值集中为命名常量，源码注释标明只用 2026-12-04 的 6 张可确定标签裁剪校准。主要规则：

- 紫色环沿用现有紫色 HSV 范围 `(135..179, S>=70, V>=90)`，用霍夫圆候选加圆周覆盖率/环带像素数验证；
- 若膨胀后的紫色连通块能与霍夫圆对应，用连通块质心修正中心（玩家箭头遮挡中心时尤其重要）；
- 白色箭头要求低饱和高亮、连通块面积至少 25 px、宽约 4–10 px、高约 7–15 px，并位于头像中心右下方的固定像素窗口；
- 脸部大片白色通常位于中心正下方或内侧，因相对位置不符合而被排除；`alley_am` 这类亮脸样本返回 `NONE`。

## 限制

- 正向“上箭头”只有同一日期、同一 Nangong Yu 屋顶目标场景下的 2 张确定样本；泛化性未知。
- 没有向下箭头样本；不能实现或声称 DOWN。
- 目标贴在小地图圆边缘时可以工作，是因为头像环和箭头仍完整落在 350×320 裁剪内；若被裁剪边缘切断会退为 `UNKNOWN`。
- `arrived_1p5m_am`、`path_16m`、`stairwell_3p2m` 说明暗光、遮挡、贴边/过曝会让紫色环证据不足；保守返回 `UNKNOWN` 是刻意行为。
- 只有视觉感知，不包含“上箭头一定等于必须走楼梯”的导航结论。

## Stage 2（现在不做）

1. 收集更多 live 样本：不同角色、不同地图、上/下同层、贴边、暗光、遮挡，尤其确认是否存在下箭头。
2. 用更多样本重新校准阈值，并决定 350×320 原裁剪与 201×201 minimap 坐标如何统一。
3. 在 `navigator.py` 中把 `UP` 用作“目标在上方，可能需要楼梯/坡道”的证据；连续多帧一致才允许影响导航。
4. 到达屋顶后，用 `UP -> NONE/UNKNOWN` 的转移辅助判断“已到同层/到达屋顶”，但仍需距离和交互证据共同确认。
5. 只有当证据充分时才接入卡住恢复策略；本次没有修改 `navigator.py`。
