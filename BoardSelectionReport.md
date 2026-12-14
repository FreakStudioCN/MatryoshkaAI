# 套娃 AI 设备开发板选型方案报告

日期：2026年12月8日

## 一、选型结论

本项目采用 emakefun ESP32S3-CAM 开发板，使用 ESP32-S3 主控，设备端继续使用 MicroPython，4G 通信继续采用移远 EC801E Mini 核心板。摄像头优先采用开发板官方支持的配套型号。

emakefun 方案侧重现有模块复用：开发板通过直插排针安装在扩展板上，继续使用现有 MAX98357＋ICS43434 音频二合一模块，连接直接，便于拆装。摄像头采用厂商支持的配套型号，主要待确定项是摄像头、音频和 4G 同时使用时的 GPIO 分配。

## 二、项目需求和共同设计

设备安装在毛绒玩具上，通过手机选择角色，经 AI 后端使用对应的人设及音色进行语音对话。外壳采用多边形 3D 打印结构，四个方向预留魔术贴穿带槽，方便固定和拆卸，并预留摄像头视野、麦克风拾音及扬声器出声空间。

硬件优先使用现成小模块，PCB 主要承担供电分配、模块连接和固定。主控方案配套锂电池、移远 EC801E Mini 核心板、匹配的 4G 天线、SIM 卡和外接扬声器。

4G 核心板与主控通过 UART 连接，联网方式计划采用 PPP，具体仍需确认 EC801E 所用固件支持情况。主控与 4G 核心板分别按各自电源要求供电，主控上的充电接口不代表已经解决整机电源分配。

模型能力使用小智官方服务，设备端采用 MicroPython 实现官方接入协议。手机 App 负责设备与角色选择，角色及音色修改方式按官方已提供的接口确认。

## 三、emakefun ESP32S3-CAM 方案

### 硬件规格与资料

采用 ESP32-S3R8，内置 8MB PSRAM、外接 8MB Flash。厂商标注模块尺寸为 30.4 × 38.4 × 4.5 mm，提供两侧各 8 个、间距 2.54 mm 的直插排针接口；尺寸图标注安装孔中心距为 24 × 32 mm，安装孔径为 3.2 mm。

板载 Type-C 原生 USB、BOOT 和复位按键、microSD 卡槽、陶瓷天线及 IPEX 天线座，背面预留 3.7V 电池焊点及 PH2.0 接口，并带充电电路。厂商提供尺寸图、引脚图、原理图、3D 文件，以及带摄像头接口的 MicroPython 固件和 API 说明。

上述规格见 [emakefun 官方文档](https://emakefun.github.io/emakefun-docsify/#/zh-cn/esp32/esp32s3-cam/README_zh)及[尺寸图](https://emakefun.github.io/emakefun-docsify/zh-cn/esp32/esp32s3-cam/picture/esp32s3_cam_size_mark.png)。

### 扩展板和音频连接

主控通过排针直插扩展板的排母，扩展板连接现有 MAX98357＋ICS43434 二合一音频模块、移远 4G 核心板及电源单元。麦克风采集与功放播放采用 I2S，扬声器连接音频模块输出端。

该方式能复用现有音频模块，主控和模块可分别拆换，不需要为主控连接另外设计 FPC 软排线。设计扩展板时，需要根据引脚图分配 I2S 和 UART，排除摄像头、microSD 及启动相关引脚的占用，不能仅按 ESP32-S3 芯片的 GPIO 总数判断可用接口。

### 选型问题

厂商明确支持 OV2640、OV3660、GC2145，摄像头可从这些配套型号中选择，结合成本、成像效果及 MPY 固件支持确定。无需为使用该板额外适配 OV5640。

该方案仍需独立音频模块及其安装空间。直插结构便于装配，但整机高度需要计入排针、排母、模块及摄像头的实际叠放高度，不能直接使用主控板厚度作为外壳高度。

## 四、定制 MicroPython 固件方案

设备端使用 MicroPython。复用已有 MicroPython 摄像头、I2S 音频、网络及模型接口，设备端程序全部采用 MicroPython；优先通过 Wi-Fi 接入小智官方服务，再接入移远4G。

emakefun 方案优先复用厂商提供的摄像头 MPY 固件及接口，在此基础上补充外接 I2S 音频、4G 网络和小智通信所需功能；先确认现成固件具备摄像头、音频及官方协议所需接口，不安排新增 ESP-IDF 驱动开发。

小智兼容设备协议使用 WebSocket 和 Opus 音频。采用 MicroPython 实现设备协议，Opus接口及适用固件先核对可复用实现；danke_ai与PottedBaby用于音频和模型通信代码复用。人设和音色切换所需的官方配置接口、授权及生效方式需先确认。

## 五、现阶段选型情况

emakefun 的主要优势是直插装配、复用现有音频模块及已有 MPY 摄像头资料；主要未确定项是具体配套摄像头型号，以及摄像头与音频、4G 同时使用时的 GPIO 分配。

当前采用 emakefun 开发板方案，尚未完成整机组合的实物测试。PCB 下单前，需要确定配套摄像头和扩展接口；12月8日设计与采购清单、12月13日前首个下单测试的原有时间要求保持不变。

## 六、厂商资料入口

- [emakefun 官方文档](https://emakefun.github.io/emakefun-docsify/#/zh-cn/esp32/esp32s3-cam/README_zh)
- [emakefun 引脚图](https://emakefun.github.io/emakefun-docsify/zh-cn/esp32/esp32s3-cam/picture/esp32s3_cam_pin.png)
- [emakefun 尺寸图](https://emakefun.github.io/emakefun-docsify/zh-cn/esp32/esp32s3-cam/picture/esp32s3_cam_size_mark.png)
- [emakefun 原理图](https://emakefun.github.io/emakefun-docsify/zh-cn/esp32/esp32s3-cam/esp32s3_cam_sch.pdf)
- [emakefun 3D 文件](https://emakefun.github.io/emakefun-docsify/zh-cn/esp32/esp32s3-cam/esp32s3_cam_3d.zip)
- [emakefun MPY 固件](https://emakefun.github.io/emakefun-docsify/zh-cn/esp32/esp32s3-cam/esp32s3-cam_micropython_demo.zip)
- [小智设备通信协议](https://github.com/78/xiaozhi-esp32/blob/main/docs/websocket_zh.md)
- [小智兼容开源后端](https://github.com/xinnan-tech/xiaozhi-esp32-server)
