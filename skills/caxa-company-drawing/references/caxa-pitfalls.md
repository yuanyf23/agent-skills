# 踩过的坑与修法（都实际发生过，照抄修法即可）

## 编码 / 中文

**症状**：DXF 里中文全变「方块」或 `????`。
**原因**：`ezdxf.new()` 默认 cp1252 写盘。
**修法**：不要 `new()`。以 `assets/caxa_gbk_base.dxf` 为底稿 `ezdxf.readfile()`，
清空 msp 图元后 `doc.encoding = "gbk"`、`doc.header["$DWGCODEPAGE"] = "ANSI_936"` 再 `saveas`。
同理，读 DXF 校验时用 `encoding="gbk"`，否则 `UnicodeDecodeError`。

## 字体

**症状**：打开就弹「指定形文件」，或数字变成 `□`。
**原因**：底稿残留的样式引用了本机不存在的 `isocp.shx`；或把数字样式指到 `times.ttf`。
**修法**：删除除 `标准` / `Standard` 以外的所有文字样式；两者都设 `font="CXGDT.ttf"`、`width=0.85`；
所有 `dimstyles` 的 `dimtxsty` 指回 `Standard`。CXGDT 的中文是长仿宋、数字是等粗单线国标字，
与用户参考图一致（`1` 带斜帽无底衬线、`4` 开口、笔画无粗细变化）。

**注意**：CXGDT.ttf 的 cmap 用 PIL 读不出来，`render_preview.py` 只能用 `simfang.ttf` 近似，
所以预览**只能看布局，不能看字形**。字形必须进 CAXA 看。

## 幅面

**症状**：特性面板显示 A3 / 420×297，而图框是 A4。
**原因**：CAXA 从 DXF 导入时不读 `$LIMMAX`，用自己的默认图幅（A3）。
**修法**：几何不受影响（图框按 210×297 画的）。若用户要打印 A4，让他在「特性 → 图幅设置」
选一次 A4 竖放即可，脚本层面无法可靠写入。

**症状**：改了 `$LIMMAX` 但存盘后又变回去。
**原因**：ezdxf 落盘会丢弃对这两个头变量的修改。
**修法**：保存后调 `patch_limits(path, W, H)`，字节级替换 DXF 文件里的 10/20 组码。

## 原生 exb

**症状**：`caxa_export_drawing` 出来的 “exb” 打开异常 / 是文本。
**原因**：该工具实际只导 DXF 再改后缀。
**修法**：必须走 CAXA「另存为」：Ctrl+Shift+S → 文件名框填**绝对路径**（实测 CAXA 2025 接受；
只填 basename 会存到对话框记住的上次目录去）→ 点「保存」。
`scripts/caxa_saveas.py` 已封装，含 AttachThreadInput 抢前台（Windows 禁止后台进程直接 `SetForegroundWindow`）。
**校验**：读前 8 字节应为 `d0 cf 11 e0 a1 b1 1a e1`（OLE 复合文档）。

**注意**：另存到已存在文件会弹覆盖确认。`exbify.py` 的做法是存成 `*_tmp.exb` 再改名，绕开确认框；
但**改名之前必须先 `taskkill` 关掉 CAXA**——保存后它仍把临时文件当当前文档占着句柄，
`os.replace` 会抛 `PermissionError [WinError 32]`。另外不要用 `shutil.copyfile + os.remove`：
本机 `os.remove` 被安全策略转到回收站 API，会直接抛 `OSError [safe-delete]`，用 `os.replace` 原子改名最稳。

## 居中（最容易做错的一处）

**症状**：标题栏文字整体偏右 3~5mm，公司名被顶出格子、压到右边线。

**原因**：按「估算字宽 → 反推插入点」做居中。`CXGDT.ttf` 只有 103 个字形、
不覆盖汉字，中文实际由后备字体渲染，每个字的步进随字号和字形变化，
`1.12×字高`/`0.51×字高` 这类系数不可能通用：
同一张图里 `阶段标记`（2.3 高）实测约 1.5×字高/字，`示例科技有限公司`（3.0 高）约 1.25×字高/字，
`CLAMP-D48` 里的大写字母约 0.78×字高，而 `45` 只有 0.6×字高。

**修法**：不用估。把 TEXT 改成对齐码：`halign=1`（水平居中）+ `valign=2`（正中），
对齐点写格子中心。ezdxf 一行：

```python
e = msp.add_text(t, dxfattribs={...})
e.set_placement((cx, cy), align=TextEntityAlignment.MIDDLE_CENTER)
```

CAXA 会按真实字形度量自己居中，换字号、换字、换零件都不用重标定。
实测残差：纯中文 ≤0.3mm，混合字串（`φ48圆柱夹块`）≤1.7mm，纵向 +0.2~0.4mm（基线差，可接受）。

**格子里放不下时**：不要靠挪位置，降字高。6 个字放进 18mm 宽的格要用 1.9 高。

## GUI 自动化（缩放 / 截图）

- `caxa_send_command` 经常只把字符打进命令行、**不发回车**，命令行显示 `命令:ZOOM A` 但图形毫无反应。
  要真正执行用 `scripts/caxa_cmd.py`（keybd_event 逐字敲 + 真实回车）。
  发之前先在画布上点一下，把焦点从功能区抢回绘图区。
- 缩放用滚轮最可靠：`scripts/zoom_grab.py <png> <相对x> <相对y> <档数>`，
  档数为正放大、为负缩小，缩放以光标为中心。**抓图前要先把光标挪出标题栏**，
  否则 CAXA 会在光标位置画十字光标，正好污染要量的文字。
- `caxa_capture_screen` 截的是整个屏幕，CAXA 在别的显示器/后面时会拍到桌面。
  一律用 `scripts/win_grab.py`（`PrintWindow` + `PW_RENDERFULLCONTENT`）。
- 后台起 CAXA 后**不要用 `&` / `nohup`** 挂后台：命令一结束进程就被回收，
  下一条命令就 `NO WINDOW`。要开图+截图就在同一个进程里做完（见 `verify_drawing.py`）。

## CAXA 进程

- 每次 `caxa_open_drawing` / `os.startfile` 都可能起新实例并锁住 DXF。
  覆盖或重转前先 `taskkill /F /IM CDRAFT_M.exe`。
- CAXA 无界面时 `caxa_send_command` 返回 `success:false`，别反复重试，先确认进程在跑。
- 抓图不要用 `caxa_capture_screen`（它截的是整个屏幕，CAXA 在后面就拍到别的窗口）。
  用 `win_grab.py`（`PrintWindow` + `PW_RENDERFULLCONTENT`），不抢焦点、只拍目标窗口。

## cadquery 装配

**症状**：装配后上工装斜着躺在下工装上。
**原因**：`rotate(axisPoint, axisDirection, angle)` 第二个参数是**轴上的点**，不是方向向量。
**修法**：写成 `rotate((0,0,0), (0,1,0), 90)` 这种「过原点的 Y 轴」形式。

## 环境限制

- 删除文件走回收站在本机被安全策略拦截：`Add-Type`（Microsoft.VisualBasic）和
  `New-Object -ComObject Shell.Application` 都会被判为高危而拒绝。
**替代**：把不要的文件 `Move-Item` 到归档目录（如 `<项目>\A3_归档_<日期>\`），可随时取回，
确认后再让用户自己删。**不要用 `rm -rf` 或 `del` 硬删用户桌面文件。**

## 2026-11-16 增补（厚度改 30 那一轮踩到的）

**12. 解释器选错 → ModuleNotFoundError: ezdxf**
本机 `python`（3.13.12，WorkBuddy 自带）里没有 ezdxf；装了它的是
`python`（3.12.10 + ezdxf 1.4.5）。
所有脚本都用这个解释器跑，否则第一步就 `No module named 'ezdxf'`。

**13. Ctrl+Shift+S 不弹「另存文件」对话框（表现 `NO SAVE DIALOG`）**
CAXA 启动后焦点常常落在特性栏/功能区上，此时快捷键完全无效。
**修法**：发快捷键前先真实点一下绘图区中心（`caxa_saveas.click_canvas`），把焦点交回画布。
另：等待窗口要匹配**标题里出现本次文件名**，否则会抓到还没加载文档的「无标题」空窗口。

**14. 图框定位阈值不能用"占画布百分比"**
曾用"横线长度 > 0.30×搜索宽度"，结果图框只有 210mm 宽（占搜索区约 25~38%）被判掉，
于是把 y=7.4 那条线当成了图纸底边，量出来的居中数据全错（字宽 53mm、格子才 56mm）。
**修法**：用"与该方向最长线比较"的相对阈值（`≥0.85×max`）；实在找不到就把搜索区域放到窗口
可用范围（本机 380..2500 × 320..1465）。

**15. 图框顶边可能被功能区挡住**
整幅 A4 竖放在 1550px 高的窗口里时，图纸顶边会落在功能区下方不可见的区域。
此时只有底边可靠 → 顶边用 `B - 297×ppm` 反推，不要依赖检测到的"最上面那条横线"。

**16. 滚轮缩放要先点画布**
同焦点问题：不点一下，`mouse_event(0x0800)` 的滚轮事件根本送不到 CAXA，缩放毫无反应。

**17. 旋转 90° 的尺寸数字会被尺寸线劈开**
`MIDDLE_CENTER` 是绕**文字包围盒中心**对齐的，旋转后"字高"方向占横向，
中心必须再左移半个字高：`x_dim - 1.2 - h/2`（h=3 时即左移 2.7mm）。

**18. 视图间距 8mm 放不下 20.5 的旋转数字**
主视图右缘 160、左视图左缘 168 时，数字（3mm 高）压在两侧线上。
`GAPX` 加到 14，槽深尺寸线放到 `fx(L/2)+6`，数字中心再左移半个字高即可。

**19. 角度标注不能只用引线**
用户明确要求"角度标记要以某个水平或竖直线条为基础"。
做法：以槽底角点为顶点画竖直基准线 + 圆弧（90°→45°）+ 双箭头 + `45.0°` 文字。
简单换算法：45° 斜壁的弧端点必然正好落在斜壁上（弧半径沿 45° 方向的点满足 x 增 = z 增），
所以不需要额外延长斜壁。
