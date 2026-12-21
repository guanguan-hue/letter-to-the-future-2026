# 给未来的一封信 · 时间胶囊

管佩宏于 2026-12-21 在中国内蒙古呼伦贝尔写下的一封公开信。

- 主站：https://letter-to-the-future-20261221.deed.page/
- GitHub Pages 镜像：https://guanguan-hue.github.io/letter-to-the-future-2026/
- 原信纯文本：`docs/letter.txt`（488 字）
- 原文 SHA-256：`a2488d81259bede6ce38324e874534cc9b167fff00826a93d61f80915f362504`

## 自动重发（不依赖任何个人电脑）

- `.github/workflows/tenyear.yml`：GitHub 托管的定时工作流，每天两次检查日期，
  另支持 `workflow_dispatch` 手动触发。
- `scripts/cloud_decade_republish.py`：判断最近一个已到的十年节点
  （2036-12-21、2046-12-21、……没有终点）；如果尚未重发，就
  把页脚的 Release 号推进一版、更新 `docs/manifest.json`，用 GitHub Secret
  `DEEDPAGE_TOKEN` 向 deed.page 重发，随后更新 `state/cloud_state.json`
  与 `releases.md`。工作流把改动提交回本仓库。
- `state/cloud_state.json`：记录已完成的十年节点、最后版本和心跳日期。
  若 12-21 当天没有运行（或 GitHub 延迟、电脑不存在），之后的运行会补发当年节点。
- 心跳提交：脚本大约每 30 天更新一次 `heartbeat`，让仓库始终保持活动，
  避免 GitHub 在 60 天无活动后停用定时工作流。
- 每次实际重发只改页脚 Release 号、日期和 `docs/manifest.json` 的 release 字段；
  **不会改动 `docs/letter.txt` 的原文**（脚本每次都会校验 SHA-256）。

## 无需本机

这个仓库的定时器完全跑在 GitHub 的服务器上。原来的 Windows 任务和 DSH 提醒
在云端验证通过后已经停用，避免重复发布。

任何平台都不能保证“永远”，但这里的自动发布不再依赖管佩宏的电脑。
