# Pacewise Web + Android 开发验收报告

日期：2026-10-20。事实来源：当前本地工程；未覆盖旧版本、未另建前端或数据库。

## 实际实现与保留内容

原工程为 FastAPI + SQLite + 原生 HTML/CSS/JavaScript。按月记录实际采用月历，点击日期展开当天训练；不是按月长列表。保留月历、类型筛选、搜索、单次训练详情、心率传感器图和最近三条预览。原国际化由 `static/translations.js`、`static/i18n.js` 实现，仍用这一套资源和本地存储。

本次分析算法、数据源、历史日期锚点、统计口径和 SQLite schema 均未修改。7 个演示用户仍从原 `demo_profiles.json` 读取，用户输入仍落在原 `data/pacewise.db`。

数据库开发前后 SHA-256 一致：

```text
d332d523fbb5f6c04c9ac030f9c5f163250e452fcd69d40d102a3dac6f77a2e1
```

前后均为 1 条用户记录。没有清库、迁移、重新灌入演示数据或将演示数据写入用户表。

## 文件清单

| 文件 | 变化 |
| --- | --- |
| `static/index.html` | 新增连接横幅、分析与设置页面、移动底部导航、安全区 viewport；保留现有月历 DOM。 |
| `static/app.js` | API 委托统一连接模块；复用图表到移动分析页；初始化失败恢复、异步响应防串用户、重试和详情请求保护。 |
| `static/i18n.js` | 延用原国际化，保护第二个语言菜单的原生语言名称。 |
| `static/translations.js` | 在原字典中补充所有移动、设置、连接与错误文案的中英韩翻译。 |
| `static/connection.js`（新增） | Web 同源 / Android 已保存地址；URL 校验、localhost 拒绝、10 秒超时、离线和错误处理；原生 HTTP 桥。 |
| `static/settings.js`（新增） | 地址保存和检测、三语语言选择、键盘布局和网络状态提示。 |
| `static/mobile.css`（新增） | 仅移动断点覆盖原页面；底部导航、触摸目标、安全区、长文案、详情与月历布局。原 `styles.css` 未改。 |
| `mobile/native-entry.js`（新增） | Capacitor HTTP、系统栏、启动屏、返回键与前后台事件。 |
| `app/main.py` | 只增加限定 Capacitor 本地来源的 CORS，业务计算和数据访问未改。 |
| `run.sh` | 原默认 127.0.0.1:8000 不变，可用 `PACEWISE_HOST` / `PACEWISE_PORT` 配置局域网监听。 |
| `package.json`、`package-lock.json`（新增） | Capacitor 8.5、App/Splash 插件、esbuild、固定依赖解析和构建/测试命令。 |
| `capacitor.config.json`（新增） | Pacewise、`com.pacewise.app`、本地打包页面、系统栏/启动屏。 |
| `scripts/build-mobile.mjs`（新增） | 从当前 static 构建 www，共用资源；Debug HTTP / Release HTTPS 标记，离线字体回退。 |
| `scripts/android-build.mjs`（新增） | 调用工程 Gradle Wrapper，失败返回非零退出码。 |
| `scripts/browser-check.mjs`（新增） | 可复现的真实 Chrome 回归与模拟原生桥 LAN 测试，无 npm 浏览器框架依赖。 |
| `tests/frontend.test.cjs`（新增） | 连接、持久化、URL/协议限制、超时、错误、翻译、发布配置及工具依赖兼容测试。 |
| `tests/test_mobile.py`（新增） | Capacitor CORS、非授权来源、同源与移动健康接口回归。 |
| `android/`（新增） | Capacitor 生成的 Gradle Wrapper、原生 App 工程、插件配置与资源。自定义项见下。 |
| `.gitignore` | 排除构建依赖、生成资源、本机 SDK 配置和签名密钥。 |
| `README.md` | 保留原产品说明，修正过时分页说明，加入统一架构、连接、构建、三语、故障排查和验收范围。 |
| `docs/android-delivery.md`（新增） | 本报告。 |

Android 自定义文件：

- `android/app/src/main/java/com/pacewise/app/MainActivity.java`：edge-to-edge 系统栏。
- `android/app/src/main/AndroidManifest.xml`：应用名称/图标、网络权限、默认禁 HTTP、键盘 resize、禁止备份。
- `android/app/src/main/res/xml/network_security_config.xml`：正式网络默认 HTTPS。
- `android/app/src/debug/AndroidManifest.xml`、`android/app/src/debug/res/xml/network_security_config.xml`：仅 Debug 允许局域网 HTTP。
- `android/app/src/main/res/drawable/pacewise_mark.xml`、`pacewise_splash.xml`，`mipmap-anydpi/`、`mipmap-anydpi-v26/`：延续网页的绿色箭头图标与启动屏。
- `android/app/src/main/res/values/styles.xml`、`colors.xml`：原生启动主题与配色。
- `android/app/build.gradle`：版本、Activity 依赖、Release 禁止误打包 Debug 前端。
- `android/app/src/androidTest/java/com/getcapacitor/myapp/ExampleInstrumentedTest.java`：修正模板包名断言为 `com.pacewise.app`；未宣称运行通过。

`www/` 与 `android/app/src/main/assets/public/` 是生成物，执行 sync 可重建，不作为第二套源代码维护。

## 新增行为

- 小屏底部首页 / 记录 / 分析 / 设置，三语共用现有词典；桌面正常显示原布局。
- 原强度与趋势图表复用到移动分析页面，同一用户和同一后端数据。
- App 初次启动进入设置。保存电脑局域网 URL 并检测 `/api/health`；语言和地址在 App 重启后保留。
- Web 始终同源。Android 不会默认为 localhost；HTTP 仅开发 APK 可用，正式前端及 Android 主网络配置要求 HTTPS。
- 断网或错误响应不替换整页，保留设置、导航、错误提示和重试。不存在安装/运行 LLM 的要求。
- 安全区、edge-to-edge、键盘缩放、返回键关闭详情/回首页/后台行为已实现，仍需真机验证。

## 前一阶段验证（下方另有真实 APK 后续验证）

| 项目 | 结果与边界 |
| --- | --- |
| 原后端 + 移动网络测试 | 11 / 11 通过，包括 CRUD、验证、分类、7 个演示用户、传感器、CORS。CRUD 使用临时库。 |
| 前端连接与构建配置测试 | 10 / 10 通过，包括同源/原生 transport、保存、拒绝 localhost、HTTPS 限制、超时/离线、三语键和网络安全配置。 |
| 真实 Chrome | 20 个场景通过，无未处理 JavaScript 异常。 |
| Web 桌面 | 原首页布局、7 个演示用户统计与图表正常。 |
| 月历 | 默认最新月、跨年 12→1 和 1→12、同月份不同年份隔离、2024 闰年 2 月 29 日、按天展开正常。年份隔离使用临时内存样本，没有写数据库。 |
| 筛选、搜索与详情 | 类型/文本筛选、6 项详情指标、实际传感器心率图可展示；切换语言保持详情。 |
| 三语与移动宽度 | 320、360、390、412px × 中英韩；首页/记录/分析/设置/数据依据均无页面横向溢出。 |
| 输入与偏好 | 表单输入、当前页面/月份/日期/详情切换语言后保留；语言和服务器本地存储在页面重新加载后仍在。 |
| 断网恢复 | 人为阻断请求后保留 App 外壳与错误入口；恢复连接后重试成功。 |
| 局域网 | 后端已监听 0.0.0.0:8000；开发时电脑地址 `192.168.219.100`，通过该地址访问实际 FastAPI 成功。地址可能随 Wi-Fi 改变。 |
| 模拟原生连接 | CDP 模拟原生 HTTP 桥，实际请求 LAN FastAPI；首次设置、7 个用户加载、成功提示三语与地址保存通过。**不是 Android 真机连接验证。** |
| 资源打包 | Debug 与 Release 前端构建成功，Capacitor 添加 Android 工程、sync 成功；离线 APK 外壳不依赖 Google Fonts。 |
| 依赖 | npm audit：0 漏洞。对 CLI 依赖的 xcode/uuid 作兼容覆盖，生成 UUID 的调用已测试。 |
| 数据库保留 | SHA-256 与记录条数前后完全一致。 |

截图和机器可读报告可通过回归脚本生成到 `test-results/`（已 gitignore）。测试要求 Chrome 调试端口和实际 LAN_URL，完整命令见 README。

## APK 构建结论（后续环境补齐后已成功）

后续安装 Android Studio 后重新检查：SDK 实际位置为 `/Users/Shared/Android/sdk`，已安装 API 37.0、Build Tools 36.0.0、Platform Tools 和 API 37 模拟器。Android Studio 自带 JDK 25.0.3。

现有工程保持 AGP 8.13.0、Gradle 8.14.3、compileSdk 36、targetSdk 36、minSdk 24，不为采用 SDK 37 升级插件或业务工程。自动补装了 SDK 36 和本地 Temurin JDK 21.0.12.1，Gradle 自动补装 AGP 默认 Build Tools 35.0.0；与原 SDK 37/Build Tools 36 并存。

新增/修改的仅为构建和验收相关内容：

- `scripts/android-build.mjs` 自动选择兼容 JDK 21–24，寻找 SDK，生成不提交的 `local.properties`，使用本地 Gradle cache。
- `.gitignore` 排除 `.local/android-build/` 本地工具链与缓存。
- `scripts/android-smoke.mjs` 接入真实已安装 APK 的 WebView 进行原生 HTTP smoke 检查，不模拟 Capacitor。
- README 和本报告更新成功状态。

实际执行 `npm run android:debug`：**BUILD SUCCESSFUL in 2m 39s，153 actionable tasks: 153 executed。**

产物：

```text
android/app/build/outputs/apk/debug/app-debug.apk
大小：4,195,644 bytes
SHA-256：995906dfb297d415c73ded06abd75bc91a0e93c2cea65251a3df98daddf5fdab
包名：com.pacewise.app
版本：2.2.0（versionCode 1）
compileSdk / targetSdk：36 / 36
最低 SDK：24
签名：Android Debug，apksigner verify 通过
```

本机重新构建：

```bash
source .local/android-build/env.sh
npm run android:debug
```

`.local/android-build/env.sh` 包含当前机器的工具路径，不提交；换机器需安装 JDK 21 和 SDK 36。Gradle 脚本会保留既有本机属性并更新 SDK 路径。

## Android 模拟器实际验证

使用已有 `Medium_Phone_API_37.0`（Android 37 x86_64），初次开机短暂 offline，重连后恢复在线。`adb install -r` 返回 Success，`am start -W` 返回 Status: ok。

已通过模拟器安装的 **真实 Android WebView + CapacitorHttp** 检查：

- 原生平台检测 true，本地页面来源为 `https://localhost`。
- 在设置保存 `http://10.0.2.2:8000`，访问电脑现有 FastAPI，`/api/health` 返回 ok。
- 七个演示用户加载成功；选择首个用户加载 20 条历史训练，默认月份 2014-10。
- 月历选日后能打开训练详情。
- 中文、英文、韩文导航与页面切换通过，页面宽度无横向溢出。
- 强制停止并重启 App 后，中文语言、服务器地址和七个演示用户加载保留，健康检查再次返回 ok。一次 `am start -W` 等待返回 timeout，但随后真实 WebView 检查及屏幕截图确认应用已正常显示并连接；模拟器为软件渲染，未作性能验收。

完整原生 smoke 输出保存在本机 `.local/android-build/android-smoke-report.json`，截图在同目录，不纳入仓库。调试端口连接方式：

```bash
adb shell pidof com.pacewise.app
# 将下方 PID 替换为上一命令输出：
adb forward tcp:9224 localabstract:webview_devtools_remote_PID
node scripts/android-smoke.mjs
```

Web 源码、原有国际化、月历实现、`app/main.py`、演示数据和 SQLite 都使用开发前后的 SHA-256 对比，完全未改变。

## 剩余边界

1. 已通过 API 37 模拟器验证，实体 Android 手机和更多系统版本尚未测试。
2. 系统返回键、软键盘、多机型安全区尚未执行完整设备矩阵测试；本次没有重新修改 UI。
3. APK 使用开发签名，仅供安装测试。正式签名、Release 和应用商店发布未执行。
4. 当前目录仍没有 `.git` 或 GitHub remote；没有创建或推送远程仓库。
5. 原演示数据再分发许可声明、原应用的共享 SQLite/无账号隔离范围保持不变。

## Debug defaults and overscroll update

Debug default: `http://192.168.219.100:8000`, configured in `mobile/build-config.json` and exposed by `mobile/native-entry.js`. `static/connection.js` uses it only on native Android when no saved address exists. Web and Release transport policies are unchanged. MainActivity sets `View.OVER_SCROLL_NEVER`; an instrumentation test checks the live WebView setting.

Updated APK: 4,202,628 bytes; SHA-256 `49d698b9847b87cc6e65deb68b746d49d69118968f4edea9040dd29281eab97e`. This supersedes the previous APK hash above. Build and all 11 frontend/connection tests passed.

Device validation: `:app:connectedDebugAndroidTest` passed both tests (2/2, 0 failures), including the actual WebView `OVER_SCROLL_NEVER` setting on the API 37 emulator.

Fresh-install verification on the actual emulator: no `pacewise.server` value in localStorage, both bundled default and visible settings field equal `http://192.168.219.100:8000`, native health check returned ok, and seven demo profiles loaded. Final APK signature verification passed. Existing pages, analysis, calendar, translations and SQLite remain unchanged.

## Shared dropdown styling update

Added `static/pickers.js` and `static/pickers.css`, loaded from the shared HTML entry. All six select controls plus the month chooser use the same rounded cream/green design on Web and Android. The original controls remain the source of values and change/input events; no replacement translation system or analysis algorithm was introduced. `mobile/native-entry.js` closes the shared picker before handling navigation on Android Back. New helper `scripts/picker-check.mjs` verifies all seven controls on Web and real Android WebView.

Validation: 11 frontend/connection tests, all 20 existing browser scenarios, all seven picker interactions and three languages on Web and Android passed. Escape dismissal and the Android hardware Back dismissal were verified. The previous bundled LAN default and native overscroll fix are retained.

Final APK size: 4218080 bytes. SHA-256: `33df898948b07c5e6cb21fa82ddde17fd33eab708ab7139ef8529d89165f8eb1`. This supersedes earlier APK hashes in this report. Debug build, emulator update installation and APK signature verification passed.
