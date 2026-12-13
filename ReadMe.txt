Bellhaven 实操指南  |  Mac

一、启动
1. 把压缩包解压到“下载”文件夹。保留解压出来的 Bellhaven 文件夹，后续一直用同一份。
2. 打开 Terminal（终端）。如果文件夹就在下载目录，依次运行
   cd ~/Downloads/Bellhaven
   bash start.sh
   如果目录不同，先输入 cd 和一个空格，再将含有 start.sh 的文件夹拖入终端，按回车。然后运行 bash start.sh。
3. 如果缺少 Python，安装 https://www.python.org/downloads/macos/ 的 Python 3.11 或 3.12 后重开终端。
4. 首次安装依赖时保持联网。浏览器应自动打开。没打开时，复制终端显示的 Local URL。运行期间保留终端窗口。
5. 左侧 Personal CRM token 输入测评网页上的令牌本身，不含 Bearer。按回车，单击 Run read-only scan。录屏前收起侧边栏，不拍令牌和个人工作区网址。

二、先核对再决定
• 目前官网共有 35 家。三页目录只列出 34 家，Findlay 从首页单独进入。Amberly Manor 的名字不带 Bellhaven。到 All findings 查找这两家。
• CRM 约 120 条是题目估计值。确认扫描没有停在默认第一页的 50 条。核对 Bellhaven Senior Living 母公司 ID，检查 All findings 下的字段和实际账户。
• Review queue 逐条核对。上方是理由，View website evidence 打开原始网页，下方是拟发送字段。不要把目标母公司 ID 当作网页直接提供的数据，它来自 CRM 母公司记录。
• Matched 无须更新。Update 修改字段。Reparent 直接改归属。CHOW 应创建新账户，再给旧账户添加指针。Create 或 Check creation 先排除改名和重复。Duplicate 必须核对保留方 ID。Flag for review 仅标记待核实。Investigate 需要单独查证，程序不会替你强行选一个。
• 如果发现需要换母公司且 lifetime_revenue 和 outstanding_ar 都大于 0，必须走 CHOW。旧账户只有 chow_current_account 可以改。缺少财务字段时暂停。
• 决定前写下简短理由。证据充分才勾选并按 Approve & write。证据不支持时按 Reject。拿不准就留待核查。不要为了录屏随意拒绝正确记录。
• 确认写入后，在题目页面点击 CRM browser，在另一个标签页用账户 ID 或名称复核。重跑扫描刷新快照。处理相关重复记录前，先确认保留方已正确，再重新扫描。
• 出现 HTTP 错误或写入不明时，检查 Decision log 和实际 CRM。不要重复点击创建。只有确认没有写入时才能选择 No change occurred。若已建新账户但链接失败，用已有 ID 补链接，避免重复创建。

三、录屏和提交
• 在队列清空之前开始。Mac 同时按 Shift + Command + 5，选录制选定区域，在选项里开启麦克风。英文提纲见 DEMO.txt。
• 展示几条证据，批准一条、拒绝一条，再到 CRM browser 刷新显示已批准的实际结果。录完继续处理其余建议。
• 最后再次扫描。检查同一建议没有反复出现。保存 Decision log 和 All findings 作为你自己的证明。不要清空 local 文件夹或换一份项目重跑。
• 上传约两分钟的演示视频，设为持链接者可查看，用无痕窗口检查播放。按表单要求填链接、说明和实际耗时。代码若没有改动，可用下载的原始压缩包；若修改了文件，在项目目录运行 bash package.sh，只打包源码和英文说明。
• README.md 是英文设计说明，实际结果需用你自己的运行数据补充。提交页如有额外要求，以页面为准。定时配置已提供，无须真的启用。
• 结束时在终端按 Control + C。下次进同一目录运行 bash start.sh。不要在录屏或公开仓库里展示个人令牌。
