# Second Brain Starter

一套给个人和多个 AI 共用的 GitHub 知识库模板。换一个 AI 或开一个新会话，对方可以从文档找到项目目标、已确认决定、材料位置和下一步。模板里的个人档案、项目索引和 AI 名单留空，由每位使用者填写。

## 先试一条查询

在下载的模板根目录运行 `python -B tools/brain.py --demo find "只要纸船展第二版清单，不要第一版"`。纸船展是虚构示例。没有 Python 也可以直接按下方步骤使用 Markdown。

| 日常需求 | 入口 |
| --- | --- |
| 控制读取范围、换 AI 不丢任务 | [四层读取和任务移交](docs/GOVERNANCE.md) |
| 查长期经验、处理纠错与重复候选 | [复查和结案](docs/GOVERNANCE.md#复查和结案) |
| 只读周报、月度抽查与日志检查 | [维护设置](docs/GOVERNANCE.md#日志和可选自动维护) |
| 用独立副本验证文件、检索与接续 | [离线恢复](docs/TOOLS.md#离线恢复) |

## 第一次怎么用

1. 让你信任的 AI 打开 [AI 部署指令](docs/AI-DEPLOY.md)，把你自己的 GitHub 账号名和目标仓库名告诉它。安装包里使用解压后的目录。
2. 你登录 GitHub 并为目标私有仓库授权。AI 核实仓库归属与可见性，放入模板，提交并读回。
3. 你发给 AI 一条愿意保存的偏好和一个真实项目。确认 AI 整理出的候选，再由它填档案、做第一张项目卡。
4. 开一个新会话，把仓库链接和项目名交给另一个 AI。它能从仓库说明进度、材料和下一步，接手测试就通过。

| 找什么 | 从哪里进 |
| --- | --- |
| 完整步骤、需要准备什么、授权卡住怎么办 | [操作指南](docs/SETUP.md) |
| 可直接交给 AI 执行的任务 | [AI 部署指令](docs/AI-DEPLOY.md) |
| 新 AI 接手入口 | [AGENTS.md](AGENTS.md) · [接手指南](shared/start-here.md) |
| 共享档案和项目卡 | [共享索引](shared/README.md) |
| AI 名单和独立归档模板 | [AI 目录](ai/README.md) |
| 操作记录、复核和待办 | [操作日志](shared/activity-log.md) |
| 这套框架是怎样长出来的 | [搭建思路](docs/BUILD-STORY.md) |
| 换账号时怎么恢复工作 | [恢复方案](shared/recovery.md) |

## 日常规则

- 共享档案保存本人确认可共用的内容。项目状态集中在一张卡，详细成果按链接追溯。每个 AI 在自己的目录保留独立的沟通方式和成果。
- 当前对话的临时指示、草稿、一次性授权留在当前任务。归档前提炼摘要并去重。凭证、原始聊天和不必要的个人信息留在仓库之外。
- 写入前读最新版，核对授权、路径和改动。提交后从目标分支读回。并行修改时保留双方有效改动。读回失败且已有提交时，按 SHA 核对。
- 有写入授权的重要变更和交接按[日志规则](shared/activity-log.md#怎么记录)留痕。交接沿用同一任务编号，执行和复核各自记录。
- 私有仓库的可见范围由授权决定。若某些资料只能让一个 AI 看，放在只授权给它的位置。
- 新建的个人仓库选择 **Private**。同步任务和额外接入按本人授权启用。

[MIT 许可证](LICENSE)

## 先试用，后填资料

下载模板后，在根目录运行下面两条命令。需要 Python 3.10 或更高版本，无需安装依赖、登录或调用付费模型。只使用 Markdown 也能按上方步骤接手。

```sh
python -B tools/brain.py --demo find "Paper Boats version 2"
python -B tools/brain.py --demo resume
```

第一条找到[虚构纸船展清单](examples/shared/notes/second.md)，第二条定位待核对展桌尺寸的任务。去掉 `--demo` 后仅使用自己的档案，新模板应显示零项目和零任务。

[工具指南与验收](docs/TOOLS.md) · [任务快照](shared/handoff-template.md) · [经验与纠错](shared/lesson-template.md) · [演示项目](examples/shared/projects/paper-boats.md)
