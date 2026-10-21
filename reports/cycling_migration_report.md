# Pacewise 骑行迁移报告

> 后续变更：当前数据库已按用户提供脚本平移日期并隔离超截止记录。原文为迁移时快照；最新数量、日期和备份见 [日期平移报告](cycling_date_shift_report.md)。

日期：2026-10-21。已在当前本地工程实施迁移，保持原页面结构、配色、五模块报告、月份记录、手动录入、用户切换、三语言与 Capacitor。没有修改 CyclingThresholdLab、Endomondo 源文件或日期，没有训练/接入 Ridge。

## 数据来源、范围与恢复点

请求目录 `/Users/My Precious/Work/ryduck/output_bike` 不存在。实际目录是 `/Users/My Precious/Work/rideduck/datasets/endomondoHR/bike_export`；四个正式文件均存在。以 CSV 做选档与身份/日期核对，摘要和曲线由真实 JSONL 逐点计算，不采用导出时缺失距离的默认 0。

先导入 Rider A 的 113 次，通过完整 20 项浏览器回归，再扩展 Rider A–E，共 **418 次合格骑行**（113 / 7 / 153 / 132 / 13）。扫描的是五账号末 180 天窗口；535 次候选中隔离 117 次，不声称导入了全部生涯或全部 9.8 万次骑行。详细筛选、真实差异和分析结果见 [demo_profiles.md](demo_profiles.md)。

当前目录没有 `.git`，无法创建 Git 提交；没有初始化新仓库、reset 或丢弃工作改动。迁移前可恢复备份：`backups/before-cycling-20261021T081453Z/`，含源码 tar、SQLite 在线备份和 SHA256 清单。每次显式骑行导入另创建 SQLite 在线备份。恢复旧版本应停服后在独立目录恢复源码与数据库，不能覆盖迁移后新记录。

## 数据库与隐私

新增 `cycling_profiles`（匿名档案与私有源账号绑定）及 `cycling_workouts`（源稳定运动 ID 联合主键、匿名公开 ID、摘要与无位置曲线）；`workouts` 兼容新增经过/有效/移动时间及速度来源，保留原字段和手动数据。旧版 NOT NULL 主观字段迁移为可空，原行数和值保留。跑步只作为停用存档，产品不再提供跑步入口或返回跑步数据。

- `workouts`：迁移前后 1 条，按原有全部列逐值比较完全一致。
- `demo_workouts`：迁移前后 116 条，按原有全部列逐值比较完全一致。

导入用源运动 ID UPSERT；重复导入不新增重复记录，不覆盖或转属手动记录。匿名档案不可静默绑定另一源账号。缓存校验源目录、四文件尺寸/修改时间、处理器 SHA256、筛选账号及质量配置；变化必须重新扫描。种子、缓存、映射密钥和数据库均留在后端本地，不进入 APK，已配置忽略备份/私有映射文件。源 userId/workout_id 内部保留，外部只见 Rider A–E 与不可反查运动 ID，不发送 GPS 经纬度、原轨迹、源 URL 或路线摘要。

记录保存真实 `end_utc` 并与最后采样时间一致；手动记录仅有填报时间，不虚构采样终点。时间严格递增、跨度10分钟–6小时；超过60秒间隔不计有效时间，可信时间/HR覆盖率各≥90%。速度缺失才使用合格 GPS；无可信距离为 null。工程边界和移动阈值集中在 `QUALITY`，窗口和最低样本集中在 `CONFIG`。这不是生理标准，也不保证传感器已标定。时间倒序、重复、异常跨度、HR不足等隔离；GPS跳点片段不产生派生距离，若原有速度仍有效则保留该速度并标注质量。

## 功能映射与回归

迁移前逐项基线见 [feature_baseline.md](feature_baseline.md)。本次没有删减或合并五个分析模块，紫色建议卡和整体视觉未重设计。

| 原有能力 | 骑行实现与验证 |
|---|---|
| Web / Android / FastAPI / SQLite 共用 | 保留同源 Web 与 Android 原生网络，API 健康检查及 CORS 测试通过 |
| 首页、记录、分析、设置、参考页面 | 全保留；参考页改为实际骑行数据来源/计算边界，替代无关跑者/NHANES人口汇总；桌面/移动导航及设置再次点击返回通过 |
| 首页统计、简报、最近记录 | 真实有效骑行分钟、次数和典型时长；报告参数动态更新，不使用旧配速或假强度分布 |
| 用户切换 / 我的记录 | 5个匿名真档案+我的骑行；全部历史、图表、建议同步切换，跨档案无数据串入 |
| 月份日历、搜索、筛选、日内翻页 | 保留；来源/速度可用性替代跑步/训练标签筛选；跨年、闰月、月份不换行、按天详情通过 |
| 标题圆形加号、二级弹窗、表单与计算预览 | 保留；唯一 cycling，实测可选字段；速度由距离和有效时间算，不采集 RPE/Talk Test/跑步配速；Web与Android隔离库保存通过 |
| 校验 / 持久化 / 删除 | 未来日期、不一致时长、异常HR/速度等拒绝；仅当前档案手动记录可删；临时数据库API增查删和重导入保留验证通过 |
| 运动详情和传感器曲线 | 总经过/有效/移动时间、距离/速度/HR/爬升/来源/此前参考；可选HR、速度、相对海拔，按真实时间轴绘图，缺口断开，无GPS坐标 |
| 我的运动基线 | 最近90天中位数/四分位，骑行时长、距离、速度、HR；增加紧凑记录频率/间隔，样本不足/陈旧提示保留 |
| 最近表现变化 | 近期3–5次与严格更早至少3次骑行，比较速度/时长/距离；保留趋势图；速度变化不等于体能变化 |
| 心率与配速关系 | 改为心率/速度散点、来源颜色、样本表；近似路线方向、速度来源、速度/时长接近才比较HR；不够则说明原因 |
| 近期训练量 | 保留7/28天次数/有效分钟和此前周/月比较，区分停顿与时间缺口，缺记录不等于休息 |
| 综合发现 / 下次建议 | 最多3条事实、1条个人化行动建议；周范围、速度四分位及可比HR替代跑步配速阈值和训练标签强度，无FTP/阈值/疲劳推断 |
| 单次解读 / 缺数据 / 历史回放 | 0/1/2次用已有值，不显示空大图；最新真实记录决定当前窗口，旧历史不混入当前七天，as_of在末次采样前不纳入整次传感器摘要；重叠骑行不作此前参考，单次参考限此前90天，不将十年前HR当当前基线 |
| 中英韩 / 语言持久化 / 数值精度 | 沿用同一字典；新增骑行及错误文案三语言，重启保持选择；最多一位小数，整数不补0 |
| 自定义下拉 / 月份选择 / Escape / 返回键 | 三语言、Web桌面/手机及Android模拟器验证；新增弹窗隐藏、Escape与Android返回关闭通过 |
| 服务器地址 / 测试连接 / 断网 / 重试 | 保留默认局域网地址、保存偏好、同源Web；断网不白屏及恢复通过；Android真实CapacitorHttp连接局域网通过 |
| 导入与导出 | 原有离线同步能力改为真实骑行审核导入；新 `/api/export?profile_id=rider-a` 提供去标识CSV（接口扩展，未新增导出UI），防止备注公式注入 |
| Android 图标、启动屏、安全区、底栏不拉伸 | 原配置/原生返回及overscroll处理保留；Debug构建、安装、启动、手机宽度布局通过 |

## 实际分析结果与限制

五档案得到不同的基线/周量/建议参数：A典型83.8分钟、最近周241.4分钟；B总7次、近期基线3次，样本不足；C最近周475.8分钟高于此前周；D最近周1235.9分钟，对比此前完整周中位约620分钟；E典型59.3分钟，记录间隔变异系数2.42。完整速度、HR、日期、来源及建议依据均见档案报告。这些值只记录本次验证快照，前端并未写死。

**五档案当前都没有满足最低要求的同路线HR目标**，因此只展示散点与原因，不给可靠同负荷改善/恶化结论。相关算法有合格/不合格及无未来泄漏测试。严格可比条件会减少结论数，这是数据限制，不能通过任意切段或虚构功率补足。

原有跑步配速换成骑行速度；未使用源数据没有的最大心率、体重、功率、风况等。原有隐藏的旧标签分布/配速面板及无关人口汇总停止使用，能力由现有五模块中的骑行量、速度趋势、HR关系替代；跑步专用离线导入代码移除且已在恢复点备份。没有保留可重新混入跑步的产品数据入口。

## 测试与构建

- 后端：`python -m unittest discover -s tests -v`，**47项通过**。旧跑步专用用例按骑行字段、真实五档案和匿名标识迁移；增加10项逐点质量门槛和3项完成时间/重叠/陈旧参考测试，覆盖缺失速度/GPS派生、null距离、时间重复/倒序/缺口/未来、GPS跳点、平直HR/海拔等，不冒称原有跑步断言原封不动通过。
- Node：`npm run test:frontend`，**13项通过**；网络、原生地址、HTTP/HTTPS、翻译占位符、整数/小数格式及共享构建配置。
- 浏览器：首个档案20项通过，五档案最终20项通过；另通过报告、共享页签、月份单行、详情、所有选择器、表单布局与设置返回检查。覆盖320/360/390/412手机宽度，辅助报告/表单/月份检查还覆盖760/1024/1440宽度及中英韩。
- 数据核对：`scripts/audit_cycling_seed.py`，**5档案418次源身份/日期/起始时间与CSV一致**；逐点长度、严格时间序和经过/有效/移动时间关系通过；旧117条存档逐值未变；重复导入不重复，手动记录不覆盖。
- Android：`npm run android:debug` **BUILD SUCCESSFUL**；模拟器覆盖安装和启动成功，真实原生HTTP连接 `http://192.168.219.100:8000`，加载5档案、详情、三语言报告；表单布局/速度预览、选择器、Escape及返回关闭通过。原生写入独立测试库成功：新增30分钟骑行，转入当前分析、当月日历和详情，三语言正确；切换档案及“我的记录”无串入，产品数据库未写入测试记录。

APK：`android/app/build/outputs/apk/debug/app-debug.apk`；包名 `com.pacewise.app`，版本 **3.0.0 / versionCode 2**。JDK21、compile/target SDK36、API37模拟器；使用现有Gradle Wrapper。

APK大小：4252023 bytes；SHA256：`cdbc42e5d2d5b4c41e13be26d8a75f909a2b06ae4ff735d191c684b32971715e`。

日志和截图保存在 `test-results/`，构建日志 `/private/tmp/cycling-android-build.log`，原生网络摘要 `.local/android-build/android-smoke-report.json`。测试中发现并修复报告对象名称误替换、语言选择控件不同步；旧测试七档案/配速假设已改为骑行。模拟器启动/网络较慢曾造成固定等待误报，改为等待模块/档案加载后重试；没有把未通过的首次运行冒称通过。

原生手动录入验收日志：`test-results/cycling-android-manual.log`；最终返回真实局域网后端及 Rider A 首页。

## 尚未验证 / 风险

- 仅验证现有API37模拟器，未验证真实手机、后台长时间恢复、所有Android版本与厂商WebView；正式签名、商店发布及HTTPS云服务未验收。本次是Debug APK，正式发布需重新构建签名。
- WebView启动日志仍有Capacitor safe-area CSS在DOM建立前注入的非致命时序告警；本轮页面/手机布局检查通过，未改第三方SDK。
- 历史日期陈旧、记录有缺漏；GPS速度和爬升近似，原有速度单位沿用提取器约定，无设备标定；没有真实功率或独立生理标签，不能输出真实生理负担/阈值/疲劳结论。数据的产品再分发权限本轮未另行核实。
- 全量骑行没有导入，也没有检验全部账号；本轮固定演示仅418次审核记录。匿名绑定密钥/私有种子需要本地保管；新checkout没有本地种子时须从真实源生成，不能生成虚假档案。
- 当前没有Git仓库，因此未提交commit；还需由用户将审核后的代码纳入其既有仓库。备份与数据映射禁止随代码公开。

## 运行

Web：安装 `requirements.txt` 后 `uvicorn app.main:app --host 0.0.0.0 --port 8000`，打开 `http://127.0.0.1:8000`。当前本地服务已重启加载骑行版。

Android：`npm ci`，配置JDK21/SDK36，`npm run android:debug`，安装上述APK；设置输入电脑实际Wi-Fi地址并保存检测。以后修改前端需要重打包；后端计算共用FastAPI。详细步骤与备份恢复方式见 [README](../README.md)。

## 文件清单

修改（相对迁移前SHA256清单）：

- `.gitignore`
- `README.md`
- `android/app/build.gradle`
- `app/main.py`
- `app/personal_report.py`
- `app/profile_analysis.py`
- `data/pacewise.db`
- `package-lock.json`
- `package.json`
- `requirements.txt`
- `scripts/android-smoke.mjs`
- `scripts/browser-check.mjs`
- `scripts/manual-layout-check.mjs`
- `scripts/personal-report-check.mjs`
- `scripts/picker-check.mjs`
- `scripts/profile-ui-check.mjs`
- `scripts/shared-tabs-check.mjs`
- `scripts/workout-detail-check.mjs`
- `static/app.js`
- `static/i18n.js`
- `static/index.html`
- `static/report.js`
- `static/styles.css`
- `static/translations.js`
- `tests/report-frontend.test.cjs`
- `tests/test_core.py`
- `tests/test_demo.py`
- `tests/test_manual_metrics.py`
- `tests/test_mobile.py`
- `tests/test_personal_report.py`
- `tests/test_profile_sync.py`

新增：

- `app/cycling_quality.py`
- `app/cycling_store.py`
- `scripts/import_cycling.py`
- `scripts/audit_cycling_seed.py`
- `tests/test_cycling_quality.py`
- `reports/feature_baseline.md`
- `reports/demo_profiles.md`
- `reports/cycling_migration_report.md`
- `data/cycling_seed.json`
- `data/cycling_candidates.private.json`
- `data/cycling_import.key`

停用并移除（源码已备份）：

- `app/profile_store.py`
- `scripts/sync_demo_csv.py`

另有Capacitor同步生成的Android前端资产、APK、测试截图/日志和本地备份，不作为手写源文件单独列出。

### 后续界面文案优化（2026-10-21）

精简首页、分析、详情及建议中的重复否定式说明，改为观察结果和操作提示；匹配条件移至折叠计算说明。中文、英文、韩文同步。计算规则和数据库未修改。后端47项、Node13项、浏览器20项及五档案报告布局检查通过，Debug APK已重新构建。

### 后续独立账号页（2026-10-21）

顶部和移动底栏在设置前新增账号切换入口，档案选择移至独立账号页，设置保留语言与服务器连接。沿用原选择器和档案加载，未改数据库或分析规则。三语言、20项浏览器回归、全部选择器及共享导航检查通过，Debug APK已更新。

### 账号入口交互修正

按最新要求移除独立账号页和底部账号页签。顶部“切换账号”直接展开锚定下拉菜单，选择后更新档案并留在原页；移动底栏恢复首页、记录、分析、设置。共享现有选择器与原生返回行为，三语言同步，Android Debug APK已更新。

### 新增弹窗返回行为修正

首页新增入口直接打开弹窗并保留首页路由；关闭、Escape或原生返回仍停在首页。保存成功后显示记录页；从记录页加号打开后关闭仍停在记录页。浏览器定向验证通过（保存POST模拟，未写产品数据库），Android Debug APK已同步构建。
