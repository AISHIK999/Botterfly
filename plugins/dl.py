#!/usr/bin/env python

import asyncio
import glob
from shutil import rmtree
from tempfile import mkdtemp
from uuid import uuid4

from telethon import events

from plugins.commands import dl
from plugins.utils import safe_handler
from userbot import botterfly

COMMAND_NAME = "dl"

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp"}
VIDEO_EXTS = {".mp4", ".mkv", ".webm", ".mov", ".avi"}


@botterfly.on(events.NewMessage(**dl))
@safe_handler
async def dl(event):
    """
    Download media (video, image, or gallery) from any site yt-dlp supports
    — YouTube, Instagram, Facebook, Twitter/X, TikTok, Reddit, etc.

    USAGE:
    $dl <link>
    (or reply to a message containing the link with $dl)
    """
    parts = event.message.message.split(maxsplit=1)
    link = parts[1] if len(parts) > 1 else None
    if not link and event.is_reply:
        replied = await event.get_reply_message()
        link = replied.message if replied else None

    if not link:
        await event.edit(
            "Please provide a link to download.\n"
            "Example: `.dl https://www.instagram.com/p/xxxxx/`"
        )
        return

    workdir = mkdtemp(prefix="dl_")
    uid = uuid4().hex
    # Let yt-dlp pick the real extension itself instead of forcing mp4 —
    # this is what breaks pure-image posts.
    out_template = f"{workdir}/{uid}_%(id)s.%(ext)s"

    await event.edit("`Downloading...`")
    process = await asyncio.create_subprocess_exec(
        "yt-dlp",
        "-f",
        "bv*+ba/b",  # best video+audio if present, else best single stream (covers images too)
        "--merge-output-format",
        "mp4",  # only applies when a video+audio merge actually happens
        "-o",
        out_template,
        "--no-playlist-reverse",
        link,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        cwd=workdir,
    )

    _, stderr = await process.communicate()

    if process.returncode != 0:
        await event.edit(f"`Download failed:\n{stderr.decode('utf-8')[:500]}`")
        rmtree(workdir, ignore_errors=True)
        return

    files = sorted(glob.glob(f"{workdir}/{uid}_*"))
    if not files:
        await event.edit("`Download failed: no file produced.`")
        rmtree(workdir, ignore_errors=True)
        return

    await event.edit("`Sending...`")
    try:
        if len(files) == 1:
            await event.client.send_file(event.chat_id, files[0])
        else:
            # e.g. Instagram carousel / multi-image gallery post
            await event.client.send_file(event.chat_id, files)
    finally:
        rmtree(workdir, ignore_errors=True)

    await event.delete()
