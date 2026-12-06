# Live observation: Nangong Yu Trust level-up `天使长的假日` (in progress)

Date: 2026-12-04 (game Tuesday PM -> Wednesday AM). Driven by hand through the zzz_od MCP. Plugin runner was NOT used. Status: DONE manually (event completed); plugin runner NOT used.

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

## Update: completed (same day, Wednesday AM)
- Stairs: the rooftop leg needed the user to walk the character near the outdoor stairs; automated following failed (see plans/reports/nav-heading-analysis-261204.md). After that, the character stood next to Nangong Yu on the coffee-shop terrace (label `◀南宫羽▶` at x~650, not centered; interact click (1577,803) still started the dialogue).
- Dialogue 3 (terrace): choices 10-13 (all first option): 不用为难自己 | 说说也没关系; 她们只是在关心最好的队长 | 南宫给自己的压力太大了; 南宫真了不起 | 但你不需要一个人扛; 我听见了哦 | 可以多依赖我一些. Tracker then became `和南宫羽一起返回『404』音乐现场`; `前往` auto-travel took the player into the 404 venue.
- Dialogue 4 (404 venue, 南宫羽/千夏/爱芮): choices 14-17 (first option): 南宫今天很乖哦 | 除了偶尔会「工作模式」发作; 我可以继续当听众 | 随时欢迎; 我很荣幸 | 这算是升职吗?; 随时奉陪 | 下次我会更严格哦. Ended with `那么今后也请多指教吧，店长！`; tracker became `和比利交谈` (a different quest), so the level-up quest is gone.
- Evidence of Trust change: Knock Knock shows red `!` badges on Nangong's avatar and trust icon; the Trust reward panel (click the smiley icon at about (1478,505)) lists `提升信赖至『亲近』可领取` with a `领取` button at (1262,452) (30 + 10000), and `提升信赖至『信赖』可领取` still `未完成`. I did NOT claim the reward. `剩余邀约` stayed 2/3 through the whole event including the next-day clock change.
- Intertitle clicks needed: `爱芮和千夏回到了「404」，只留下被放逐的南宫队长在原地。` (click 960,540).
- Open: second option of every choice unverified; 17 choice prompts total over 4 dialogues; no toast observed.
