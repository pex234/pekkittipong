"""Render independent, frame-aligned shots and concatenate without re-encoding."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
LIB = Path(os.getenv('LEMO_OPUSCAR_HOME', '/workspace/lemo-opuscar')).resolve()
os.environ['LEMO_OPUSCAR_HOME'] = str(LIB)
if shutil.which('chromium'):
    os.environ.setdefault('PLAYWRIGHT_CHROME', shutil.which('chromium'))
SIZE = ['--size', '1080x1920']
LIMIT = dict(street=4, spread=4.2, escape=4, mountains=3.6)


def run(*args):
    subprocess.run(args, check=True)


def verify(path, frames):
    info = json.loads(subprocess.check_output([
        'ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_streams',
        '-of', 'json', path]))['streams'][0]
    if (info['codec_name'], info['width'], info['height'], int(info['nb_frames']),
            info['r_frame_rate']) != ('h264', 1080, 1920, frames, '30/1'):
        raise ValueError(info)
    run('ffmpeg', '-v', 'error', '-xerror', '-i', path, '-f', 'null', '-')


def compile_shots(data, names):
    result = []
    cursor = 0
    for name in names:
        scene, actor, seconds, th, en = data['shots'][name]
        frames = round(seconds * 30)
        if not 1 <= seconds <= LIMIT[scene] or abs(frames/30-seconds) > 1e-7:
            raise ValueError(name)
        if not re.search('[ก-๛]', th) or not en.strip():
            raise ValueError('Missing captions: ' + name)
        result.append(dict(name=name, scene=scene, actor=data['cast'][actor],
                           start=cursor/30, end=(cursor+frames)/30, th=th, en=en))
        cursor += frames
    if not result:
        raise ValueError('Empty episode')
    return result, cursor


def main(source, output, *episodes):
    data = json.loads(Path(source).read_text())
    out = Path(output).resolve()
    cache = out / 'cache'
    cache.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out) as temp:
        work = Path(temp)
        page = work / 'page'
        shutil.copytree(ROOT/'demo', page, ignore=shutil.ignore_patterns('detail'))
        film = page/'film.js'
        base, marker, _ = film.read_text().partition('// ---------- overlays')
        if not marker or 'import { person }' not in base:
            raise RuntimeError('Incompatible demo')
        base = base.replace('import { person }', 'import { person as drawActor }')
        player = (ROOT/'player.js').read_text()
        digest = hashlib.sha256()
        for folder in (page, LIB/'core/render'):
            for file in sorted(folder.rglob('*')):
                if file.is_file():
                    digest.update(file.read_bytes())
        for command in (['ffmpeg','-version'], [os.environ['PLAYWRIGHT_CHROME'],'--version']):
            digest.update(subprocess.check_output(command))
        for episode in episodes or data['episodes']:
            if not re.fullmatch(r'[\w-]+', episode):
                raise ValueError(episode)
            names = data['episodes'][episode]
            timeline, total = compile_shots(data, names)

            def write_page(items):
                # Chromium software rasterization is expensive with a blur per window.
                scenes = base
                if any(item['scene'] == 'escape' for item in items):
                    scenes = scenes.replace(
                        "c.filter = 'blur(7px)'; buildings(c, RUN_MID",
                        "octx.clearRect(0,0,W,H); buildings(octx, RUN_MID"
                    ).replace(
                        "px); c.fillStyle = '#a3958c';",
                        "px); c.filter = 'blur(7px)'; c.drawImage(off,0,0); c.fillStyle = '#a3958c';"
                    )
                code = scenes + '\nconst timeline = ' + json.dumps(items) + ';\n' + player
                film.write_text(code)
                return code

            write_page(timeline)
            for check in ('shotcheck', 'subcheck'):
                run('node', ROOT/f'checks/{check}.mjs', page, *SIZE)
            entries = []
            for name in names:
                single, count = compile_shots(data, [name])
                code = write_page(single)
                key = hashlib.sha256(digest.digest()+code.encode()).hexdigest()
                clip = cache/(key+'.mp4')
                if not clip.exists():
                    print('render', name, flush=True)
                    tmp = work/'shot.mp4'
                    run('node', LIB/'core/render/video.mjs', page, *SIZE, '--fps', '30',
                        '--workers', '2', '--out', tmp)
                    verify(tmp, count)
                    tmp.replace(clip)
                else:
                    print('reuse', name, flush=True)
                    verify(clip, count)
                entries.append('file cache/'+clip.name)
            listing = out/(episode+'.txt')
            listing.write_text('\n'.join(entries)+'\n')
            final = work/'final.mp4'
            run('ffmpeg','-v','error','-f','concat','-i',listing,'-c','copy',
                '-movflags','+faststart',final)
            verify(final, total)
            final.replace(out/(episode+'.mp4'))
            (out/(episode+'.json')).write_text(json.dumps(timeline, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main(*sys.argv[1:])
