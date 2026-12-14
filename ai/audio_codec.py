import opus_decoder


class OpusDecoder:
    def __init__(self, sample_rate, frame_duration_ms):
        self.state = opus_decoder.create(sample_rate)
        self.pcm = bytearray(sample_rate * frame_duration_ms // 1000 * 2)

    def decode(self, packet):
        count = opus_decoder.decode_into(self.state, packet, self.pcm)
        return memoryview(self.pcm)[:count]
