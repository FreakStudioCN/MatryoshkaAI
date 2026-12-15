import asyncio
import struct
import config
from drivers.microphone import Microphone
from drivers.speaker import Speaker


async def record_while_pressed(button):
    pcm = bytearray(config.SAMPLE_RATE * 2 * config.MAX_RECORD_SECONDS)
    offset = 0
    microphone = Microphone()
    try:
        microphone.open()
        for _ in range(config.MIC_WARMUP_FRAMES):
            await microphone.read_frame()
        while button.is_pressed():
            frame = await microphone.read_frame()
            if offset + len(frame) > len(pcm):
                break
            pcm[offset:offset + len(frame)] = frame
            offset += len(frame)
    finally:
        microphone.close()
    return memoryview(pcm)[:offset]


async def play_pcm(pcm, sample_rate=config.SAMPLE_RATE):
    speaker = Speaker(sample_rate)
    try:
        speaker.open()
        for offset in range(0, len(pcm), 1024):
            await speaker.write(pcm[offset:offset + 1024])
        await speaker.finish()
    finally:
        speaker.close()


async def run_audio(button):
    print("本地录放音模式：按住 BOOT 录音，松开后回放；不连接 AI。")
    await button.wait_released()
    while True:
        await button.wait_pressed()
        print("开始录音")
        pcm = await record_while_pressed(button)
        print("录音结束：{} 字节".format(len(pcm)))
        if pcm:
            await play_pcm(pcm)
        await button.wait_released()


async def _play_packets(speaker, decoder, packets, ready, available, finished):
    await ready.wait()
    if not packets:
        return
    speaker.open()
    while packets or not finished.is_set():
        if not packets:
            available.clear()
            await available.wait()
            continue
        await speaker.write(decoder.decode(packets.pop(0)))
    await speaker.finish()


async def run_official(client, button, once=False, buffer_reply=False, prebuffer_ms=0):
    from ai.audio_codec import OpusDecoder

    await button.wait_released()
    while True:
        print("BOOT_READY：按住 BOOT 说话，松开后发送。")
        await button.wait_pressed()
        print("开始录音")
        pcm = await record_while_pressed(button)
        peak = 0
        for offset in range(0, len(pcm), 8):
            peak = max(peak, abs(struct.unpack_from("<h", pcm, offset)[0]))
        print("录音结束：{} 字节，峰值 {}".format(len(pcm), peak))
        if not len(pcm) or not peak:
            if once:
                raise OSError("Microphone recording contains no signal")
            del pcm
            await button.wait_released()
            continue
        speaker = None
        frames = 0
        packets = [] if buffer_reply or prebuffer_ms else None
        playback = None
        transcript = ""
        try:
            params = await client.open_audio_channel(input_format="pcm")
            rate = params.get("sample_rate", 24000)
            decoder = OpusDecoder(rate, params.get("frame_duration", 60))
            speaker = Speaker(rate)
            if prebuffer_ms:
                frame_ms = params.get("frame_duration", 60)
                prebuffer_frames = (prebuffer_ms + frame_ms - 1) // frame_ms
                ready = asyncio.Event()
                available = asyncio.Event()
                finished = asyncio.Event()
                playback = asyncio.create_task(
                    _play_packets(speaker, decoder, packets, ready, available, finished)
                )
            await asyncio.wait_for_ms(client.prepare_tools(), 10000)
            await client.start_listening()
            frame_bytes = config.SAMPLE_RATE * 60 // 1000 * 2
            for offset in range(0, len(pcm), frame_bytes):
                packet = bytes(pcm[offset:offset + frame_bytes])
                if len(packet) < frame_bytes:
                    packet += bytes(frame_bytes - len(packet))
                await client.send_audio(packet)
                await asyncio.sleep_ms(60)
            del pcm
            await client.stop_listening()
            print("录音已发送，等待官方回复。")
            while True:
                kind, data = await asyncio.wait_for_ms(client.receive(), 45000)
                if kind == "opus":
                    if packets is not None:
                        if prebuffer_ms:
                            while len(packets) >= 2 * prebuffer_frames:
                                if playback.done():
                                    await playback
                                await asyncio.sleep_ms(10)
                        packets.append(data)
                        if prebuffer_ms:
                            available.set()
                            if len(packets) >= prebuffer_frames:
                                ready.set()
                    else:
                        decoded = decoder.decode(data)
                        if not frames:
                            speaker.open()
                        await speaker.write(decoded)
                    frames += 1
                elif data.get("type") == "mcp":
                    await client.handle_mcp(data)
                elif data.get("type") == "stt":
                    transcript = data.get("text", "")
                    print("识别：" + transcript)
                elif data.get("type") == "tts":
                    if data.get("state") == "sentence_start" and data.get("text"):
                        print("AI：" + data["text"])
                    if data.get("state") == "stop":
                        if playback is not None:
                            finished.set()
                            ready.set()
                            available.set()
                            await playback
                        elif frames:
                            if buffer_reply:
                                speaker.open()
                                for packet in packets:
                                    await speaker.write(decoder.decode(packet))
                            await speaker.finish()
                        print("官方回复音频：{} 帧".format(frames))
                        break
                elif data.get("type") in ("error", "alert"):
                    raise OSError(data.get("message") or data.get("text") or "Official service error")
        finally:
            try:
                if playback is not None:
                    playback.cancel()
                    try:
                        await playback
                    except asyncio.CancelledError:
                        pass
            finally:
                if speaker is not None:
                    speaker.close()
                await client.close()
        if once:
            return transcript, frames
        await button.wait_released()
