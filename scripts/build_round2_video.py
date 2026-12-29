"""Build the four-to-five-minute Round 2 walkthrough from captured product screens.

Requires Pillow, edge-tts, and imageio-ffmpeg. Run after capture_round2_live.py.
"""

from __future__ import annotations

import asyncio
import subprocess
import wave
from pathlib import Path

import edge_tts
import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets" / "demo"
WORK = ASSETS / "round2-video-work"
WORK.mkdir(exist_ok=True)
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
OUT = ASSETS / "round2-walkthrough.mp4"
FONT = Path(r"C:\Windows\Fonts\segoeui.ttf")
FONT_BOLD = Path(r"C:\Windows\Fonts\segoeuib.ttf")

# This script uses public judge screens only. The local Docker captures are
# separately labelled; no production/customer records are represented.
SCENES = [
    (
        "THE SIGNAL IS ONLY THE START",
        "round2-live-landing.png",
        "A familiar incident begins with an alert. It tells an operations team that a dashboard is stale, or that tracking has slowed, but it does not identify the first failure. CausalPin investigates the chain of evidence, prepares a specific recommendation, and leaves the final decision with a human reviewer.",
        "HOSTED PRODUCT",
    ),
    (
        "STEP INSIDE THE LIVE APP",
        "round2-live-entry.png",
        "The public application has a real sign-in flow and a one-click judge entry. An explorer can create an account and see only their own practice runs. The judge entry opens prepared evaluation cases, without requiring a password or access to another user's workspace. This is the actual deployed interface, connected to its backend and PostgreSQL database.",
        "HOSTED PRODUCT",
    ),
    (
        "A DATASET WITH A CLEAR ORIGIN",
        "round2-live-dashboard.png",
        "For Round Two, we added a reproducible synthetic operational dataset. It contains two thousand four hundred generated orders across five regions and fourteen days, fifteen time-stamped source events, and four incident signals. These records live in PostgreSQL, and the app labels them as synthetic. They are not FedEx data or customer records.",
        "HOSTED SYNTHETIC DATA",
    ),
    (
        "CASE ONE: SCHEMA DRIFT",
        "round2-live-case-4.png",
        "Consider the stale order summary. A configured source column no longer matches the order table. To prove the failure, the seed workflow executes an aggregation against those generated PostgreSQL rows and records the resulting undefined-column error. CausalPin retrieves that source evidence in observed mode; the expected diagnosis is not inserted as an answer.",
        "HOSTED SYNTHETIC DATA",
    ),
    (
        "FOLLOW THE CAUSAL PATH",
        "round2-live-case-4-section-1.png",
        "The investigator links the failed aggregation to later skipped publishing and a stale dashboard summary. A causal link requires two distinct records, increasing event times, the same trace identifier, and a declared dependency. The result is a diagnosed case with cited evidence and a seventy-two percent confidence score. A score alone is never treated as proof.",
        "HOSTED SYNTHETIC DATA",
    ),
    (
        "CASE TWO: CARRIER THROTTLING",
        "round2-live-case-3.png",
        "A second case models a carrier API returning HTTP four twenty-nine during a tracking burst. Retry budget exhaustion is followed by a growing queue and stale shipment status. These events and metrics are simulated, and they are marked as such in their source records. The point is to test whether CausalPin can trace a different failure pattern through the same evidence rules.",
        "HOSTED SIMULATED EVENTS",
    ),
    (
        "CASE THREE: MISSING COLD-CHAIN READINGS",
        "round2-live-case-2.png",
        "In the cold-chain case, a telemetry gateway stops uploading readings. The evaluator does not claim that temperature went out of range. Instead, the missing readings delay evaluation and send the shipment for manual review. This distinction matters: a gap in monitoring is a reason to investigate, not evidence that an excursion happened.",
        "HOSTED SIMULATED EVENTS",
    ),
    (
        "CASE FOUR: KNOW WHEN TO STOP",
        "round2-live-case-1.png",
        "The fourth signal is deliberately incomplete. Inventory sync stopped reporting, but there is no downstream record to connect to its missing heartbeat. CausalPin returns an inconclusive outcome rather than inventing a root cause. For reviewers, that is a useful result: it names the evidence gap and keeps an unsupported change out of the approval queue.",
        "HOSTED SYNTHETIC DATA",
    ),
    (
        "A SEPARATE EXECUTED-WORK DEMO",
        "round2-evidence.png",
        "There is also a separate local Docker demonstration. Its order platform starts with fifty source orders, runs a healthy aggregation, then an operator changes one configuration field. The next PostgreSQL query fails, and the platform emits the resulting events. This local demo is distinct from the larger hosted synthetic dataset, and neither contains real customer data.",
        "LOCAL DOCKER DEMO",
    ),
    (
        "FROM DIAGNOSIS TO A DECISION PACKAGE",
        "round2-approval.png",
        "Round Two adds a reviewer-facing action package. It includes the proposed change, evidence identifiers, affected component, risks, validation steps, and a rollback path. In the local schema-drift example, the configuration location is identified by the source event and still marked unverified until an engineer checks it. The application does not execute the proposed change.",
        "LOCAL DOCKER DEMO",
    ),
    (
        "CHALLENGE THE EVIDENCE",
        "round2-challenge.png",
        "A reviewer can challenge a recommendation by withholding one cited record in a read-only preview. The preview shows which action loses support, while the stored investigation stays intact. This makes evidence dependency visible in a way that a confidence number cannot. A reviewer can then approve, reject, or request more investigation with a recorded reason.",
        "LOCAL DOCKER DEMO",
    ),
    (
        "SAFE BY DESIGN",
        "round2-live-case-4.png",
        "The architecture separates the investigator from its verifier. Source access uses a restricted read-only database role. The gateway validates queries and masks sensitive values. Reports are signed, and authorization gates who can make a decision. Even an approved recommendation remains unapplied; there is no remediation endpoint hidden behind the button. The observed cases need no external model call.",
        "HOSTED PRODUCT",
    ),
    (
        "TRY IT AND INSPECT THE PROOF",
        "round2-live-dashboard.png",
        "Open causalpin dot vercel dot app, choose Explore as a judge, and inspect the four hosted cases. Start with schema drift, then compare carrier throttling, cold-chain telemetry, and the inconclusive inventory case. The public dataset is synthetic and reproducible. CausalPin is a working single-tenant pilot; broader release still needs tenant isolation, retention controls, load testing, and a formal accessibility audit.",
        "CAUSALPIN.VERCEL.APP",
    ),
]


def frame(index: int, title: str, filename: str, label: str) -> Path:
    image = Image.new("RGB", (1920, 1080), "#101a32")
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((49, 112, 1871, 1024), radius=25, fill="#e9e5dd")
    shot = Image.open(ASSETS / filename).convert("RGB")
    shot.thumbnail((1780, 884), Image.Resampling.LANCZOS)
    image.paste(shot, ((1920 - shot.width) // 2, 127 + (884 - shot.height) // 2))
    draw.rectangle((0, 0, 1920, 112), fill="#101a32")
    draw.text((55, 21), "CAUSALPIN  /  ROUND 2", font=ImageFont.truetype(str(FONT_BOLD), 24), fill="#73e4df")
    draw.text((55, 53), title, font=ImageFont.truetype(str(FONT_BOLD), 39), fill="#f7fbff")
    draw.rounded_rectangle((1390, 33, 1870, 82), radius=16, fill="#234573")
    draw.text((1413, 44), label, font=ImageFont.truetype(str(FONT_BOLD), 23), fill="#eaffff")
    draw.rounded_rectangle((49, 899, 1871, 1024), radius=23, fill="#101a32")
    draw.text((1780, 1033), f"{index + 1:02d} / {len(SCENES):02d}", font=ImageFont.truetype(str(FONT), 19), fill="#a9c4db")
    path = WORK / f"scene-{index + 1:02d}.png"
    image.save(path, optimize=True)
    return path


async def speak() -> None:
    for index, (_, _, narration, _) in enumerate(SCENES, 1):
        path = WORK / f"voice-{index:02d}.mp3"
        if not path.exists():
            voice = edge_tts.Communicate(narration, "en-IN-NeerjaExpressiveNeural", rate="-8%")
            await voice.save(str(path))
        print("voice", index, path.stat().st_size, flush=True)


def stamp(seconds: float) -> str:
    millis = round(seconds * 1000)
    h, remain = divmod(millis, 3_600_000)
    m, remain = divmod(remain, 60_000)
    s, ms = divmod(remain, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def main() -> None:
    asyncio.run(speak())
    pcm = bytearray()
    scenes: list[tuple[Path, float]] = []
    subtitles = []
    script = ["# CausalPin Round 2 walkthrough", "", "Voice: en-IN-NeerjaExpressiveNeural. Hosted data is synthetic.", ""]
    elapsed = 0.0
    for index, (title, filename, narration, label) in enumerate(SCENES):
        image = frame(index, title, filename, label)
        raw = subprocess.run(
            [FFMPEG, "-hide_banner", "-loglevel", "error", "-i", str(WORK / f"voice-{index+1:02d}.mp3"),
             "-af", "atempo=1.32", "-f", "s16le", "-ac", "1", "-ar", "24000", "pipe:1"],
            check=True, capture_output=True,
        ).stdout
        spoken = len(raw) / 48000
        duration = spoken + 1.1
        pcm.extend(raw)
        pcm.extend(b"\0" * round((duration - spoken) * 48000))
        scenes.append((image, duration))
        # Sentence-level cues stay readable during the voiceover.
        groups = [part.strip() for part in narration.replace(". ", ".| ").split("|")]
        speech_time = elapsed
        for group in groups:
            if not group:
                continue
            group_time = spoken * len(group) / len(narration)
            subtitles.append((speech_time, speech_time + group_time, group))
            speech_time += group_time
        script.extend([f"## {index+1:02d}. {title} ({label})", "", narration, ""])
        elapsed += duration
        print("scene", index + 1, f"{duration:.2f}s", flush=True)

    with wave.open(str(WORK / "narration.wav"), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(24000)
        wav.writeframes(pcm)
    srt = "\n\n".join(
        f"{index}\n{stamp(start)} --> {stamp(end)}\n{text}"
        for index, (start, end, text) in enumerate(subtitles, 1)
    ) + "\n"
    (ASSETS / "round2-walkthrough.srt").write_text(srt, encoding="utf-8")
    (ASSETS / "round2-narration-script.md").write_text("\n".join(script), encoding="utf-8")
    concat = WORK / "frames.txt"
    lines = []
    for image, duration in scenes:
        lines.extend([f"file '{image.as_posix()}'", f"duration {duration:.6f}"])
    lines.append(f"file '{scenes[-1][0].as_posix()}'")
    concat.write_text("\n".join(lines) + "\n", encoding="utf-8")
    subprocess.run(
        [FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(concat),
         "-i", str(WORK / "narration.wav"), "-vf", "subtitles=assets/demo/round2-walkthrough.srt:force_style='Fontname=Arial,Fontsize=10,Outline=1,MarginV=30'",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
         "-pix_fmt", "yuv420p", "-r", "30", "-c:a", "aac", "-b:a", "128k", "-t", f"{elapsed:.3f}", str(OUT)],
        check=True,
    )
    print(OUT, "duration", elapsed, flush=True)


if __name__ == "__main__":
    main()
