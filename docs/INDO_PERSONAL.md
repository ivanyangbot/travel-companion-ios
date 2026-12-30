# Indo Personal

面向自己 iPhone 的免费自签版本。最低系统为 iOS 26。这个流程不会调用 TestFlight 脚本、上传 App Store Connect 或读取 Apple 账号凭据。

## 在 GitHub 构建

1. 在个人版工作区提交修改后运行 `git push -u origin build/indo-personal`。只有此分支上的推送会自动触发构建。
2. 在 GitHub 仓库的 **Actions** 中打开 **Indo Personal IPA**，确认运行的是目标提交。任务在 macOS 上运行打包测试，再用 Xcode 为 iPhone 真机编译。
3. 在成功的运行页面下载 **Artifacts** 中的 `Indo-Personal-<运行序号>`，解压外层 ZIP，得到 `Indo-Personal.ipa`。产物保留 5 天。公开仓库的构建日志和产物可能被其他人读取，不要提交密钥、个人数据或签名文件。

首次使用独立分支时用推送触发。仅当默认分支也包含此工作流时，GitHub 才显示手动运行入口。若需要在该分支重复构建同一版本，可在已存在的运行中选择 **Re-run all jobs**。

也可以在已安装 Xcode 26 和 iOS 26 SDK 的 Mac 上从仓库根目录运行 `python3 scripts/build_personal.py`，产物保存在 `build/Indo-Personal.ipa`。打包测试命令为 `python3 -B -m unittest discover -s scripts -p test_personal.py -v`。

## 在 Windows 安装

1. 按 [Sideloadly 官网](https://sideloadly.io/)说明准备 Windows 所需的 Apple 组件，用 USB 连接并在自己的 iPhone 上信任电脑。
2. 在 Sideloadly 中选中设备，拖入 IPA，保留 App Extensions，使用自己的免费 Apple 账号为主应用和分享扩展一起签名安装。若提示删除扩展，选择保留并确认有足够的 App ID 和应用名额。账号信息只在本机输入。按 iOS 提示信任开发者、开启开发者模式。
3. 免费签名有效期为 7 天。可启用自动刷新，并定期让电脑和手机互相可达。重新签名时保持同一账号和最终 Bundle ID，避免卸载应用导致本地数据丢失。

## 与正式版的区别

- 个人版使用 `INDO_PERSONAL` 编译条件，打包时设置名称 Indo Personal 和独立标识 `com.yangzhiyuan.travelcompanion.personal`。签名工具可能再次调整标识。
- 主应用与分享扩展分别打包，扩展标识为主应用标识加 `.share`。两者都需要签名。由于个人版不使用 App Groups，在系统分享菜单选 Indo Personal 后，点「复制到 Indo」，这会覆盖本机剪贴板，10 分钟后过期。回到主应用，在顶部粘贴链接，检查 Agent 草稿后手动发送。无行程时也可以开始规划。若签名软件删除了扩展，可手动将链接粘贴进 Agent。
- 主应用的登录入口改用 Indo 账号。服务端需先上线 `POST /v1/auth/register` 和 `POST /v1/auth/password`。新账号的数据与原 Apple 账号相互独立。原用户需使用服务端明确授权、已绑定的账号。密码经 HTTPS 提交，客户端只持久化返回的会话令牌。不要把 Apple 账号密码输入 Indo。
- 沿用未登录时的本地数据和 Agent 对话。登录后按原有成员权限同步行程、账本与手书。首次登录其他账号前，请确认本地待同步数据属于该账号。
- Xcode 工程、原始 Info.plist、正式版 Apple 登录和发布脚本保持原样。此分支不包含服务端实现或凭据。
