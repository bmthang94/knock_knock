# Live observation: Nangong Yu Trust level-up `天使长的假日` (in progress)

Date: 2026-12-04 (game Tuesday PM -> Wednesday AM). Driven by hand through the zzz_od MCP. Plugin runner was NOT used. Status: PARTIAL (reached the rooftop leg, not finished).

## Setup / game clock facts (observed)
- Entry: schedule tab shows `[信赖]天使长的假日`; world tracker text `「妄想天使」的成员们似乎在争执着什么，向她们问问情况吧` with `[点击]前往任务目标` at about (219,255) (moves to (219,222) when the tracker text is one line). Clicking it opens the map (`前往` at (1739,858)); `前往` auto-travels to about 1.5 m from the first meeting.
- At 下午 (Tuesday) the idols (爱芮, 千夏, 南宫羽) were present but no dialogue could be started (single-source guide says the event is 上午 only). Not proven that time was the cause; interaction attempts at that time may also have failed due to positioning.
- Clock change test: HUD icon (396,92) -> Switch Mode -> tile `次日上午` (797,832) -> `调整时段` (961,920). Result: weekday 星期二 PM -> 星期三 AM. `剩余邀约` stayed 2/3 before and after. The adjust button was enabled (white text) when a different tile was selected; the description under the clock changed to `说不定会有什么事件发生.` for the next-day morning tile. Loading after the click took under 8 s.
- After the change the interaction worked: dialogue started when the label of one idol (千夏) was close to the screen center; first attempts at 下午 with centered labels did not start dialogue (not conclusive).
- A random street cat `小黑` (choices `掏出猫罐头..` / `上前撸一撸…`) was triggered by a stray interact click; picked `上前撸一撸…` (no item used).

## Dialogue 1 (outside 404, speakers 千夏/爱芮/南宫羽; screen name read as 咖啡店)
Choices seen (picked = first listed unless noted):
1. 南宫的确有些疲惫哦 | 南宫吃瘪啦？ (picked first)
2. 要怎么监督？ | 听起来是个艰巨的任务呢 (picked first)
3. 我会尽力监督的 | 南宫就交给我吧 (picked first)
4. 你想去哪? | 今天由你说了算 (picked first)
Then intertitle `爱芮和千夏回到了「404」，只留下被放逐的南宫队长在原地。` needed a click near center (960,540). Tracker then became `前往光映广场，监督南宫的休息行程`.

## Dialogue 2 (光映广场, with 南宫羽; started by interact when her label was near x 893)
5. 南宫是这里的熟客？ | 南宫很熟悉这家店? (picked first)
6. 南宫记得真清楚 | 不愧是大家的队长 (picked first)
7. 大家的感情真好 | 你笑得太明显啦 (picked first)
8. 不想工作是件难事吧? | 已经成为习惯了？ (picked first)
9. 只是太投入了 | 南宫需要一个开关 (picked first)
Tracker then became `前往光映广场咖啡店的天台`; quest description `南宫心中总是装满了关于「妄想天使」的工作行程，陪她到安静的地方散散心吧.`

## Where it stopped
- `前往` brings the player to the coffee shop front (`咖啡店` door label). Interacting with it opens the coffee shop order menu (汀曼特调, 浓缩咖啡 `每日免费一杯`, `点单`): do NOT use that for this quest; backed out with the return button (116,55) with no purchase.
- The rooftop (`天台`) is not reachable by that door. The minimap shows a purple dotted route path; distance indicator showed 16 m after moving left twice. Not yet resolved: where the stairs to the rooftop are, whether Nangong follows or waits on the roof, further dialogue, Trust result (Portfolio screen `9/29` before).

## Concerns
- All choices were picked by position (first option), no preferred-answer evidence; the second option of every choice is unverified.
- The 8 + 1 choice prompts above are not written into any profile yet; this event is a schedule-started `[信赖]` upgrade event, not a type-B card, so it likely needs a profile kind that does not exist yet.
- Navigation relied on auto-travel (`前往`) plus pulses; the minimap route path is not used by the plugin.
