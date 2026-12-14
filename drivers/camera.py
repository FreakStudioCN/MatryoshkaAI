import camera

import config


class Camera:
    """使用厂商 camera 接口拍摄 320×240 RGB565 图像。"""

    def __init__(self):
        self.opened = False

    def open(self):
        try:
            result = camera.init(
                format=camera.RGB565,
                framesize=camera.FRAME_QVGA,
                fb_location=camera.PSRAM,
                **config.CAMERA_PINS
            )
            if result is False:
                raise OSError("GC2145 initialization failed")
            self.opened = True
        except Exception:
            camera.deinit()
            raise

    def capture(self):
        image = camera.capture()
        if not isinstance(image, bytes) or len(image) != 320 * 240 * 2:
            raise OSError("GC2145 returned an incomplete RGB565 frame")
        return image

    def capture_jpeg(self, quality=75, big_endian=True):
        """将当前 QVGA RGB565 帧编码为 JPEG；quality 范围为 1～100。"""
        import jpeg_encoder

        return jpeg_encoder.encode(self.capture(), quality, big_endian)

    def close(self):
        if self.opened:
            camera.deinit()
            self.opened = False
