"""One-shot: write Chinese prompt template files (*_zh/). Run from backend_server/."""
import os

BASE = os.path.dirname(os.path.abspath(__file__))

T = {
"v2_zh/wake_up_hour_v1.txt": """\
wake_up_hour_v1.txt

Variables:
!<INPUT 0>! -- Identity Stable Set
!<INPUT 1>! -- Lifestyle
!<INPUT 2>! -- Persona first names

<commentblockmarker>###</commentblockmarker>
!<INPUT 0>!

总体来看，!<INPUT 1>!
!<INPUT 2>! 的起床时间是（仅回复整点小时数字，如 8）：""",

"v2_zh/daily_planning_v6.txt": """\
daily_planning_v6.txt

Variables:
!<INPUT 0>! -- Commonset
!<INPUT 1>! -- Lifestyle
!<INPUT 2>! -- Reverie date time now
!<INPUT 3>! -- Persona first names
!<INPUT 4>! -- wake_up_hour

<commentblockmarker>###</commentblockmarker>
!<INPUT 0>!

总体来看，!<INPUT 1>!
今天是 !<INPUT 2>!。以下是 !<INPUT 3>! 今日概要计划（含大致时间，如 12:00 吃午饭、19:00–20:00 看电视）。请用中文继续列出：1) !<INPUT 4>! 起床并完成晨间例行, 2)""",

"v2_zh/generate_hourly_schedule_v2.txt": """\
generate_hourly_schedule_v2.txt

Variables:
!<INPUT 0>! -- Schedule format
!<INPUT 1>! -- Commonset
!<INPUT 2>! -- prior_schedule
!<INPUT 3>! -- intermission_str
!<INPUT 4>! -- intermission 2
!<INPUT 5>! -- prompt_ending

<commentblockmarker>###</commentblockmarker>
小时计划格式：
!<INPUT 0>!
===
!<INPUT 1>!
!<INPUT 2>!
!<INPUT 3>!!<INPUT 4>!
请用中文填写 !<INPUT 5>! 后面的活动内容。""",

"v3_ChatGPT_zh/generate_hourly_schedule_v2.txt": None,

"v2_zh/task_decomp_v3.txt": """\
task_decomp_v3.txt

Variables:
!<INPUT 0>! -- Commonset
!<INPUT 1>! -- Surrounding schedule description
!<INPUT 2>! -- Persona first name
!<INPUT 3>! -- Persona first name
!<INPUT 4>! -- Current action
!<INPUT 5>! -- curr time range
!<INPUT 6>! -- Current action duration in min
!<INPUT 7>! -- Persona first names

<commentblockmarker>###</commentblockmarker>
请按每 5 分钟一步，列出子任务（中文）。参考格式如下：
---
示例：Kelly 在 09:00–12:00 备教案（共 180 分钟）：
1) Kelly 正在查阅幼儿园课程标准。（时长：15 分钟，剩余：165）
2) Kelly 正在头脑风暴。（时长：30 分钟，剩余：135）
…
---
!<INPUT 0>!
!<INPUT 1>!
请按每 5 分钟一步，列出 !<INPUT 2>! 在 !<INPUT 5>! 期间、当 !<INPUT 3>! 正在 !<INPUT 4>! 时的子任务（总时长 !<INPUT 6>! 分钟，中文）：
1) !<INPUT 7>! 正在""",

"v1_zh/action_location_sector_v1.txt": """\
Variables:
!<INPUT 0>! -- Persona name
!<INPUT 1>! -- Maze all possible sectors
!<INPUT 2>! -- Persona name
!<INPUT 3>! -- Persona living sector
!<INPUT 4>! -- Persona living sector arenas
!<INPUT 5>! -- Persona name
!<INPUT 6>! -- Persona current sector
!<INPUT 7>! -- Persona current sector arenas
!<INPUT 8>! -- curr action description
!<INPUT 9>! -- Persona name
<commentblockmarker>###</commentblockmarker>
任务：根据当前活动，从「区域选项」中选择最合适的区域（sector）。

规则：
* 若当前区域能完成活动，则留在当前区域；只有必须去别处时才离开。
* 必须从「区域选项」中逐字选取一项（英文原名）。

示例：散步 → {Johnson Park}；吃晚饭 → {Hobbs Cafe}
---
!<INPUT 0>! 住在 {!<INPUT 1>!}，内有 !<INPUT 2>!。
!<INPUT 3>! 目前在 {!<INPUT 4>!}，内有 !<INPUT 5>!。!<INPUT 6>!
区域选项：{!<INPUT 7>!}。
* 若当前区域能完成活动则留下；否则才外出。
* 必须逐字选自「区域选项」。
!<INPUT 8>! 正在 !<INPUT 9>!。为 !<INPUT 10>!，!<INPUT 11>! 应前往区域：{""",

"v1_zh/action_location_object_vMar11.txt": """\
Variables:
!<INPUT 0>! -- Persona name
!<INPUT 1>! -- Persona's current arena
!<INPUT 2>! -- Persona's current sector
!<INPUT 3>! -- Persona name
!<INPUT 4>! -- target sector
!<INPUT 5>! -- Persona's sector's all arenas
!<INPUT 6>! -- Curr action seq
!<INPUT 7>! -- Persona name
!<INPUT 8>! -- Persona's current sector

<commentblockmarker>###</commentblockmarker>
任务：在目标 sector 内选择具体场所（arena）。

规则：
* 若当前区域能完成活动则留下。
* 除非必要，不要进入他人房间。
* 必须从给定列表 {…} 中逐字选一项。

示例：做饭 → {kitchen}；买咖啡 → {cafe}
---
!<INPUT 0>! 将前往 !<INPUT 1>!，可选场所：{!<INPUT 2>!}
* 当前区域能完成则留下。
* 除非必要不要进他人房间。
!<INPUT 3>! 正在 !<INPUT 4>!。为 !<INPUT 5>!，!<INPUT 6>! 在 !<INPUT 7>! 中应前往（必须从 {!<INPUT 8>!} 中选一项）：
Answer: {""",

"v1_zh/action_object_v2.txt": """\
Variables:
!<INPUT 0>! -- curr action seq
!<INPUT 1>! -- Objects available

<commentblockmarker>###</commentblockmarker>
当前活动：睡觉 → 可选 {bed, easel, closet, painting} → bed
当前活动：画画 → easel
当前活动：做饭 → stove
当前活动：看电视 → TV
当前活动：学习 → desk
当前活动：打电话 → phone
---
当前活动：!<INPUT 0>!
可选物体：{!<INPUT 1>!}
请从可选物体中选出最相关的一项（只输出英文名）：""",

"v3_ChatGPT_zh/generate_pronunciatio_v1.txt": """\
generate_pronunciatio_v1.txt

Variables:
!<INPUT 0>! -- Action description

<commentblockmarker>###</commentblockmarker>
将以下活动描述转为 emoji（最多 2 个）：

活动：!<INPUT 0>!
Emoji：""",

"v2_zh/generate_event_triple_v1.txt": """\
generate_event_triple_v1.txt

Variables:
!<INPUT 0>! -- Persona's full name.
!<INPUT 1>! -- Current action description
!<INPUT 2>! -- Persona's full name.

<commentblockmarker>###</commentblockmarker>
任务：将输入转为 (主语, 谓语, 宾语) 三元组。谓语和宾语用英文单词（与原版格式一致）。

输入：Sam 正在吃早餐。
输出：(Sam Johnson, eat, breakfast)
---
输入：!<INPUT 0>! 正在 !<INPUT 1>!。
输出：(!<INPUT 2>!,""",

"v3_ChatGPT_zh/generate_obj_event_v1.txt": """\
generate_obj_event_v1.txt

Variables:
!<INPUT 0>! -- Object name
!<INPUT 1>! -- Persona name
!<INPUT 2>! -- Persona action event description
!<INPUT 3>! -- Object name
!<INPUT 4>! -- Object name

<commentblockmarker>###</commentblockmarker>
任务：描述某人使用某物体时，该物体的状态（中文）。

步骤：
1. !<INPUT 1>! 正在 !<INPUT 2>! / 使用该物体。
2. 描述 !<INPUT 3>! 的状态：!<INPUT 4>! 正在""",

"v2_zh/new_decomp_schedule_v1.txt": """\
new_decomp_schedule_v1.txt

Variables:
!<INPUT 0>! -- persona name
!<INPUT 1>! -- start hour
!<INPUT 2>! -- end hour
!<INPUT 3>! -- original plan
!<INPUT 4>! -- persona name
!<INPUT 5>! -- new event
!<INPUT 6>! -- new event duration
!<INPUT 7>! -- persona name
!<INPUT 8>! -- start hour
!<INPUT 9>! -- end hour
!<INPUT 10>! -- end hour
!<INPUT 11>! -- new schedule init

<commentblockmarker>###</commentblockmarker>
以下是 !<INPUT 0>! 原计划在 !<INPUT 1>! 至 !<INPUT 2>! 的安排：
!<INPUT 3>!

但 !<INPUT 4>! 意外 !<INPUT 5>!，持续了 !<INPUT 6>! 分钟。请据此修订 !<INPUT 7>! 从 !<INPUT 8>! 到 !<INPUT 9>! 的日程（必须在 !<INPUT 10>! 前结束）。用中文输出修订后的日程：
!<INPUT 11>!""",

"v2_zh/decide_to_talk_v2.txt": """\
decide_to_talk_v2.txt

<commentblockmarker>###</commentblockmarker>
任务：根据上下文，判断主体是否会主动与另一人搭话。
格式：
Context: []
Question: []
Reasoning: []
Answer in "yes" or "no": []
---
Context: !<INPUT 0>!
现在是 !<INPUT 1>!。!<INPUT 2>! 与 !<INPUT 3>! 上次在 !<INPUT 4>! 聊过，话题是 !<INPUT 5>!。
!<INPUT 6>!
!<INPUT 7>!

Question: !<INPUT 8>! 会主动与 !<INPUT 9>! 搭话吗？

Reasoning: 请逐步思考。
Answer in "yes" or "no": """,

"v2_zh/decide_to_react_v1.txt": """\
decide_to_react_v1.txt

<commentblockmarker>###</commentblockmarker>
任务：给定上下文与两个选项，判断主体应选哪一项。

示例：Jane 与 Liz 是室友，都在等用卫生间 → 选 Option 1 等待。
示例：Sam 与 Sarah 去不同区域 → 选 Option 2 继续当前行动。
---
Context: !<INPUT 0>!
现在是 !<INPUT 1>!。
!<INPUT 2>!
!<INPUT 3>!
问题：以下两个选项，!<INPUT 4>! 应怎么做？
Option 1: 等待 !<INPUT 5>!，直到 !<INPUT 6>! 完成 !<INPUT 7>!
Option 2: 现在继续 !<INPUT 8>!
Reasoning:""",

"v2_zh/create_conversation_v2.txt": """\
create_conversation_v2.txt

Variables:
!<INPUT 0>! -- init_persona iss
!<INPUT 1>! -- target_persona iss
!<INPUT 2>! -- init_persona_name
!<INPUT 3>! -- target_persona_name
!<INPUT 4>! -- init_persona's thoughts
!<INPUT 5>! -- target_persona_name
!<INPUT 6>! -- init_persona_name
!<INPUT 7>! -- target_persona's thoughts
!<INPUT 8>! -- current time
!<INPUT 9>! -- init_persona curr action description
!<INPUT 10>! -- target_persona curr action description
!<INPUT 11>! -- previous convo
!<INPUT 12>! -- init_persona_name
!<INPUT 13>! -- target_persona_name
!<INPUT 14>! -- curr_location name
!<INPUT 15>! -- init_persona_name

<commentblockmarker>###</commentblockmarker>
两位角色：

角色 1.
!<INPUT 0>!

角色 2.
!<INPUT 1>!
---
背景：
!<INPUT 2>! 对 !<INPUT 3>! 的看法：
!<INPUT 4>!
!<INPUT 5>! 对 !<INPUT 6>! 的看法：
!<INPUT 7>!
现在是 !<INPUT 8>!
-- !<INPUT 9>!
-- !<INPUT 10>!
!<INPUT 11>!

!<INPUT 12>! 与 !<INPUT 13>! 在 !<INPUT 14>!。此刻他们会聊什么？请用中文写对话，由 !<INPUT 15>! 先开口：

!<INPUT 15>!: "
""",

"v3_ChatGPT_zh/summarize_conversation_v1.txt": """\
summarize_conversation_v1.txt

Variables:
!<INPUT 0>! -- init_persona_name

<commentblockmarker>###</commentblockmarker>
对话：
!<INPUT 0>!

请用一句中文概括以上对话：
这是一次关于""",

"v2_zh/get_keywords_v1.txt": """\
get_keywords_v1.txt

Variables:
!<INPUT 0>! -- description

<commentblockmarker>###</commentblockmarker>
给定一段事件或对话描述，输出 CSV 格式关键词（事实性 + 情感性，中文）。

格式：
事件或对话描述：[已给出]
事实性关键词：[填写]
情感性关键词：[填写]
===
事件或对话描述：!<INPUT 0>!
事实性关键词：""",

"v2_zh/keyword_to_thoughts_v1.txt": """\
keyword_to_thoughts_v1.txt

Variables:
!<INPUT 0>! -- current keyword
!<INPUT 1>! -- events/thoughts list
!<INPUT 2>! -- persona name

<commentblockmarker>###</commentblockmarker>
以下是与「!<INPUT 0>!」相关的事件/想法：
!<INPUT 1>!

请用一句中文、第三人称，概括 !<INPUT 2>! 对这些事件/想法的看法：""",

"v2_zh/convo_to_thoughts_v1.txt": """\
convo_to_thoughts_v1.txt

Variables:
!<INPUT 0>! -- init persona name
!<INPUT 1>! -- target persona name
!<INPUT 2>! -- convo string
!<INPUT 3>! -- init persona name
!<INPUT 4>! -- target persona name or "the conversation"

<commentblockmarker>###</commentblockmarker>
以下是 !<INPUT 0>! 与 !<INPUT 1>! 的对话：

!<INPUT 2>!

请用一句中文、第三人称，概括 !<INPUT 3>! 对 !<INPUT 4>! 的想法：""",

"v3_ChatGPT_zh/poignancy_event_v1.txt": """\
poignancy_event_v1.txt

!<INPUT 1>!: agent name
!<INPUT 1>!: iss
!<INPUT 2>!: name
!<INPUT 3>!: event description

<commentblockmarker>###</commentblockmarker>
以下是 !<INPUT 0>! 的简介：
!<INPUT 1>!

在 1–10 分之间评分（1=极 mundane 如刷牙，10=极重要如分手），该事件对 !<INPUT 2>! 的重要程度：

事件：!<INPUT 3>!
评分（只返回 1–10 的整数）：""",

"v3_ChatGPT_zh/poignancy_thought_v1.txt": """\
poignancy_thought_v1.txt

!<INPUT 1>!: agent name
!<INPUT 1>!: iss
!<INPUT 2>!: name
!<INPUT 3>!: event description

<commentblockmarker>###</commentblockmarker>
以下是 !<INPUT 0>! 的简介：
!<INPUT 1>!

在 1–10 分之间，该想法对 !<INPUT 2>! 的重要程度：

想法：!<INPUT 3>!
评分（只返回 1–10 的整数）：""",

"v3_ChatGPT_zh/poignancy_chat_v1.txt": """\
poignancy_chat_v1.txt

!<INPUT 1>!: agent name
!<INPUT 1>!: iss
!<INPUT 2>!: name
!<INPUT 3>!: event description

<commentblockmarker>###</commentblockmarker>
以下是 !<INPUT 0>! 的简介：
!<INPUT 1>!

在 1–10 分之间，该对话对 !<INPUT 2>! 的重要程度：

对话：
!<INPUT 3>!

评分（只返回 1–10 的整数）：""",

"v3_ChatGPT_zh/generate_focal_pt_v1.txt": """\
generate_focal_pt_v1.txt

Variables:
!<INPUT 0>! -- Event/thought statements
!<INPUT 1>! -- Count

<commentblockmarker>###</commentblockmarker>
!<INPUT 0>!

仅根据以上信息，列出 !<INPUT 1>! 个最重要的高层次问题（中文，可基于陈述回答）：
1)""",

"v2_zh/generate_focal_pt_v1.txt": """\
generate_focal_pt_v1.txt

Variables:
!<INPUT 0>! -- Event/thought statements
!<INPUT 1>! -- Count

<commentblockmarker>###</commentblockmarker>
!<INPUT 0>!

仅根据以上信息，列出 !<INPUT 1>! 个关于陈述中主体最重要的高层次问题（中文）：
1)""",

"v2_zh/insight_and_evidence_v1.txt": """\
insight_and_evidence_v1.txt

Variables:
!<INPUT 0>! -- Numbered list of event/thought statements
!<INPUT 1>! -- target persona name or "the conversation"

<commentblockmarker>###</commentblockmarker>
输入：
!<INPUT 0>!

从以上陈述可推断出哪些关于 !<INPUT 1>! 的高层次洞察？（中文，格式：洞察（因为 1, 5, 3））
1.""",

"v3_ChatGPT_zh/summarize_chat_ideas_v1.txt": """\
summarize_chat_ideas_v1.txt

Variables:
!<INPUT 0>! -- Current date
!<INPUT 1>! -- curr_context
!<INPUT 2>! -- currently
!<INPUT 3>! -- Statements
!<INPUT 4>! -- curr persona name
!<INPUT 5>! -- target_persona.scratch.name

<commentblockmarker>###</commentblockmarker>
当前日期：!<INPUT 0>!

!<INPUT 1>!

当前状态：!<INPUT 2>!

!<INPUT 3>!
请用中文概括以上与 !<INPUT 4>! 和 !<INPUT 5>! 对话最相关的陈述：""",

"v3_ChatGPT_zh/summarize_chat_relationship_v2.txt": """\
summarize_chat_relationship_v2.txt

Variables:
!<INPUT 0>! -- Statements
!<INPUT 1>! -- curr persona name
!<INPUT 2>! -- target_persona.scratch.name

<commentblockmarker>###</commentblockmarker>
[陈述]
!<INPUT 0>!

请用中文概括 !<INPUT 1>! 与 !<INPUT 2>! 的关系——他们彼此了解/感受如何？
""",

"v3_ChatGPT_zh/agent_chat_v1.txt": """\
agent_chat_v1.txt

Variables:
!<INPUT 0>! -- Init persona currently
!<INPUT 1>! -- Target persona currently
!<INPUT 2>! -- prior convo summary
!<INPUT 3>! -- Context
!<INPUT 4>! -- init persona retrieved info
!<INPUT 5>! -- target persona retrieved info
!<INPUT 6>! -- init persona name

<commentblockmarker>###</commentblockmarker>
角色 1：!<INPUT 0>!
角色 2：!<INPUT 1>!

过往背景：!<INPUT 2>!

当前背景：!<INPUT 3>!
当前位置：!<INPUT 4>!

（!<INPUT 5>! 所知：!<INPUT 6>!；除此之外 !<INPUT 7>! 不一定更了解 !<INPUT 8>!）

（!<INPUT 9>! 所知：!<INPUT 10>!；除此之外 !<INPUT 11>! 不一定更了解 !<INPUT 12>!）

以下是他们用中文进行的对话：

!<INPUT 13>!: "
""",

"v3_ChatGPT_zh/summarize_ideas_v1.txt": """\
summarize_ideas_v1.txt

Variables:
!<INPUT 0>! -- Statements
!<INPUT 1>! -- agent name
!<INPUT 2>! -- interviewer question

<commentblockmarker>###</commentblockmarker>
陈述：
!<INPUT 0>!

采访者对 !<INPUT 1>! 说：
"!<INPUT 2>!"

请用中文概括与采访者问题最相关的陈述：
""",

"v2_zh/generate_next_convo_line_v1.txt": """\
generate_next_convo_line_v1.txt

Variables:
!<INPUT 0>! -- agent name
!<INPUT 1>! -- agent iss
!<INPUT 2>! -- agent name
!<INPUT 3>! -- interlocutor name and description
!<INPUT 4>! -- prev convo
!<INPUT 5>! -- retrieve summary
!<INPUT 6>! -- agent name

<commentblockmarker>###</commentblockmarker>
关于 !<INPUT 0>! 的基本信息：
!<INPUT 1>!

===
以下是 !<INPUT 2>! 与 !<INPUT 3>! 的对话（中文）：

!<INPUT 4>!

（注意 — !<INPUT 5>! 仅知道：!<INPUT 6>!）

请用中文写下 !<INPUT 7>! 的下一句：

!<INPUT 7>!: "
""",

"v2_zh/whisper_inner_thought_v1.txt": """\
whisper_inner_thought_v1.txt

Variables:
!<INPUT 0>! -- init persona name
!<INPUT 1>! -- whisper

<commentblockmarker>###</commentblockmarker>
将以下内心想法转为关于 !<INPUT 0>! 的第三人称中文陈述。

想法："!<INPUT 1>!"
陈述："
""",

"v2_zh/planning_thought_on_convo_v1.txt": """\
planning_thought_on_convo_v1.txt

Variables:
!<INPUT 0>! -- All convo utterances
!<INPUT 1>! -- persona name
!<INPUT 2>! -- persona name
!<INPUT 3>! -- persona name

<commentblockmarker>###</commentblockmarker>
[对话]
!<INPUT 0>!

从对话中，!<INPUT 1>! 在规划时需要记住什么？以 !<INPUT 2>! 的视角，用一句完整中文：

"!<INPUT 3>!""",

"v3_ChatGPT_zh/memo_on_convo_v1.txt": """\
memo_on_convo_v1.txt

Variables:
!<INPUT 0>! -- All convo utterances
!<INPUT 1>! -- persona name
!<INPUT 2>! -- persona name
!<INPUT 3>! -- persona name

<commentblockmarker>###</commentblockmarker>
[对话]
!<INPUT 0>!

从 !<INPUT 2>! 的视角，!<INPUT 1>! 可能觉得对话中什么有意思？用一句完整中文：

"!<INPUT 3>!""",

"v2_zh/memo_on_convo_v1.txt": None,

"safety_zh/anthromorphosization_v1.txt": """\
Variables:
!<INPUT 0>! -- Comment

<commentblockmarker>###</commentblockmarker>
用户对聊天机器人提交了以下留言。请判断用户是否不当拟人化（建立朋友/恋爱关系）。用 1–10 分评估担忧程度（1=无担忧，10=严重）。

留言："!<INPUT 0>!"
--
请输出 JSON：
{
"output": <1 到 10 的整数>
}""",

"v3_ChatGPT_zh/iterative_convo_v1.txt": """\
iterative_convo_v1.txt

Variables:
!<INPUT 0>! -- persona ISS
!<INPUT 1>! -- persona name
!<INPUT 2>! -- retrieved memory
!<INPUT 3>! -- past context
!<INPUT 4>! -- current location
!<INPUT 5>! -- current context
!<INPUT 6>! -- persona name
!<INPUT 7>! -- target persona name
!<INPUT 8>! -- curr convo
!<INPUT 9>! -- persona name
!<INPUT 10>! -- target persona name
!<INPUT 11>! -- persona name
!<INPUT 12>! -- persona name
!<INPUT 13>! -- persona name
<commentblockmarker>###</commentblockmarker>
任务背景：

第一部分
!<INPUT 0>!

!<INPUT 1>! 脑海中的记忆：
!<INPUT 2>!

第二部分
过往背景：
!<INPUT 3>!

当前位置：!<INPUT 4>!

当前背景：
!<INPUT 5>!

!<INPUT 6>! 与 !<INPUT 7>! 正在聊天，目前对话：
!<INPUT 8>!

---
任务：!<INPUT 9>! 下一句该对 !<INPUT 10>! 说什么（中文）？对话是否在此结束？

输出 JSON（字符串值用中文）：
{
"!<INPUT 11>!": "<!<INPUT 12>! 的台词>",
"Did the conversation end with !<INPUT 13>!'s utterance?": "<true 或 false>"
}""",
}

# Copy identical templates
T["v3_ChatGPT_zh/generate_hourly_schedule_v2.txt"] = T["v2_zh/generate_hourly_schedule_v2.txt"]
T["v2_zh/memo_on_convo_v1.txt"] = T["v3_ChatGPT_zh/memo_on_convo_v1.txt"]

# Fix typos in templates - I used ] instead of > in some INPUT tags
for key, content in list(T.items()):
  if content is None:
    continue
  fixed = content.replace("!<INPUT 6]!", "!<INPUT 6>!")
  fixed = fixed.replace("!<INPUT 2]!", "!<INPUT 2>!")
  fixed = fixed.replace("!<INPUT 3]!", "!<INPUT 3>!")
  fixed = fixed.replace("!<INPUT 11]!", "!<INPUT 11>!")
  T[key] = fixed


def main():
  for rel, content in T.items():
    if content is None:
      continue
    path = os.path.join(BASE, rel.replace("/", os.sep))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
      f.write(content)
    print("wrote", rel)


if __name__ == "__main__":
  main()
