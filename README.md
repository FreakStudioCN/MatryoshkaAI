# 「造物计划」- 套娃 AI：让毛绒玩偶拥有可切换的性格与声音

套娃 AI 是一个可拆装的毛绒玩偶语音互动装置：把摄像头、麦克风、扬声器和联网模块装在一起，通过魔术贴松紧带固定到小猪、小熊、兔子或小猫玩偶上。同一套设备可以换一个玩偶继续使用，也可以在手机上修改性格和声音。

设备应用使用 MicroPython，连接小智官方服务；在有 Wi-Fi 时优先使用 Wi-Fi，没有可用 Wi-Fi 时使用移远 EC801E Mini 的 4G 通信能力。手机端是独立安卓 APK，不需要电脑运行转发服务。

## 一、故事背景：玩偶换了，陪伴也能跟着换

普通毛绒玩偶有自己的外形，却不会回答问题。直接给每个玩偶分别安装电子设备，不但成本增加，充电、维护和收纳也会变复杂。因此，这个项目选择把电子部分做成一个可以拆装的小装置：外壳负责保护和固定模块，松紧带与魔术贴负责适配不同玩偶，手机负责选择角色与声音。

我们已经准备了小猪、小熊、兔子和小猫四种玩偶。选择小熊时，可以让它用温柔、耐心的语气聊天；换到兔子时，可以改成活泼、好奇的性格。性格由角色介绍决定，声音从当前小智账号可用的音色中选择，两者可以分别调整。除了聊天，设备还可以在被问到“看看前面有什么”时拍照，把画面交给官方识图服务，再通过扬声器回答。

移远 EC801E Mini 让装置在没有家庭 Wi-Fi 的地方也能联网，这是项目采用 4G 的实际用途。这里没有把模型放到单片机里运行：设备负责采集、传输、播放和拍照，识别与回答由小智官方服务完成。

## 二、当前进度

状态更新：2026 年 12 月 14 日。

- 按住 BOOT 录音、松开后发送，接收并播放小智官方回复：已完成实际功能测试。
- Wi-Fi、4G 两种网络下的语音对话及摄像头识图：均已测通。
- 4G 串口固定为 921600，先缓存约 0.9 秒回复再边接收边播放：已实测，现场确认播放没有停顿。
- 安卓手机修改音色与玩偶性格，设备在新对话中采用配置：已确认生效。
- APK 加密保存 Cookie 和登录 Token、关闭后重新打开恢复登录、退出账号清除保存的信息：已实测通过。
- 主程序已写入设备，重启后自动连接已配置 Wi-Fi 并进入按键对话待机：已验证。
- Wi-Fi 连接失败或断开后切换 4G：逻辑已写入主程序，自动切换分支尚未单独触发验证；不将既往独立 4G 对话测试等同于自动切换验证。
- 设备已装到 PCB 上。这不代表装板后的全部功能已重新验证；此前明确记录的功能结果主要来自杜邦线模块搭建。
- 已补充蓝色 3D 打印外壳试装照片，以及装置固定到小熊玩偶上的实拍视频，见第六节。`hardware/` 的 Rev10 结构图片为模型预览。

长时间运行、弱网恢复、电池续航和温升没有完整测试数据，本文不作相应承诺。

## 三、硬件组成

| 部件 | 型号与用途 | 数量 |
| --- | --- | --- |
| 主控及摄像头 | emakefun ESP32S3-CAM，配套 GC2145；本项目实际使用 8 MB Flash、8 MB PSRAM 配置 | 1 套 |
| 麦克风与功放 | 鹿小班 ICS43434＋MAX98357 二合一模块，分别进行 I2S 录音和播放 | 1 块 |
| 扬声器 | 接音频模块 PH1.25-2P 接口 | 1 只 |
| 4G 核心板 | 移远 EC801E Mini，QTMHXB0034DP，TTL 串口版本 | 1 块 |
| 天线及 SIM | YF0006PA 4G FPC 天线、中国移动 SIM，用于已完成的 4G 测试 | 各 1 |
| 电池与开关 | 单节锂电池、SK12D07VG4；复用主控板载充电电路 | 各 1 |
| 连接与固定 | 自制扩展 PCB、排针排母、跳线、M3 固定件、魔术贴松紧带 | 按装配需要 |
| 外观载体 | 小猪、小熊、兔子、小猫毛绒玩偶 | 4 种 |

### 接线

| 功能 | GPIO | 连接 |
| --- | --- | --- |
| 录音 I2S0 | 1 / 48 / 47 | ICS43434 SD / SCK / WS |
| 播放 I2S1 | 14 / 42 / 41 | MAX98357 DIN / BCLK / LRCLK |
| 4G UART1 | 43 / 44 | 主控 TX → EC801E RXD；主控 RX ← EC801E TXD |
| 交互按键 | 0 | 板载 BOOT，按住录音，松开提交 |
| 网络指示灯 | 2 | 板载 D5，Wi-Fi 常亮，4G 慢闪；GPIO3 补光灯未用于网络指示 |
| 摄像头控制 | 4 / 5 / 6 / 7 / 13 / 15 | SDA / SCL / VSYNC / HREF / PCLK / XCLK |
| 摄像头 D0～D7 | 11 / 9 / 8 / 10 / 12 / 18 / 17 / 16 | 开发板原有摄像头连接 |

GPIO19、20 保留原生 USB 调试；GPIO46 仅支持输入，当前未使用；microSD 的 GPIO38、39、40 未被本版程序使用。RESET 保持复位用途。上电时不要按住 BOOT，避免进入下载模式。

电池接底板电池插座，VBAT_RAW 经开关成为 VBAT；VBAT 供给音频模块、EC801E BAT，并通过跳线接主控 BAT。Type-C 接主控，复用其充电电路，各模块共地。EC801E 不由主控 3V3 直接供电。上述连接以实际装配和当前原理图共同核对，不能用早期选型草稿替代。

### 原理图、PCB 与外壳文件

- [原理图图片](hardware/eda/MatryoshkaAI_Schematic.png)、[可编辑原理图](hardware/eda/MatryoshkaAI_Schematic.epro2)。
- [PCB Rev10 工程](hardware/eda/MatryoshkaAI_PCB_Rev10.epro2)、[个人完整工程导出](hardware/eda/MatryoshkaAI_Personal_20261214.epro2)。
- [上壳 STL](hardware/enclosure/MatryoshkaAI_Top.stl)、[下壳 STL](hardware/enclosure/MatryoshkaAI_Bottom.stl)、[黑色前面板 STL](hardware/enclosure/MatryoshkaAI_Black_Front_Panel.stl)。
- 对应 STEP、前面板 SCAD 及装配 STEP 位于 [hardware/enclosure](hardware/enclosure)。

![当前导出原理图，非实物照片](hardware/eda/MatryoshkaAI_Schematic.png)

![新版外壳与装配模型预览，电池、喇叭和固定件包含尺寸占位，尚待打印试装](hardware/assembly/MatryoshkaAI_PCB10_Assembly_Preview.png)

根目录名称含 `Draft` 的结构件、旧原理图、`ProjectPlan.md`、`BoardSelectionReport.md` 及 `开发进度_2026-12-14.md` 是早期设计或阶段记录；原样保留，不作为当前完成状态。当前软件接线以 `config.py` 和上表为准，结构以 `hardware/` 中新版导出为参考。

## 四、方案框图与设计思路

```mermaid
flowchart LR
    MIC[ICS43434 麦克风] -->|I2S0| MCU[ESP32-S3 / MicroPython]
    CAM[GC2145 摄像头] -->|原有摄像头接口| MCU
    MCU -->|I2S1| AMP[MAX98357 / 扬声器]
    MCU --> WIFI[Wi-Fi]
    MCU -->|UART 921600 / AT TCP| LTE[移远 EC801E Mini]
    WIFI --> CLOUD[小智官方服务]
    LTE -->|4G / ESP32 执行 TLS| CLOUD
    APP[安卓手机 APP] -->|HTTPS / 角色和音色配置| CLOUD
    BTN[板载 BOOT 按键] --> MCU
```

设备与手机分别连接小智官方服务。手机不必与设备处于同一局域网，也不向设备上传密码。配置属于设备绑定的智能体，同一智能体下的设备共用角色与音色；保存后从新一轮对话验证效果。

设备程序保留一个根目录入口 `main.py`，由 `core/app.py` 装配网络、按键和对话任务。语音录制与播放分别使用两组 I2S，采用按住说话的半双工交互；没有把自动唤醒、同时录放音或回声消除写成已完成能力。

## 五、调试软件、流程与关键代码

开发使用 MicroPython REPL、mpremote、串口 AT 指令与 FFmpeg；硬件使用嘉立创 EDA 工程，安卓使用 JDK 17 和 Android SDK 命令行工具构建。设备没有另外建立 ESP-IDF 工程。

```mermaid
flowchart TD
    START[上电 / main.py] --> WIFI[尝试已有 Wi-Fi 配置]
    WIFI -->|连接及官方配置成功| W[Wi-Fi 模式 / 灯常亮]
    WIFI -->|连接失败或未配置| G[EC801E 注册与数据连接]
    W --> WAIT[等待 BOOT]
    W -->|Wi-Fi 断开，停止当前对话| G
    G --> AUTH[获取官方配置 / TLS 连接]
    AUTH --> L[4G 模式 / 灯慢闪]
    L --> WAIT
    WAIT --> REC[按住录音，松开发送]
    REC --> WS[建立官方 WebSocket / 上传 PCM]
    WS --> MCP{官方是否调用拍照工具}
    MCP -->|是| PHOTO[曝光等待 / RGB565 转 JPEG / 官方识图]
    MCP -->|否| REPLY[接收回答]
    PHOTO --> REPLY
    REPLY --> DECODE[Opus 本地解码 / I2S 播放]
    DECODE --> WAIT
```

主要文件：

| 文件 | 作用 |
| --- | --- |
| `main.py`、`core/app.py` | 开机入口、Wi-Fi 优先与 4G 切换、状态灯 |
| `core/voice_app.py` | 按键录音、发送、等待回复及预缓存播放 |
| `drivers/microphone.py`、`drivers/speaker.py` | I2S 采集与播放 |
| `drivers/camera.py` | 调用厂商 camera 接口，获取 GC2145 画面 |
| `drivers/ec801e.py`、`services/cellular.py` | AT TCP 字节流及与现有异步网络接口的适配 |
| `ai/xiaozhi_client.py` | 官方配置、激活、绑定轮询、WebSocket、拍照工具与图片上传 |
| `ai/audio_codec.py`、`opus_decoder.mpy` | Opus 回复音频解码 |
| `jpeg_encoder.mpy`、`native/` | JPEG 编码及两个本地模块的源码、构建脚本 |
| `mobile/index.html`、`mobile/android/MainActivity.java` | 手机角色配置界面、官方 HTTPS 请求与加密登录保存 |

上传音频使用本设备已与官方服务实际测通的 16 kHz、单声道 PCM；服务器回复为 Opus，不能当成 WAV 直接播放。`run_official()` 按返回的采样率和帧时长创建解码器。4G 分支传入 `prebuffer_ms=900`，先攒一点音频再播放，降低接收波动带来的可闻停顿。

摄像头通过 `self.camera.take_photo` 工具注册。被调用时先等待曝光稳定，捕获 320×240 RGB565，再调用 `jpeg_encoder.encode()` 生成 JPEG；上传地址和识图凭据取自官方下发的能力配置，没有硬编码第三方识图服务。

主程序优先尝试 `secrets.py` 中的 Wi-Fi。连接超时默认 20 秒，连接或官方配置请求失败后改用 4G；已连接的 Wi-Fi 断开时取消当前对话，再建立 4G。切到 4G 后不会自动切回 Wi-Fi，需要重启重新进行优先选择。GPIO2 反映当前程序选择的网络模式，不作为互联网持续可用的证明。

## 六、功能展示

### 实物外壳与玩偶安装

以下为 2026 年 12 月 14 日的实际照片，保留原文件。可看到蓝色打印壳、螺丝固定、Type-C 开口、背面出声孔和外接天线。

![蓝色打印外壳正面与 Type-C 开口实拍](media/IMG_20261214_203618.jpg)

![打印外壳背面与出声孔实拍](media/IMG_20261214_203621.jpg)

![外壳手持与操作位置实拍](media/IMG_20261214_203631.jpg)

[观看小熊玩偶安装实拍视频（约 49 秒，原片）](media/VID_20261214_205720.mp4)：展示装置固定到小熊玩偶后的外观和手持情况，保留原片和声音。

### 交互与手机配置

1. 按住板载 BOOT 说完问题，松开等待回答，声音从玩偶上的扬声器播放。
2. 问“看一下前面是什么”，由小智调用摄像头并回答。拍照约有 5 秒曝光等待。
3. 在手机选择设备所属智能体，选择小猪、小熊、兔子或小猫，修改介绍与音色并保存；等当前对话结束，再发起新对话确认变化。
4. 关闭再打开 APP 可以恢复已保存登录；点退出账号会清除保存的登录信息，不保存账号密码。

![手机角色与声音界面，来自实际录屏；图片不表示已完成外壳装配](media/app-role-voice.png)

- [手机实际操作录屏](media/app-demo.mp4)：登录输入与键盘画面已打马赛克，末尾消息弹窗已剪除，保留原声音。
- [Wi-Fi、4G 对话及摄像头测试视频页面](https://f1829ryac0m.feishu.cn/wiki/IWVXw7ahpiAuyckT0Qccio5ynNc#share-UXZzdH2pQoiUkIxzdtsc52uLnDh)：沿用原飞书权限；评审无法访问时需由提交者另行提供可访问的视频附件。
- [阶段开发进度](https://f1829ryac0m.feishu.cn/docx/D3wPd2grmo6kGcx3n79cGv0MnOb)：历史记录，当前状态优先看本 README。

PCB 装板已由现场操作者确认，上述实拍补充了现有外壳试装与玩偶固定的实际外观。

## 七、开发中遇到的难题与解决方法

### 参考项目的音频格式不能直接套用

[danke_ai](https://github.com/FreakStudioCN/danke_ai) 和 [PottedBaby](https://github.com/FreakStudioCN/PottedBaby) 提供了异步录音、音频播放与应用分工的参考，但使用的第三方 ASR／TTS／LLM、PCM／WAV 请求方式不能直接当成小智官方设备协议。实际接入时单独实现官方配置、绑定及 WebSocket 消息处理，并补充 Opus 回复解码。参考项目是设计与实现参考，不能据此宣称已接入官方服务。

### 摄像头能拍到画面，不等于可以直接上传 JPEG

GC2145 的实际拍摄结果采用 RGB565。为此使用现成 JPEG 编码实现，封装成可由 MicroPython 加载的本地模块，提供 `encode()` 接口。刚打开摄像头曾出现发白画面，当前通过取景等待改善曝光。这增加了识图延迟，不能说成瞬时识图。

### 4G 模块已入网，不等于主控已经联网

实际模块固件 `EC801ECNCGR07A03M02` 可注册中国移动网络，但所测试的 PPP 拨号和模块端 SSL 指令未成功。最终采用已经实际可用的 AT TCP 通道，由 ESP32 使用 TLS 并校验证书，继续访问小智官方服务。模块负责传输，ESP32 负责加密，没有更换模型后端。

### 连续播放与等待时间需要一起处理

最初边接收边播放曾断续；收完整段再播放能改善连续性，却增加等待。提高 UART 速率至 921600 并保存，再增加约 0.9 秒预缓存后，当前短对话中已确认播放连续。这个结果只对应所测条件，不代表弱网和所有长回答都已验证。

### 模块串口不能同时进入调试 REPL

GPIO44 接 EC801E 时，UART0 输入曾受到模块数据影响。当前针对这块 ESP32-S3 使用已有的输入矩阵配置隔离 UART0 RX，保留原生 USB 调试，UART1 承担模块通信。这是指定芯片的寄存器操作，不能直接移植到其他 ESP32 板型。

### 手机登录与设备鉴权是两回事

手机使用官方控制台登录所得的账号 Token，设备使用官方下发的设备连接配置，两者不能互换。网页直接访问接口曾受跨域限制，浏览器版本使用本机转发；安卓版本改为内置 HTTPS 请求，并使用 Android Keystore 管理的密钥加密保存登录 Token 与 Cookie。手机开关 APP 和退出清除已由现场测试确认。

## 八、复现与使用

### 1. 准备固件与依赖

- 实际板上固件版本字符串：`3.4.0; ESP32S3 CAM with ESP32S3 v0.2.0 base on MicroPython v1.27.0`。
- [厂商固件与示例压缩包](https://github.com/nulllaborg/esp32s3-cam/releases/download/V0.0.1/esp32s3-cam_micropython_demo.zip) 内的文件是 `esp32s3cam.0.2.0.bin`。GitHub 发布标签 V0.0.1 与固件自身版本不是同一个编号。
- 该厂商固件提供 `camera`、`machine.I2S`、`network`、`ssl` 和本项目所用的 `aiohttp` 扩展接口。普通 MicroPython 固件或任意同名 aiohttp 包不保证具有相同方法。
- 根目录的 `opus_decoder.mpy`、`jpeg_encoder.mpy` 是 ESP32-S3 `xtensawin` 目标的预编译动态模块，和 Python 应用一起部署；不支持直接复制到任意架构或不兼容的 `.mpy` 运行时。

新板烧录请按[厂商说明](https://github.com/nulllaborg/esp32s3-cam)操作；刷写会替换板上固件，现有设备不要为了运行本仓库盲目擦除。厂商合并镜像包含启动程序、分区表与应用，不是本仓库生成的独立 ESP-IDF 应用。

### 2. 配置 Wi-Fi

```powershell
Copy-Item secrets.example.py secrets.py
```

只在本机 `secrets.py` 填写自己的 SSID 与密码。保持 `APP_MODE = "official"`。Wi-Fi 未配置时程序会尝试 4G，当前 `Cellular.open()` 默认 APN 为 `cmnet`；使用其他运营商时需按 SIM 实际配置适配。模块需可在 921600 UART 波特率通信；本项目测试模块已使用 AT 配置保存该速率，源码不会自动协商初始波特率。

`secrets.py`、`device.json` 不进入 Git。首次运行生成设备身份文件，按串口显示的激活码在自己的小智账号绑定；后续更新不要覆盖已有身份文件。

### 3. 部署设备文件

主机安装 mpremote 后，使用目标板的实际端口。下面是本固件已采用过的 REPL 分块写入方式，用于避开该板 `mpremote fs cp` 曾出现的 `ValueError`。它会写入列出的应用文件及本机 `secrets.py`，不擦除固件、不改设备绑定文件；已有设备先保留自己的凭据与有效文件。

在仓库根目录执行，将 `COM57` 改为实际端口：

```powershell
@'
from pathlib import Path
from mpremote.transport_serial import SerialTransport

files = [Path('config.py'), Path('secrets.py'),
         Path('opus_decoder.mpy'), Path('jpeg_encoder.mpy'), Path('services/ca.pem')]
for folder in ['core', 'drivers', 'services', 'ai']:
    files.extend(sorted(Path(folder).glob('*.py')))
files.append(Path('main.py'))
port = SerialTransport('COM57')
try:
    port.enter_raw_repl(soft_reset=False)
    port.use_raw_paste = False
    port.exec('from machine import mem32; mem32[0x60004184] = 0xB8')
    port.exec('import os, binascii')
    for folder in ['core', 'drivers', 'services', 'ai']:
        port.exec("if " + repr(folder) + " not in os.listdir(): os.mkdir(" + repr(folder) + ")")
    for path in files:
        name = path.as_posix()
        data = path.read_bytes()
        port.exec('target = open(' + repr(name) + ", 'wb')")
        for offset in range(0, len(data), 192):
            part = data[offset:offset+192].hex()
            port.exec('target.write(binascii.unhexlify(' + repr(part) + '))')
        port.exec('target.close()')
        print('Written', name)
finally:
    port.exit_raw_repl()
    port.close()
'@ | python -
```

按 RESET 重新启动，观察 Wi-Fi 连接与官方配置结果；进入 BOOT 待机后再按住说话。不要把 `mobile/`、`native/` 构建脚本或硬件工程整个复制到设备。

### 4. 安装手机 APP

[下载安卓测试 APK 0.1.1](https://github.com/FreakStudioCN/MatryoshkaAI/releases/download/v0.1.1/MatryoshkaAI-0.1.1-test.apk)，支持 Android 8.0 及以上，仅申请联网权限。使用自己的小智账号登录，选择与设备绑定的智能体，修改角色介绍与音色，保存后开始新的设备对话。它不替代小智官方服务，也不是官方客户端。

源码构建需要 JDK 17、Android SDK Build Tools 34.0.0、Android Platform 35。设置 `JAVA_HOME` 和 `ANDROID_HOME` 后执行：

```powershell
./mobile/android/build.ps1
```

也可用 `-Sdk`、`-Jdk` 显式指定路径。脚本兼容标准 SDK 布局，以及开发时使用的 `android-14`（其实际 Build Tools 版本为 34.0.0）、`android-35` 目录布局。输出位于 `mobile/android/build/MatryoshkaAI-test.apk`。测试签名密钥在本机构建时生成，未提交到仓库；自行构建包的签名与下载包不同，不能保证直接覆盖安装。

电脑浏览器备用方式：在根目录运行 `python mobile/server.py`，打开 `http://localhost:8765`；手机同局域网访问电脑实际地址。此方式需要电脑保持服务运行，与独立 APK 的工作方式不同。

### 5. 本地模块源码重建

日常复现可先使用已提供的 `.mpy`。如需重建，准备 MicroPython v1.27.0 源码、Opus 1.5.2 源码、Espressif Xtensa ESP32-S3 工具链和主机 `pyelftools`；下面的路径需换成自己的真实路径：

```powershell
python native/build_opus.py --micropython C:/src/micropython-1.27.0 --opus C:/src/opus-1.5.2 --cc C:/toolchain/bin/xtensa-esp32s3-elf-gcc.exe --build C:/build/matryoshka-opus --output opus_decoder.mpy
python native/build_jpeg.py --micropython C:/src/micropython-1.27.0 --cc C:/toolchain/bin/xtensa-esp32s3-elf-gcc.exe --build C:/build/matryoshka-jpeg --output jpeg_encoder.mpy
```

两个脚本使用 MicroPython 的 `tools/mpy_ld.py` 生成可动态加载的模块。Opus 是固定点、单声道解码实现；JPEG 源码复用 esp32-camera 中的 jpge 编码实现。它们不是新增外设 C 驱动，也不要求另建 ESP-IDF 工程。

## 九、心得体会

这次项目最有价值的经验是把“连接成功”拆成用户真正能感知的功能。模块识别到 SIM、注册到网络，只能说明入网条件具备，还要实际取得服务配置、完成 TLS、上传录音、收到回复并播放，才算对话能用。摄像头能返回数据，也要确认像素格式、编码与官方上传接口，才能得到有意义的识图回答。

另一个经验是先复用已有资源，再补真实缺口。两个参考项目帮助我们理解 MicroPython 应用分工；厂商固件解决了摄像头和 I2S 接口；移远模块提供 4G 数据通道。真正需要补的部分，是这些接口之间的适配，以及按实际固件能力选择可行路径。遇到不支持的 PPP 或模块 SSL 指令，没有把设想写成已验证功能，而是用实际测通的 AT TCP 与主控 TLS 完成目标。

最后，可拆装不只是外壳好看。按键能否按到、摄像头会不会被遮挡、麦克风和扬声器是否对准开口、天线及电池怎样固定，都需要在真实装配后回答。目前已经完成模块功能测试并装上 PCB，也补充了蓝色打印壳试装和固定到小熊上的实拍。结构模型与真实装配分别记录，后续实物改动继续补到同一个项目中。

## 十、投稿信息与附件清单

本说明按[移远官方活动公告](https://forumschinese.quectel.com/t/topic/16359)组织，包含背景、硬件、方案框图、软件流程与关键实现、展示、难题与心得，正文超过 500 字。用户最初提供的活动地址为 https://fat-forumschinese.phicotek.com/t/topic/7935 ，该地址当前未能直接读取，要求依据同名活动的上述正式公告核对。

- 投稿标题：`「造物计划」- 套娃 AI：让毛绒玩偶拥有可切换的性格与声音`。
- 代码附件： https://github.com/FreakStudioCN/MatryoshkaAI 。
- 投稿截止：2026 年 12 月 15 日 12:00；需在移远官方社区发表，并同步至[开源中国造物社区](https://www.oschina.net/ai-creation/)。仅上传 GitHub 不等于完成比赛投稿。
- 硬件、原理图、PCB 与结构附件：见第三节及 `hardware/`。
- 软件流程与关键代码：见第五节及设备端、`mobile/`、`native/` 源码。
- 功能展示：见第六节的三张打印壳实拍、小熊玩偶安装原片、手机操作录屏、截图与既有测试视频链接。

活动规则使用“核心主控须基于移远通信硬件”的表述。本项目实际是 ESP32-S3 运行 MicroPython、移远 EC801E Mini 负责 4G 数据通信，不将 EC801E 描述成应用主控。该组合是否符合主办方对核心主控的认定，尚未取得确认，报名状态也未在本仓库核实。

本仓库没有代为提交论坛帖子、报名表或接受比赛条款，参赛者应在正式投稿时核对并完成这些步骤。

### 复用来源与许可

- [emakefun／nulllab ESP32S3-CAM](https://github.com/nulllaborg/esp32s3-cam)：主控资料、摄像头接口、厂商固件。
- [小智 ESP32](https://github.com/78/xiaozhi-esp32)：官方设备通信协议及参考实现；官方服务与账号功能以实际页面为准。
- [danke_ai](https://github.com/FreakStudioCN/danke_ai)、[PottedBaby](https://github.com/FreakStudioCN/PottedBaby)：应用组织与音频处理参考，非官方后端替代品。
- [Opus 1.5.2](https://opus-codec.org/release/stable/2024/04/12/libopus-1_5_2.html)：回复解码；二进制与源码的版权和许可见 [native/COPYING.opus](native/COPYING.opus)。
- [esp32-camera / jpge](https://github.com/espressif/esp32-camera/blob/master/conversions/jpge.cpp)：JPEG 编码，`native/jpge.cpp` 保留原作者与公共领域声明及本地适配说明。

本项目的应用代码、联网适配、手机界面、硬件连接和结构组织应与所复用的第三方部分分别看待，不把第三方基础能力全部描述为自研。
