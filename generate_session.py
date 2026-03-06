#!/usr/bin/env python3
"""
Run this ONCE on your local machine (not the server) to generate a StringSession.
Copy the output string into your .env file as TELEGRAM_STRING_SESSION.

Usage:
    python generate_session.py
"""
import asyncio
from telethon import TelegramClient
from telethon.sessions import StringSession

API_ID = int(input("Enter your api_id from my.telegram.org: ").strip())
API_HASH = input("Enter your api_hash from my.telegram.org: ").strip()


async def main():
    async with TelegramClient(StringSession(), API_ID, API_HASH) as client:
        session_str = client.session.save()
        print("\n" + "=" * 60)
        print("SUCCESS! Add this to your .env file:")
        print(f"TELEGRAM_STRING_SESSION={session_str}")
        print("=" * 60)
        print("\nThis session never expires. Keep it SECRET.")
        me = await client.get_me()
        print(f"Logged in as: {me.first_name} (@{me.username})")


asyncio.run(main())
