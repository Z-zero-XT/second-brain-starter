# 交给 AI 的部署指令

给执行 AI：请帮我在**我自己的 GitHub 账号**下部署这套 Second Brain。使用同包的空白模板或我指定的公开模板。以下变量由我提供，其他信息可以等框架部署后再补。

```text
目标 GitHub 账号 OWNER =
目标仓库 REPO = second-brain
来源 = 当前解压目录，或我提供的公开模板 URL
可见性 = Private
授权 = 创建指定私有仓库并初始化，或初始化我指定的空私有仓库
```

## 执行顺序

1. **确认目标。** 核对当前登录身份、`OWNER/REPO`、授权和源文件。优先使用有权限的 GitHub 工具，其次用已登录的 Git / GitHub CLI。若环境缺少登录、验证码或授权，只请我完成那一步。检查同名仓库是否存在、有无提交、是否 Private。已有内容则提出分支方案并检查差异。公开的同名仓库需换一个已确认的私有目标。
2. **放入空白框架。** GitHub 模板路线可创建个人私有副本。安装包路线用一个新目录，只复制模板文件，排除 `.git`、本机缓存及凭证。保留 `README.md`、`AGENTS.md`、`shared/`、`ai/`、`docs/`、`LICENSE`、`.gitignore`、`tools/`、`tests/`、`examples/` 和可选的 `.github/workflows/starter-check.yml`。完整模板先运行 `python -B tools/brain.py check --blank`。如无工作流写入授权，单列跳过工作流，只安装其余内容，不要求额外权限。从文件列表与差异核对档案、项目卡、AI 登记表和操作日志均为初始空白状态。验证关键入口和相对链接。
3. **提交与读回。** GitHub 工具可直接写入已授权的空仓库。使用 CLI 时，从新的部署目录初始化、核对暂存清单、提交并推送。核实远端的 `OWNER/REPO`、可见性（`PRIVATE`）、默认分支、提交 SHA，并从远端读回 `AGENTS.md`、`shared/start-here.md` 和 `shared/activity-log.md`。生成自 GitHub 模板时，验证生成的首个提交和文件内容。如果只有本地权限，交付本地可提交的文件并标明远端待授权。
4. **交接与首次入档。** 回复仓库链接、可见性、分支、SHA、读回结果和仍缺的授权或材料。接着问我愿意共享的一条偏好与第一个项目。我确认后，再写到对应档案和项目卡。实际内容由我提供，未知项留空或标待核验。

## CLI 参考

以下命令由执行 AI 在新部署目录运行。执行前替换 `OWNER/REPO` 并确认目标归属。每一步成功后再执行下一步。若系统 Git 缺提交身份，使用已配置身份，或在当前仓库设置我确认的名称和邮箱。

```sh
gh auth status
git init -b main
git add -- README.md AGENTS.md LICENSE .gitignore ai docs shared tools tests examples
# 若获准安装工作流，再单独执行 git add -- .github/workflows/starter-check.yml
git diff --cached --name-status
git commit -m "Initialize personal Second Brain"
```

目标仓库尚不存在，用新建路线。

```sh
gh repo create OWNER/REPO --private --source=. --remote=origin --push
```

目标仓库已经由本人创建且确认为空、为 Private 时，用已有空仓库路线。两条路线选一条。

```sh
git remote add origin https://github.com/OWNER/REPO.git
git push -u origin main
```

最后读回。模板生成路线用读到的默认分支替代命令里的 `main`。

```sh
gh repo view OWNER/REPO --json nameWithOwner,visibility,defaultBranchRef,url
gh api repos/OWNER/REPO/commits/main --jq .sha
gh api "repos/OWNER/REPO/contents/AGENTS.md?ref=main" --jq .path
gh api "repos/OWNER/REPO/contents/shared/start-here.md?ref=main" --jq .path
gh api "repos/OWNER/REPO/contents/shared/activity-log.md?ref=main" --jq .path
```

再按同一提交核对 `tools/brain.py`、`shared/handoff-template.md`、`shared/lesson-template.md`、示例、测试以及获准安装的工作流。使用私有副本时执行 `python -B tools/brain.py check`。详见[工具指南](TOOLS.md)。

上述路径查询用于确认入口存在。执行 AI 还需通过 GitHub 文件读取或 Git 拉取核对实际文件内容。日志中省略令牌、验证码和密钥。GitHub CLI 的凭证和 Git 推送认证由本机正规登录流程配置。

[返回操作指南](SETUP.md) · [GitHub CLI 命令说明](https://cli.github.com/manual/gh_repo_create)

升级已有副本时先备份并在独立分支对比。保留已填写的档案、项目、日记、台账和助手目录，手动合并必要的字段与说明。工具模块须整套更新。旧快照可省略「上一份」，已有移交链需按[移交规则](GOVERNANCE.md#任务移交)逐项核对，不能凭空补接手者。定时巡查及日志强制检查须单独获准。
