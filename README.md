# 小龙娘桌宠-个人定制版

基于 [Wunsch2048/codex-bailong-desktop-pet](https://github.com/Wunsch2048/codex-bailong-desktop-pet) **v1.9.0（367c419）** 的个人定制源码，保留上游的 Codex 任务状态、额度和 Token 统计等功能，主要调整桌宠交互和自主行为。

本仓库用于展示源码与定制改动，不提供定制安装器、发行包或独立更新通道。仓库内的上游安装、构建和发布文档作为历史源码保留。

![上游白龙桌宠封面](docs/media/cover.png)

## 定制内容

- 点击桌宠时保留原有点击动作，同时临时显示完整状态面板；约 3 秒后完全关闭。面板关闭按钮也直接关闭，不收为胶囊。
- 调整自主随机行为和偏好动作的权重，具体口径见下表。
- 手动活动区外通过地面动作返回区内；区内飞行优先选择上下方向，位于上、下三分之一区域时优先飞向另一端。
- 桌面入口名称固定为“桌宠-小龙娘”。
- 维护页移除“下载并安装”按钮，保留更新检查与说明；素材下载功能保留。
- 沿用已有设置，升级仅补充缺失的默认项。

## 自主行为

以下是**符合条件的新一轮自主随机判定**的理论选择比例，前提是允许自主走动、没有待续行路线，并开启随机动作。它们不是运行时间占比。

| 选择 | 理论比例 |
| --- | ---: |
| 飞行 | 27% |
| 走路 | 0.5% |
| 跑步 | 2.5% |
| 空闲 | 14% |
| 转向 | 7% |
| 具体随机动画 | 49% |

先以 **30%** 概率选择移动，再按 **27 : 0.5 : 2.5** 区分飞行、走路和跑步；未选择移动的 70% 按 **2 : 1 : 7** 选择空闲、转向和具体随机动画。

具体随机动画中，“幼龙吐息”权重为 **5**，“龙族契约”和“宝藏收藏”各为 **3**，其余每个动作各为 **1**。以回归测试中的 20 动作池（上述 3 个动作和 17 个普通动作）为例，相对于整轮判定，吐息为 **8.75%**，契约和收藏各 **5.25%**，每个普通动作各 **1.75%**；动作池变化后按权重重新归一化。

启用状态联动时，任务动画状态或界面聚合状态处于忙碌会跳过自主判定。交互、间隔、素材和路线检查也可能阻止判定或移动启动；已有路线的续行不属于上表的新一轮随机选择。

## 源码与检查

主要行为位于 `app/desktop.py` 与 `app/roaming.py`。相关测试覆盖临时面板、概率抽选、活动区路线、移动动画、更新检查和桌面入口等。

准备好项目的 Python 依赖后，在仓库根目录执行以下定向检查：

```powershell
python tools/check_source.py test_roaming test_roaming_interaction.AutonomousBoundaryTests test_locomotion test_app_updates test_entry_icon
```
## 来源与许可

直接上游：[Wunsch2048/codex-bailong-desktop-pet](https://github.com/Wunsch2048/codex-bailong-desktop-pet)。原有角色形象、动作及基础程序来自 [jingh12312-rgb/bailong-desktop-pet](https://github.com/jingh12312-rgb/bailong-desktop-pet)。感谢上游作者及 [Kki1ds](https://github.com/Kki1ds)、[helantianshen](https://github.com/helantianshen) 等社区贡献者；本定制保留上游的来源、素材和许可说明。

本项目未统一采用 MIT 许可。公开再分发授权不自动授予访问者商业使用或再分发权；请查看 [NOTICE](NOTICE.md)、[原素材说明](docs/upstream/ASSETS.md)及各依赖许可证。

本项目为独立第三方定制，与 OpenAI、Codex 官方无隶属关系。
