# 套娃 AI 互动设备整体方案

日期：2026年12月8日

## 一、目标与本阶段交付

开发可拆装、低成本的毛绒玩具AI语音互动装置，参加「Knect the UnKnected 别让脑洞掉线」比赛。主控采用emakefun ESP32S3-CAM，复用已有音频小板和电池，配套移远EC801E Mini核心板，使用主控板载充电电路。赵岩松负责项目实施，方案与采购清单交李子圣审阅。

首先提交硬件与结构方案：模块组成、原理图、IO 使用表、电源连接、元器件型号与链接、单台数量、库存、需采购数量、到货时间、模块安装及外壳设计。方案和清单先审阅，再制作正式 PCB 生产文件。

设备端全部采用 MicroPython 开发，复用现成摄像头、I2S 音频、网络和模型接口实现；不安排独立 ESP-IDF 工程或新增 C 驱动开发。软件先通过 Wi-Fi 接入小智官方服务完成对话，再将同一套应用接入 4G。手机角色选择和安装演示继续列入最终交付。

## 二、硬件组成与供电

### 2.1 主控与模块

主控采用 emakefun ESP32S3-CAM，ESP32-S3R8、8MB Flash、8MB PSRAM，板体30.4 × 38.4mm；双排各8针，针距2.54mm、两排中心距27.94mm。采用开发板现成摄像头接口与厂商配套摄像头。具体存储配置与采购批次核对，不沿用其他厂商开发板参数。[厂商规格与MicroPython资料](https://emakefun.github.io/emakefun-docsify/#/zh-cn/esp32/esp32s3-cam/README_zh)

音频复用已有鹿小班 MAX98357＋ICS43434 二合一模块，板体24 × 13mm、单排8针、针距2.54mm；扬声器从PH1.25-2P接口接出。当前原理图将VCC接VBAT；麦克风与功放分别使用独立的I2S时钟和数据引脚，I2S0负责录音、I2S1负责播放。音频实际供电、音量及采样格式在目标板装配后确认。

4G采用移远 EC801E Mini核心板QTMHXB0034DP，尺寸24.2 × 20mm，双排各6针、针距2.54mm，UART为3.3V逻辑。采购时核对EC801E版本，并同时配齐移远LTE天线。[移远核心板与天线选项](https://detail.tmall.com/item.htm?id=988339181132&skuId=5952487296452)

当前EDA工程已包含三块模块的安装接口、电池插座、VBAT/GND焊线焊盘、模块互连、四个嘉立创系统库M3螺丝孔及功能丝印。图片展示设计图，尚未代表实物装配或语音功能验证完成。

### 2.2 电源连接

电池已有，接底板CN1电池插座。底板另设VBAT、GND两个通孔焊线焊盘，用两根短跳线连接emakefun板载BAT接口；外部5V从主控Type-C接口输入，使用主控板载锂电池充电电路。各模块共地，不另加升压充电一体模块。

底板VBAT分别供给音频模块VCC和EC801E核心板BAT。EC801E的BAT供电范围为3.4～4.2V，VIN两脚悬空，BAT与VIN不同时供电；不能使用主控3V3直接给4G供电。主控排针5V悬空，3V3保留作逻辑电源。电池容量、保护情况、接口极性及4G发射时供电能力随实物核对。

电源开关和对话按键尚未纳入当前扩展板电路；作为后续硬件补充项，不能计入已完成的原理图。Type-C充电和电池供电的装机验证在下单前的模块搭建中完成。

### 2.3 当前原理图与PCB正反面

以下图片从当前嘉立创工程重新导出，包含最新丝印。PCB图片为顶面、底面工程视图，不是实物照片。

![当前原理图（含安装孔区域及项目说明）](MatryoshkaAI_Schematic.png)

![扩展板顶面工程图：主控接口、BAT跳线焊盘与最新丝印](MatryoshkaAI_PCB_Top.png)

![扩展板底面工程图：EC801E、音频模块及电池插座接口](MatryoshkaAI_PCB_Bottom.png)

## 三、IO 使用表

### 3.1 扩展板信号分配

以下分配对应当前原理图和PCB封装焊盘编号。麦克风与功放已采用两组独立I2S；GPIO14已用于功放DIN，不能继续作为对话按键。GPIO46为规划按键预留，当前电路中悬空。

| 功能 | ESP32-S3引脚／焊盘 | 连接对象 | 使用方式 |
| --- | --- | --- | --- |
| 麦克风数据 | GPIO1／6 | ICS43434 SD | I2S0输入，网络MIC_SD |
| 麦克风位时钟 | GPIO48／5 | ICS43434 SCK | I2S0输出，网络MIC_SCK |
| 麦克风帧时钟 | GPIO47／3 | ICS43434 WS | I2S0输出，网络MIC_WS |
| 功放音频数据 | GPIO14／2 | MAX98357 DIN | I2S1输出，网络SPK_DIN |
| 功放位时钟 | GPIO42／13 | MAX98357 BCLK | I2S1输出，网络SPK_BCLK |
| 功放帧时钟 | GPIO41／12 | MAX98357 LRCLK | I2S1输出，网络SPK_LRCLK |
| 4G发送 | GPIO43／14 | EC801E RXD | 主控TX → 模块RX |
| 4G接收 | GPIO44／15 | EC801E TXD | 主控RX ← 模块TX |
| 对话按键预留 | GPIO46／11 | 外接按键（规划） | 仅输入；当前未接入按键电路 |
| 启动控制 | GPIO0／1 | 板载BOOT | 保留启动功能 |
| 复位 | RST／16 | 板载RESET | 保留复位功能 |
| 逻辑电源与地 | 3V3／9；GND／7、10 | 备用逻辑电源与公共地 | 5V／8、NC／4悬空 |
| 电池供电 | 板载BAT接口 | 底板VBAT/GND焊盘跳线 | VBAT供音频VCC、EC801E BAT |

GPIO43、GPIO44用于4G串口，调试使用开发板原生USB。按键电路完成前，可通过USB命令触发录音与播放验证；按键录音、松开等待回复作为后续交互目标，不标记为已实现。

### 3.2 板载摄像头与保留资源

摄像头沿用厂商现有连接：SDA GPIO4、SCL GPIO5、VSYNC GPIO6、HREF GPIO7、PCLK GPIO13、XCLK GPIO15；D0至D7依次为GPIO11、9、8、10、12、18、17、16。使用厂商MicroPython camera接口和对应板型配置，不重新设计摄像头硬件。

原生USB使用GPIO19、20；microSD使用GPIO38、39、40，首版不依赖microSD。板载摄像头、USB和microSD引脚不再分配给扩展模块。

## 四、元器件与采购规划

### 4.1 已有物料与本轮采购

已确认电池和音频小板已有；本轮明确采购主控板和移远4G核心板。4G采购项核对适配LTE天线，主控采购项核对配套摄像头，避免仅买裸板后缺少必要配件。

| 采购项／规格 | 单台数量 | 库存状态 | 本轮采购数量 | 到货时间 | 链接／确认内容 |
| --- | --- | --- | --- | --- | --- |
| emakefun ESP32S3-CAM及配套摄像头 | 1套 | 需采购 | 1套 | 待商家确认 | [官方规格与固件；具体商品链接待补](https://emakefun.github.io/emakefun-docsify/#/zh-cn/esp32/esp32s3-cam/README_zh) |
| 移远EC801E Mini QTMHXB0034DP及适配LTE天线 | 1套 | 需采购 | 1套，核对天线SKU | 待商家确认 | [移远核心板与天线商品](https://detail.tmall.com/item.htm?id=988339181132&skuId=5952487296452) |

| 已有物料 | 单台数量 | 库存状态 | 本轮采购数量 | 到货状态 | 规格／链接 |
| --- | --- | --- | --- | --- | --- |
| 单节锂电池 | 1块 | 已有 | 0 | 无需新增采购 | 容量、保护、尺寸、极性待登记 |
| 鹿小班MAX98357＋ICS43434模块 | 1块 | 已有 | 0 | 无需新增采购 | [现有音频模块资料／商品](https://e.tb.cn/h.jrSCQY1F4BOOXE3?tk=5XjY69dKcoz) |

emakefun主控目前已确认厂商资料，尚未取得对应店铺的准确商品链接；原优信开发板链接不作为该主控的采购链接。主控和4G的实付价格、下单状态及到货日期尚未确认，交李子圣审阅时补齐。

### 4.2 装配辅料与PCB

2.54mm排母按当前接口配置：1×8共3条（主控2条、音频1条）、1×6共2条（4G）；另需配套排针、PH2.0电池插座及跳线、扬声器与PH1.25-2P线、M3固定件、SIM卡、魔术贴和打印外壳。上述辅料未新增为本轮明确采购项，先核对现有配套及库存，缺件另报。

扩展PCB单台装机1块，制造数量、工艺和交期在原理图及结构审阅后确定。当前是工程设计稿，尚未作为已下单或已到货成品。

### 4.3 交期与配合

优先确认主控套装、EC801E核心板及天线的到货日期，同时询问PCB制造与外壳打印周期。这些项影响12月13日下单及测试准备。赵岩松整理规格和接口，李子圣协助采购渠道及到货确认；现有电池和音频模块不重复列入采购。

## 五、结构与安装规划

### 5.1 模块堆叠与电池位置

结构直接使用嘉立创EDA的3D外壳工具绘制，复用当前模块封装和主控STEP模型。主控装在扩展板顶面，EC801E和音频模块装在底面，利用投影重叠缩小占地；底部保留电池空间，不将单独的升压充电模块纳入外壳。

当前PCB板框约44 × 45.40mm、圆角R3；外壳草模外尺寸约56 × 54 × 52mm、壁厚2mm、外缘圆角R6。M3固定孔采用嘉立创系统库，孔径3.2mm，保留当前四角孔中心位置。尺寸来自现有工程，属于装配草模参数。

排母与排针组合的板间距离参考11.05mm，后续按实际采购连接器和元件高度复核。电池参考预留空间约34 × 24 × 8mm；已有电池实物尺寸尚未登记，不把参考空间直接作为电池适配结论。

### 5.2 接口朝向与外壳开口

主控Type-C朝向外壳侧壁，外壳保留直插USB线的开口，使用该接口供电、充电及调试。摄像头朝外并保留镜头视野；音频模块麦克风对应拾音孔，扬声器对应出声孔。EC801E预留Nano SIM插拔及天线接头空间，天线避开模块金属屏蔽罩与电池遮挡。

外壳四个方向保留魔术贴穿带槽，可横向、纵向穿带固定到不同毛绒玩具。主控BOOT和RESET保留操作孔；电源开关与对话按键的开口在相关电路和器件确定后补入。

### 5.3 结构交付

已有上下盖STEP、STL及外壳预览文件；嘉立创工程保留可编辑外壳。结合现有电池、实际排针排母、摄像头、扬声器和USB插头进行装配确认后，再输出打印版本；当前图片与草模不代表完成实物试装。

## 六、MicroPython开发与官方服务接入

### 6.1 全MicroPython实现与现成代码复用

设备应用、摄像头调用、I2S录音与播放、联网、WebSocket及模型接口均使用MicroPython实现。优先组合厂商现成摄像头固件和已有MicroPython库，不安排独立ESP-IDF工程或新增C驱动开发。先在目标板确认camera、machine.I2S、network、socket以及音频编解码接口可用。

danke_ai已有async_mic_recorder.py、xfyun_asr.py、xfyun_tts.py、uopenai.py等文件，可复用录音缓冲、异步通信和模型请求方式。[danke_ai代码](https://github.com/FreakStudioCN/danke_ai)

PottedBaby已有drivers/microphone.py、drivers/speaker.py、ai/asr_client.py、ai/tts_client.py、ai/llm_client.py及联网实现，可复用录音、播放和ASR／TTS／LLM接口组织方式。复用时替换为本表I2S引脚、ICS43434有效声道和目标采样格式。[PottedBaby代码](https://github.com/FreakStudioCN/PottedBaby)

参考项目包含第三方模型或电脑端服务配置，作为MicroPython实现参考；本项目的目标接入仍为小智官方服务，不能把参考项目已能调用ASR／TTS／LLM等同于已完成官方设备接入。

### 6.2 小智官方模型与接口

按官方设备协议核对注册、激活、绑定、鉴权、WebSocket地址和设备配置获取。实现Authorization、Protocol-Version、Device-Id、Client-Id请求头，以及hello、listen、回复状态和二进制语音消息处理。[小智官方WebSocket协议](https://github.com/78/xiaozhi-esp32/blob/main/docs/websocket.md)

官方协议语音采用Opus帧，参考项目中的PCM／WAV接口需要适配，不能直接视为同一格式。优先使用已有MicroPython Opus接口及具备相应能力的现成固件，并确认采样率、声道和帧时长。摄像头固件与Opus接口的组合可用性尚未在本目标板完成验证，不将新增ESP-IDF／C模块作为默认开发任务。

### 6.3 先Wi-Fi，再4G

第一阶段：从主控Type-C供电，MicroPython连接Wi-Fi，依次完成麦克风采集、扬声器播放、官方激活与WebSocket通信、上传语音并播放AI回复。摄像头先独立完成拍照；识图问答依据官方接口支持和进度安排。

第二阶段：保留同一套语音与WebSocket应用，增加EC801E串口AT初始化、SIM注册和数据联网；确认实际固件的PPP及MicroPython相关接口支持后切换到4G，并重新验证完整对话。先Wi-Fi开发不取消4G最终交付。

第三阶段：手机角色选择App提供设备和角色选择，调用官方允许使用的角色、音色及设备配置方式。具体接口、权限和生效方式核实后实现，角色切换安排在当前轮对话结束后生效。

## 七、实施安排与交付节点

### 7.1 12月8日：硬件与结构方案先审阅

提交当前硬件与结构方案、IO表、两项模块采购清单，以及原理图和PCB正反面工程图；确认电池和音频小板已有，补齐主控商品链接及两项采购到货日期。当前电源开关、对话按键和电池实物适配仍需补充，不把图片导出计作实物验证。

### 7.2 12月9日至10日：Wi-Fi语音及结构细化

在模块可用的前提下，复用MicroPython代码完成录音、播放和摄像头调用，确认小智官方接入接口；根据已有电池及实物连接器尺寸细化嘉立创外壳、USB开口、魔术贴槽及模块堆叠高度。

### 7.3 12月10日至12日：官方对话与4G接入

先完成Wi-Fi下的小智官方语音对话，再核对移远AT／PPP并接入4G。硬件、结构审阅后导出PCB制造文件并安排首轮下单；同步实现手机角色选择的可用接口，准备打印和安装材料。

### 7.4 12月13日及12月14日：下单准备与比赛提交

12月13日前以首个下单及测试准备为目标，分别记录PCB下单、模块到货、整机供电和语音功能的实际进度。制造、运输和打印交期以供应商确认为准，下单不等于完成实物测试。

12月14日按正式比赛要求提交作品说明、硬件与结构资料、MicroPython代码、装机照片和演示视频。演示展示毛绒玩具固定、手机角色切换及语音对话，Wi-Fi和4G的实际完成情况分别标明；具体截止时刻及材料格式以官方通知为准。

## 八、项目文件与交付规划

项目目录为C:/Users/ZYS20/Desktop/FreakStudio/MatryoshkaAI，文件和目录使用英文。当前工程导出沿用MatryoshkaAI_Mechanical_Draft.epro2；图纸与PCB正反图片按当前工程同步更新。源码和制造目录仅在对应工作开始时建立。

```text
MatryoshkaAI/
├─ ProjectPlan.md
├─ BoardSelectionReport.md
├─ MatryoshkaAI_Mechanical_Draft.epro2
├─ MatryoshkaAI_Schematic.png
├─ MatryoshkaAI_PCB_Top.png
├─ MatryoshkaAI_PCB_Bottom.png
├─ Emakefun_ESP32S3_CAM.elibz
├─ MAX98357_ICS43434_Module.elibz
├─ Quectel_EC801E_Mini_Core.elibz
├─ Emakefun_ESP32S3_CAM.step
├─ MatryoshkaAI_Enclosure_Top_Draft.step / .stl
├─ MatryoshkaAI_Enclosure_Bottom_Draft.step / .stl
├─ hardware/       采购清单、厂商资料、制造文件（规划）
├─ firmware/       MicroPython程序及复用库（规划）
├─ mobile/         手机角色选择App（规划）
├─ enclosure/      外壳源文件及打印版本（规划）
└─ demo/           装机照片和演示视频（规划）
```

hardware保存采购型号、商品链接、数量、库存、交期、厂商资料及生产文件；firmware保存MicroPython应用、配置与实际复用的库，设备凭据不写入公开代码；mobile保存角色选择App；enclosure保存嘉立创可编辑结构及STEP／STL；demo保存装机照片和最终视频。

最终交付包括原理图、PCB、BOM和采购链接、IO表、MicroPython程序及所用固件／库版本、可编辑外壳与打印文件、魔术贴安装结构、手机角色选择、官方模型配置、实物样机及演示视频。

## 参考资料

- 开发板选型报告（见ProjectReferences_v1.2.zip）
- [emakefun 官方文档](https://emakefun.github.io/emakefun-docsify/#/zh-cn/esp32/esp32s3-cam/README_zh)
- [emakefun 尺寸图](https://emakefun.github.io/emakefun-docsify/zh-cn/esp32/esp32s3-cam/picture/esp32s3_cam_size_mark.png)
- [emakefun 引脚图](https://emakefun.github.io/emakefun-docsify/zh-cn/esp32/esp32s3-cam/picture/esp32s3_cam_pin.png)
- [emakefun 原理图](https://emakefun.github.io/emakefun-docsify/zh-cn/esp32/esp32s3-cam/esp32s3_cam_sch.pdf)
- [emakefun 3D 文件](https://emakefun.github.io/emakefun-docsify/zh-cn/esp32/esp32s3-cam/esp32s3_cam_3d.zip)
- [emakefun MPY 固件](https://emakefun.github.io/emakefun-docsify/zh-cn/esp32/esp32s3-cam/esp32s3-cam_micropython_demo.zip)
- [移远 MINI 核心板规格书](https://quec-mall-prod.oss-cn-shanghai.aliyuncs.com/resource-library/outsourcing/EG800X-MINI核心板规格书V1.0.pdf)
- [移远 4G 商品](https://detail.tmall.com/item.htm?id=988339181132&skuId=5952487296452)
- [音频二合一模块](https://e.tb.cn/h.jrSCQY1F4BOOXE3?tk=5XjY69dKcoz)
- [小智设备通信协议](https://github.com/78/xiaozhi-esp32/blob/main/docs/websocket_zh.md)
- [乐鑫摄像头驱动](https://github.com/espressif/esp32-camera)
- [嘉立创 Skill 参考文章](https://mp.weixin.qq.com/s/rkseHmdEd6h7odjpUvT7ZQ)
- [官方 EasyEDA CLI Skill](https://github.com/easyeda/easyeda-cli-skill)
- [嘉立创 EDA AI CLI 文档](https://prodocs.lceda.cn/docs/cli-for-ai.md)
- [项目参考文章](https://mp.weixin.qq.com/s/yWOeAnlLc0kV783fGdT8JA?scene=1)
- [danke_ai项目](https://github.com/FreakStudioCN/danke_ai)
- [danke_ai录音实现](https://github.com/FreakStudioCN/danke_ai/blob/main/async_mic_recorder.py)
- [danke_ai语音识别接口](https://github.com/FreakStudioCN/danke_ai/blob/main/xfyun_asr.py)
- [danke_ai语音合成接口](https://github.com/FreakStudioCN/danke_ai/blob/main/xfyun_tts.py)
- [植物宝宝PottedBaby](https://github.com/FreakStudioCN/PottedBaby)
- [植物宝宝音频驱动](https://github.com/FreakStudioCN/PottedBaby/tree/main/drivers)
- [植物宝宝模型接口](https://github.com/FreakStudioCN/PottedBaby/tree/main/ai)
- [小智官方WebSocket协议](https://github.com/78/xiaozhi-esp32/blob/main/docs/websocket.md)
- [小智官方激活与服务配置实现](https://github.com/78/xiaozhi-esp32/blob/main/main/ota.cc)
- [开发板摄像头及MicroPython接口资料](https://github.com/nulllaborg/esp32s3-cam/blob/main/README.md)

以下ProjectReferences_v1.2.zip保留原始ProjectPlan.md和BoardSelectionReport.md，作为历史来源资料；现行供电、IO、结构及采购状态以本文v1.3正文和当前工程图为准。

历史资料包：ProjectReferences_v1.2.zip（保留于飞书文档附件）

## 版本记录

| 版本号 | 修订日期 | 修改人 | 修改内容 |
| --- | --- | --- | --- |
| v1.0 | 2026-12-08 | 赵岩松 | 创建规范化版 |
| v1.1 | 2026-12-08 | 赵岩松 | 主控采用 emakefun ESP32S3-CAM，保留独立音频模块方案 |
| v1.2 | 2026-12-08 | 赵岩松 | 硬件与结构优先，补充IO及采购规划；全MicroPython，先Wi-Fi后4G，接小智官方服务 |
| v1.3 | 2026-12-08 | 赵岩松 | 更新当前BAT供电、独立I2S与IO表、堆叠结构及全MicroPython实施计划；确认电池和音频小板已有，仅采购主控和4G模块；补充最新原理图与PCB正反图 |
