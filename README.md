# EdgePrivacySolution

针对 Microsoft Edge 新标签页反复弹出「微软重视您的隐私」（OneTrust 隐私合规横幅）的一键检查与清理脚本。

## 问题现象

- 点「我接受 / 全部拒绝」后当下关闭，过一会儿或重新打开 Edge 又弹出；
- 其他网站登录态正常，只有新标签页横幅反复出现；
- 任务管理器里可能存在启动时间对不上、退不掉的旧 Edge 进程。

## 根因

横幅由三条 OneTrust 同意 Cookie 判断是否已同意：

- `OptanonAlertBoxClosed`
- `OptanonConsent`
- `eupubconsent-v2`

当旧 Edge 网络服务进程（`NetworkService`）悬挂残留、卡住 Cookie 写入磁盘时，接受记录只存在内存里，退出浏览器后丢失，下次打开被判为「未同意」，于是弹窗反复出现。

## 适用环境

- Windows 10 / 11
- Python 3.8+（仅使用标准库，无第三方依赖）
- Microsoft Edge

## 文件清单

| 文件 | 说明 |
| --- | --- |
| `fix_edge_privacy.py` | 主脚本：分类枚举残留进程、备份并清理残缺同意 Cookie、检测无法结束的悬挂进程 |
| `run.bat` | 双击运行，自动结束 Edge 后执行清理 |
| `backups/` | 清理前自动备份 Cookies（不纳入版本库） |

## 快速开始

1. 先保存并关闭所有 Edge 窗口；
2. 双击 `run.bat`，或在命令行执行：

   ```
   python fix_edge_privacy.py --close-edge
   ```

3. 脚本会分类列出当前 Edge 进程、备份 Cookie、删除三条残缺同意记录；
4. 看脚本末尾提示：
   - **无 WARNING**：直接重开 Edge，横幅弹出时点一次「我接受」；
   - **有 WARNING**（存在无法结束的网络服务残留进程）：先重启电脑，再进行下一步；
5. 关闭再重开，验证横幅是否还出现。

## 提示重启后怎么做

脚本末尾出现 WARNING、提示存在无法结束的残留网络服务进程时：

1. 保存好其他程序里未保存的内容；
2. 重启电脑，让系统释放挂死的进程和旧句柄；
3. 重启后**不需要再跑一次脚本**，直接打开 Edge；
4. 横幅弹出时点一次「我接受」；
5. 新开一个标签页验证横幅不再出现。

重启后若仍弹一次，属于清理后首次重新接受，点接受即可；新的同意记录会正常落盘。

## 脚本参数

| 参数 | 说明 |
| --- | --- |
| `--close-edge` | 清理前结束所有 `msedge` 进程 |
| `--dry-run` | 只预览匹配的 Cookie 和进程，不删除 |
| `--backup-dir <路径>` | 自定义备份目录 |

示例：

```
python fix_edge_privacy.py --dry-run
python fix_edge_privacy.py --close-edge
python fix_edge_privacy.py --close-edge --backup-dir D:\edge-backup
```

## 进程分类与悬挂判定

脚本会按命令行把进程标成 `Main`、`NetworkService`、`StorageService`、`GPU`、`Renderer`、`Crashpad`、`Background`。

使用 `--close-edge` 结束进程后，脚本会重新枚举：结束前已存在、结束后仍存活的 PID 记为孤儿进程（`ORPHAN`）。其中类型为 `NetworkService` 或 `StorageService` 的孤儿进程，判定为悬挂残留，脚本会在末尾给出 WARNING 并要求重启。普通进程被后台常驻自动重新拉起的新 PID 不计为孤儿。

## 手动排查步骤（从轻到重）

1. 彻底退出 Edge（包括任务栏托盘里的后台进程）后重开，再接受一次；
2. `Ctrl+Shift+Esc` 打开任务管理器，检查并结束残留、异常的 `msedge.exe` 进程；
3. 关闭后台常驻：进入 `edge://settings/system`，关闭「关闭 Edge 后继续运行后台扩展和应用」；
4. 残留进程在任务管理器和命令行都结束不掉时，重启电脑释放；
5. 仍异常：在 `edge://settings/siteData` 删除 `msn.cn`、`ntp.msn.cn` 的 Cookie，或新建浏览器配置文件 / 重置设置。

## 注意事项

- 脚本只删除上述三条同意 Cookie，不触碰其他网站 Cookie、收藏夹和保存的密码；
- 清理前自动把 `Cookies` 备份到 `backups/`，可回滚；
- Edge 运行时 Cookie 文件被锁，脚本会报 `locked`，需先退出 Edge，或加 `--close-edge`；
- 脚本不做 Cookie 解密或伪造（Edge v20 / App-Bound 加密受系统服务绑定），只做记录删除；
- 接受后记录仍不落盘，通常是旧进程悬挂，重启电脑即可释放；
- 脚本无法强制结束挂死的悬挂进程，这一步必须由重启完成。

## 回滚方法

备份位于 `backups/<profile>_<时间戳>/Cookies`。退出 Edge 后，用该文件覆盖：

```
%LOCALAPPDATA%\Microsoft\Edge\User Data\Default\Network\Cookies
```

即可恢复清理前的 Cookie 状态。

## 交给 AI 助手的话术

把下面这段直接发给能操作本机的工作版豆包 / AI 助手，让它按本仓库流程执行。

### 一句话版

```
我是 Windows，Edge 新标签页总反复弹出"微软重视您的隐私"横幅，点接受关掉后过一会儿或重开又弹，其他网站登录正常。仓库 https://github.com/Kmef404/EdgePrivacySolution ，请按 README 排查：先查残留 Edge 网络服务进程，备份后清掉三条残缺同意 Cookie，确认记录落盘；进程杀不掉就提示我重启电脑。
```

### 完整版

```
背景：Windows 10/11，Microsoft Edge。
现象：新标签页反复弹出"微软重视您的隐私"（OneTrust）横幅，点"我接受/全部拒绝"当下关闭，
过一会儿或重新打开又弹；其他网站登录态正常，只有这个横幅反复。

参考仓库：https://github.com/Kmef404/EdgePrivacySolution ，先克隆或下载 ZIP，通读 README。

请按顺序处理：
1. 确认是否同一类问题：其他网站 Cookie/登录正常，仅新标签页横幅反复；
2. 列出所有 msedge 进程及启动时间、类型，重点找跨天残留的 NetworkService / StorageService；
3. 完全退出 Edge 后先备份 Cookies，再删除 OptanonAlertBoxClosed、OptanonConsent、eupubconsent-v2 三条；
4. 重开 Edge，横幅弹出时点一次接受；退出后读磁盘确认三条已写入库；
5. 残留进程结束不掉时，提示我重启电脑；
6. 最后重开 Edge、新开标签验证横幅不再出现。

约束：只删上面三条 Cookie，别动其他网站 Cookie、收藏夹和密码；清理前先备份；不要解密或伪造 Cookie；
不能只凭当下弹窗消失判定成功，必须看磁盘落盘和重启后是否复现。
```

### 前提条件

- 本机 Windows + Edge；
- 有 Python 3.8+（脚本只用标准库，无第三方依赖）；没有就让助手改走 README 手动步骤；
- 本机能够访问 GitHub，用于克隆或下载 ZIP；
- 执行 `--close-edge` 前先保存标签页。

## 风险提示

`--close-edge` 会强制结束所有 Edge 进程，未保存的标签页状态可能丢失，运行前请先保存。
