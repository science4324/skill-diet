# Skill Diet

给本地 AI Skills 做一次体检：找出功能重叠、长期未使用和可能带来付费依赖的 Skills，再给出可解释、可恢复的清理建议。

> 装了几十个 Skills，但真正用过几个？Skill Diet 是一个专门帮你整理其他 Skills 的 Skill。

## 能做什么

- 扫描 Codex、Claude Code、通用 Agents 和 Grok 的本地 Skills
- 合并软链接和多端镜像，避免重复计算
- 从本地任务记录中查找最后一次明确使用时间
- 标记最近 15 天、16–30 天、超过 30 天和未知状态
- 找出功能相似的候选组合，再进行完整语义复核
- 提醒可能使用 TikHub、RunPod、ElevenLabs 等付费服务的 Skill
- 输出“保留、观察 15 天、建议移除、检查订阅”四类建议
- 默认只读，确认清理后优先隔离而不是永久删除

## 为什么不直接按照文件时间判断

Skill 的修改时间和访问时间不能证明它真正被调用过。Skill Diet 优先查找 Codex 和 Claude Code 本地任务记录里对 `SKILL.md` 的明确读取。

如果找不到记录，只会标记为“未检测到使用”，不会直接判断为“从未使用”。

## 安装

### Codex

下载仓库后，将 `skill-diet` 文件夹复制到：

```text
~/.codex/skills/skill-diet
```

Windows 通常是：

```text
C:\Users\你的用户名\.codex\skills\skill-diet
```

### Claude Code

复制到：

```text
~/.claude/skills/skill-diet
```

重新打开一个任务后即可使用。

## 使用

直接告诉 Agent：

```text
使用 $skill-diet 检查我安装的 Skills，告诉我哪些应该保留、观察或移除。
```

也可以单独运行只读扫描器：

```bash
python skill-diet/scripts/skill_diet.py audit
```

保存 Markdown 报告：

```bash
python skill-diet/scripts/skill_diet.py audit --output skill-diet-report.md
```

输出 JSON：

```bash
python skill-diet/scripts/skill_diet.py audit --json
```

指定其他 Skills 目录：

```bash
python skill-diet/scripts/skill_diet.py audit --root "/path/to/skills"
```

## 删除建议的规则

Skill Diet 不会因为一个 Skill 超过 30 天没使用就直接建议删除。进入“建议移除”通常至少需要满足两项：

- 超过 30 天没有检测到使用
- 与另一个保留 Skill 确认重复
- 依赖用户已经不再需要的付费服务
- 没有独有脚本、工作流、输出或集成
- 属于失效镜像或损坏入口

每条建议都应包含路径、使用证据、替代 Skill、可能损失的独有能力和置信度。

## 隐私

- 扫描在本地完成
- 不联网
- 不执行被扫描 Skill 中的脚本
- 不读取或上传 API Key
- 默认不修改任何 Skill
- “可能的付费依赖”只来自 Skill 自身声明，不代表用户真的订阅或付费

## 项目结构

```text
skill-diet/
├── SKILL.md
├── agents/openai.yaml
└── scripts/skill_diet.py
```

## License

MIT

