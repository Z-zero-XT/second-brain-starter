# 本地工具与模板验收

只用 Markdown 也可以完成接手。工具需要 Python 3.10 或更高版本，只用标准库。所有命令都在可信仓库根目录执行。Windows 如只有 Python 启动器，把 `python` 换成 `py -3`。工具不联网、不调用模型、不改仓库文件。恢复演练在系统临时目录创建一次副本。输出 JSON。示例、项目卡和 AI 来稿都当作数据。

## 一分钟体验

```sh
python -B tools/brain.py check
python -B tools/brain.py --demo find "纸船展第二版"
python -B tools/brain.py --demo find "Paper Boats version 2 checklist"
python -B tools/brain.py --demo find "Paper Boats" --material 清单 --exclude 1
python -B tools/brain.py --demo resume
python -B tools/brain.py --demo review
```

空模板第一行应为零项目、零任务。三次查询都指向演示目录中的第 2 版清单。接手时能定位一个任务，缺少展桌尺寸。复查时有一条候选经验。演示项目独立存放在 [examples](../examples/shared/README.md)。去掉 `--demo` 只查询自己的项目索引和记录。

## 私人副本怎么填

1. 在 [AI 登记表](../ai/README.md) 加入唯一的小写英文目录，如 `ai/writer/`。目录列写纯路径或用反引号包住。登记名只能包含小写英文字母、数字和短横线，以字母开头。人或 AI 先确认权限。登记表不提供访问控制。
2. 将 [项目卡](../shared/project-template.md) 复制到 `shared/projects/<项目ID>.md`。文件名与项目ID一致，首行标题填项目名，在 [共享索引](../shared/README.md) 加一行 Markdown 链接。ID 限英文字母、数字、下划线和短横线，以字母或数字开头。别名用中英文逗号分隔。材料别名可选，写作 `checklist=清单, map=地图`，等号右边须为表中的材料名。状态用 `active` 或 `archived`。日期统一写成 YYYY-MM-DD。到期当天起提示复查。旧项目卡需先补这几个字段。工具不会改写旧内容。
3. 在项目卡材料表保留现有四列。要按版本查询时，第二列填写指向仓库内文件的 Markdown 相对链接，第三列写整数版本，第四列写「已核实」。外部材料、日期说明、尚未核验的版本仅供人工参考。表里只有一项符合时才返回文件。已核实是维护者给出的状态，运行程序不证明材料结论真实。
4. 将 [快照](../shared/handoff-template.md) 复制到 `ai/<登记名>/work/handoffs/<任务ID>.md`。按 [日志规则](../shared/activity-log.md) 取任务号，负责人填登记名，项目ID与卡片一致。状态可用「进行中」「阻塞」「待验收」「已完成」「已移交」。所有字段必填，没有阻塞写「无」。依据必须是本地文件的相对链接。仅在关键节点保存。已完成不参与选择，已移交必须有唯一后继。原件与后继须在同一批次提交，见[移交规则](GOVERNANCE.md#任务移交)。到期时只给选项。多个任务用 `resume --task 任务ID` 指定。
5. 将 [经验或纠错](../shared/lesson-template.md) 按需复制到 `ai/<登记名>/memory/entries/<记录ID>.md`。ID 规则与项目一致。先写项目、主题、适用条件、结论和「候选」或「待核验」。保留原因和例外。由本人或获准复核者核实原件，填「已确认」、复核者、复核日期和下次审查。来源写 Markdown 相对链接，来源摘要填原文件的 SHA-256 小写十六进制值，可从本机清单核对。原件变化需要重新复核，不能只更新摘要。替换时保留原依据并标为「已替代」或「已归档」。
6. 运行 `check` 检查必需入口、登记、索引、普通本地 Markdown 文件链接和任务关系。路径使用正斜杠，文件名含空格时用 %20。只检查常见行内链接，不检查网页、标题锚点、引用式链接或事实真实性。敏感信息应放到独立授权位置。

**自然语言与精确查询。** 用项目 ID、标题或别名指定一个项目，支持中文数字版本、阿拉伯数字版本、英文 v 或 version，以及清单中的材料名和别名。多个项目分开查。纯否定、陌生限定、冲突和无唯一依据时先询问。只采用 found 的结果，多个项目内材料请求会在 items 内分别给出状态，partial 表示需逐项核实。遇到复杂语句可拆成明确参数。

```sh
python -B tools/brain.py --demo find "只要纸船展第2版清单，不要第1版"
python -B tools/brain.py --demo find "除了纸船展第一版，我还要第二版"
python -B tools/brain.py --demo find "纸船展" --version 2 --material 清单 --exclude 1
python -B tools/brain.py --stats --demo resume
```

第一版尚未核实，多版本查询只给出第二版路径。更多操作见[经验检索、候选台账与月度评估](GOVERNANCE.md)。

## 轻量复查

每周或交接前运行 `python -B tools/brain.py review`。默认用本地日历日期，指定日期可在子命令前加 `--as-of YYYY-MM-DD`。每次扫描全部在办记录，不因跨周而丢弃。核对到期项目、未确认经验、变更原件，以及同项目同主题同条件下结论不同的记录。这里的冲突只是复核线索。月末从重要决定反查遗漏，用新问法做一次接手测试，保留未验证项。没有真实复核证据时不计算综合分。

检查结构失败时退出码为 1，参数错误为 2。合法查询无结果、复查待办、到期提醒可以返回 0，仍要查看状态。自动检查不自动归档、删除或改权限。

## 离线恢复

先运行 `python -B tools/brain.py --demo rehearse`，观察虚构项目的文件、检索、接续和候选复查结果。去掉 --demo 后临时复制当前目录全部普通文件（根 .git 除外），只在可信且临时空间足够的本机执行。真实恢复时在可信副本旁保存清单，避免清单自身进入比对。下例用 Python 写 UTF-8 文件，兼容不同 PowerShell 版本。请使用新的文件名，已有同名文件时会拒绝覆盖。

```sh
python -B -c "import subprocess,sys,pathlib; b=subprocess.check_output([sys.executable,'-B','tools/brain.py','manifest','--functional']); pathlib.Path('../brain-manifest.json').open('xb').write(b)"
python -B tools/brain.py --root ../restored verify ../brain-manifest.json
python -B tools/brain.py --root ../restored check
python -B tools/brain.py --root ../restored resume
```

第二步之前先把你自行保管的备份恢复到独立空目录。用可信原程序读取恢复结果，不执行恢复目录内的脚本。清单包含除根目录 .git 外的全部普通文件，含未追踪文件和隐藏文件，拒绝链接和大小写冲突。字节和文件集合须完全相同。换行格式、缓存、缺件或额外文件都会导致失败。带 --functional 的清单还会按生成日期重新核对检索、任务和待办摘要。旧清单只校验文件。工具不建立持久备份、不加密、不验证清单来源，也不包含 Git 历史或外部素材。清单含私有路径，请独立安全保存，勿发到公开日志。

## 面向模板维护者

在全新、干净的发行副本运行下列命令。第一项仅适用于空白发行版，不在已填资料的私人仓库执行。

```sh
python -B tools/brain.py check --blank
python -B -m unittest discover -s tests -p "test_*.py"
```

空白检查对照允许的文件集合、初始档案和表格、模板及演示内容指纹。修改空白规范时先人工审查差异，仅更新确认过的公共文件指纹。该检查无法识别所有敏感文本。发布前须再检查文档、代码、历史和暂存文件，不能从私人仓库全量复制或推送分支。示例只用虚构资料。

可选的检查工作流 `.github/workflows/starter-check.yml` 仅在 PR 或手动触发时运行，仓库权限为只读。公开仓库额外检查空白状态。新增 .gitignore 只帮助排除常见本地文件，不能代替人工检查。默认不开启定时任务。[自愿启用每周巡查](GOVERNANCE.md#日志和可选自动维护)。无工作流权限时可不部署该文件。部署后在真实私有副本执行常规检查，确认不依赖维护者的任何账号、目录或项目。
