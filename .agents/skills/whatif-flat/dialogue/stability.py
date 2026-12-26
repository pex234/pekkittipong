import asyncio, json, sys
from pathlib import Path
import soundfile as sf
from stable_edge import line, SR, VOICES


async def test(out):
    lines = json.loads(Path(__file__).with_name("interview.json").read_text())[
        "episodes"
    ]["truth"]
    extra = ["วันนี้มี 1 คน", "ราคา 25 บาท", "ข้าว ขาว ข่าว", "รอก่อน, แล้วค่อยไป"]
    tests = {r: [s[1] for s in lines if s[0] == r] + extra for r in VOICES}
    tests["M"] += ["ผมมี 100 บาท", "ป้า พา ม้า มา"]
    out.mkdir(parents=True, exist_ok=True)
    for i in range(10):
        for r in VOICES:
            name = f"{r}{i + 1:02}"
            text = tests[r][i]
            events = []
            try:
                x = await line(r, text, out / "voice/edge-v1", events)
                sf.write(out / (name + ".wav"), x, SR)
                result = "ok"
            except Exception as e:
                result = type(e).__name__
            record = dict(id=name, text=text, events=events, result=result)
            with (out / "attempts.jsonl").open("a") as f:
                print(json.dumps(record, ensure_ascii=False), file=f)
            print(record, flush=True)


if __name__ == "__main__":
    asyncio.run(test(Path(sys.argv[1])))
