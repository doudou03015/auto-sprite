# 精灵 - Windows 桌面自动化工具

精灵是一个基于 PySide6 的 Windows 桌面自动化工具，用于录制和回放鼠标、键盘、图像识别、OCR 与窗口控制动作。它适合处理重复点击、表单输入、窗口切换、简单 UI 自动化测试和个人效率脚本。

> 请只在你有权限操作的本机软件、网页或业务流程中使用本工具。自动化脚本会真实控制鼠标和键盘，执行前请保存其他正在编辑的文件。

## 功能

- 鼠标动作：移动、左键/右键点击、双击、按下/松开、拖拽、滚轮。
- 键盘动作：单键、组合键、文本输入。
- 动作录制：通过 `pynput` 录制鼠标和键盘操作，并转换为脚本步骤。
- 脚本编排：步骤排序、启用/禁用、复制、删除、延时、循环和条件判断。
- 图像识别：通过 OpenCV 在屏幕中查找模板图片并点击。
- OCR：通过 Tesseract-OCR 识别屏幕文字并触发点击、日志或停止。
- 窗口控制：查找、等待、激活指定标题的 Windows 窗口。
- 热键控制：默认 `F5` 执行、`F6` 暂停/继续、`F7` 停止、`F8` 开始录制、`F9` 停止录制。
- 多分辨率适配：支持绝对坐标、比例坐标和窗口相对坐标。

## 运行环境

- Windows 10/11
- Python 3.11 或 3.12
- 可选：Tesseract-OCR，用于 OCR 文字识别

安装运行依赖：

```powershell
cd E:\项目\精灵
python -m pip install -r requirements.txt
```

启动开发版：

```powershell
python main.py
```

## OCR 配置

OCR 功能需要额外安装 Tesseract-OCR：

1. 下载地址：[UB Mannheim Tesseract](https://github.com/UB-Mannheim/tesseract/wiki)
2. 安装时勾选 `Chinese Simplified` 语言包。
3. 在精灵的设置窗口中填写 Tesseract 路径，默认通常是：

```text
C:\Program Files\Tesseract-OCR\tesseract.exe
```

不安装 Tesseract 也可以使用鼠标、键盘、录制、图像识别和窗口控制等其他功能。

## 项目结构

```text
精灵/
├── main.py                  # 程序入口
├── core/                    # 自动化执行、录制、图像识别、OCR、窗口控制
├── ui/                      # PySide6 图形界面
├── utils/                   # 日志、路径、校验和辅助函数
├── assets/                  # 静态资源
├── requirements.txt         # 运行依赖
├── requirements-dev.txt     # 测试和打包依赖
├── build.bat                # Windows 打包脚本
└── 精灵.spec                # PyInstaller 配置
```

运行时会自动创建 `config/`、`logs/`、`scripts/` 和 `screenshots/` 等本机目录。这些文件属于用户本机状态，不提交到 Git。

## 打包

安装开发依赖并打包：

```powershell
python -m pip install -r requirements-dev.txt
.\build.bat
```

打包完成后会生成：

```text
dist\精灵\精灵.exe
dist\auto-sprite-v1.0.0-windows.zip
```

`dist/` 和 ZIP/EXE 属于发布产物，不提交到 GitHub Code 页面；正式发布时上传到 GitHub Releases。

## GitHub Release 下载

普通用户不需要安装 Python。请在 Releases 页面下载：

```text
auto-sprite-v1.0.0-windows.zip
```

解压整个 ZIP 文件后，双击：

```text
精灵.exe
```

请不要只单独移动 EXE 文件，程序依赖同目录下的 `_internal` 文件夹。

## 安全和权限

- 全局热键和部分窗口控制功能可能需要以管理员身份运行。
- 自动化执行期间，`pyautogui` 的安全机制可通过把鼠标快速移动到屏幕左上角触发停止。
- 请勿将脚本用于绕过验证码、刷量、违反平台规则或未经授权的操作。
- 脚本 JSON 可能包含你的操作坐标、窗口标题和业务流程信息，公开分享前请检查内容。

## 开发检查

```powershell
python -m compileall main.py core ui utils
python -c "import main; import core.action_base; import core.action_executor; import ui.main_window"
pytest -p no:cacheprovider
```

## 许可证

本项目使用 MIT License。详见 [LICENSE](LICENSE)。
