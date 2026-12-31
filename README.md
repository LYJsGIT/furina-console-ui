# 芙宁娜桌宠控制台 · r3.15

Windows 桌面控制台的 **PySide6 前端源码与离线预览**。可以浏览 15 个页面（保留原 12 页并新增陪伴与提醒、任务与权限、系统与诊断），修改布局和文案，验证交互。无需账号、API 密钥、显卡或语音模型。

[查看 15 页界面](docs/screens.md) · [r3.15 改动摘要与接口映射](docs/r3.15-handover-summary.md) · [查看前端源码](work/orchestration/console/classic_taskbar_0101/) · [查看离线检查](preview_support/check_preview.py)

![常规页，包含经典左侧导航、外观入口和对话编辑器](docs/screens/01-home.png)

## 在 Windows 上试用

在仓库根目录打开 PowerShell。以下命令使用 Python 3.10 和独立虚拟环境。首次安装依赖需要联网，之后可以离线启动。

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -B preview.py
```

从「常规」发一条消息，可以看到固定的示例回复。点「启动桌宠」会显示一个静态占位图标，可以切到「外观」试调大小、位置和不透明度。想直接看 QQ 设置，可运行 `preview.py --page 10`，页码按左侧从上到下排列。

| 区域 | 可以试什么 | 预览范围 |
| --- | --- | --- |
| 常规、外观、皮肤、气泡 | 草稿、对话气泡、尺寸、透明度、换肤、位置找回 | 皮肤使用导航图标代替，消息只保留在当前窗口 |
| 角色与记忆 | 分别保存人设和背景、添加手记、切换资料来源 | 内容只在本次预览中存在，不导入历史记录 |
| 模型、语音、语音输入、快捷键 | 表单、模型列表、音色选择、快捷键设置 | 密钥栏禁用，不请求服务，不录音，不注册全局热键 |
| QQ 与通知 | 私聊模式、群聊回复范围、语音与表情开关 | 不登录 QQ，不读取联系人，不收发消息 |
| 游戏日常 | 四个匿名槽位的选项、计划预览和保存 | 只写入预览临时目录，不启动游戏 |
| 声明 | 查看版本与原工程引用说明 | 完整版使用的外部组件和素材不随仓库分发 |

关闭预览后会清除临时设置。部分控件保留日用版的操作说明，外部功能的实际范围见上表。请勿输入个人信息或真实凭据。

## 修改界面

- [classic_app.py](work/orchestration/console/classic_taskbar_0101/classic_app.py) 负责主窗口、页面组装和常用操作。[legacy_ui.py](work/orchestration/console/classic_taskbar_0101/legacy_ui.py) 负责导航、共享组件和样式。[conversation_ui.py](work/orchestration/console/classic_taskbar_0101/conversation_ui.py) 负责对话和皮肤展示。
- [页面索引](docs/screens.md) 列出每一页的代码入口。左栏顺序与内部页号不同，调整顺序时请保留原来的页号、信号和存储键。
- `work/` 保留 r3.15 日用版的前端源码和相对路径。真实服务、安装包和运行环境另行维护。`entry.pyw` 与 `FurinaConsole.cs` 依赖完整工程，本仓库使用根目录的 `preview.py` 启动。
- [preview_support/](preview_support/) 提供临时状态、静态图标和离线交互。提交界面修改时，请区分在日用版中生效的改动与仅用于预览的行为。

## 检查与截图

```powershell
.\.venv\Scripts\python.exe -B preview.py --check
$env:QT_SCALE_FACTOR = '1.5'
.\.venv\Scripts\python.exe -B preview.py --check
Remove-Item Env:QT_SCALE_FACTOR
.\.venv\Scripts\python.exe -B preview.py --gallery
```

检查会点击全部 15 个导航项（含新增 3 页及首轮 30 项离线模拟场景），核对 780×520 和 980×734 两种窗口尺寸，再验证草稿、独立保存角色资料、手记、换肤、外观恢复、QQ 设置、计划保存和退出。`--gallery` 会用示例数据重新生成 [界面截图](docs/screens/)，只截取离屏 Qt 窗口。

## 素材与依赖

运行预览使用 Python 和 [PySide6](https://pypi.org/project/PySide6/6.8.3/)。原角色立绘、头像、表情图片、录音与语音模型未打包。角色及相关素材权利归各自权利人所有。仓库不含个人配置、游戏账号、聊天记录或服务密钥。
