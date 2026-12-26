"""Edge TTS via configured network routes, with full TLS verification."""
import asyncio
import sys
from pathlib import Path
from urllib.request import getproxies, proxy_bypass

import edge_tts
from edge_tts.communicate import SSL_CTX
from edge_tts.exceptions import ConnectionClosedBeforeAudio


async def generate(voice, text, dest):
    SSL_CTX.load_default_certs()
    routes = getproxies()
    proxy = None if proxy_bypass('speech.platform.bing.com') else (
        routes.get('wss') or routes.get('https'))
    for attempt in range(3):
        data = bytearray()
        try:
            async for part in edge_tts.Communicate(text, voice, proxy=proxy, max_retries=0).stream():
                if part['type'] == 'audio':
                    data.extend(part['data'])
        except ConnectionClosedBeforeAudio:
            if attempt == 2:
                raise
            await asyncio.sleep(2 ** (attempt + 1))
            continue
        if not data:
            raise RuntimeError('No audio received')
        Path(dest).write_bytes(data)
        return


if __name__ == '__main__':
    asyncio.run(generate(*sys.argv[1:]))
