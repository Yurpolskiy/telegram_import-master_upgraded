#!/usr/bin/env python3
"""
Imported Messages Deleter for Telegram (Telethon)
==========================================================
Finds all messages with the fwd_from.imported == True flag
and deletes them from the chat (only for yourself or for everyone).

Usage:
    python delete_imported.py --peer "username or number"
    python delete_imported.py --peer "username or number" --for_everyone
    python delete_imported.py --peer "username or number" --test_only
    python delete_imported.py --peer "username or number" --limit 1000
"""

import asyncio
import argparse
import configparser
import os
import sys
from telethon import TelegramClient
from telethon.errors import (
    FloodWaitError, UsernameNotOccupiedError, UsernameInvalidError,
    PhoneNumberInvalidError, AuthKeyUnregisteredError, ApiIdInvalidError,
    UserDeactivatedError, SessionPasswordNeededError, PeerFloodError,
    MessageDeleteForbiddenError, ChatAdminRequiredError
)


# ─────────────────────────────────────────────
# UTILITIES
# ─────────────────────────────────────────────

def load_config():
    config_path = "config.ini"

    if not os.path.exists(config_path):
        if os.path.exists("config_template.ini"):
            print("❌ config.ini not found!")
            print("   Copy config_template.ini → config.ini and fill in api_id and api_hash.")
        else:
            print("❌ config.ini not found!")
            print("   Create a config.ini file:")
            print()
            print("   [API]")
            print("   api_id = YOUR_API_ID")
            print("   api_hash = YOUR_API_HASH")
            print()
            print("   Get your keys at: https://my.telegram.org/apps")
        sys.exit(1)

    config = configparser.ConfigParser()
    config.read(config_path, encoding="utf-8")

    if "API" not in config:
        print("❌ config.ini is missing the [API] section!")
        sys.exit(1)

    if not config["API"].get("api_id", "").strip():
        print("❌ api_id is not set in config.ini!")
        sys.exit(1)

    if not config["API"].get("api_hash", "").strip():
        print("❌ api_hash is not set in config.ini!")
        sys.exit(1)

    if config["API"]["api_id"].strip() == "YOUR_API_ID":
        print("❌ You haven't replaced YOUR_API_ID with a real key!")
        print("   Get your keys at: https://my.telegram.org/apps")
        sys.exit(1)

    try:
        api_id = int(config["API"]["api_id"].strip())
    except ValueError:
        print(f"❌ api_id must be a number, not '{config['API']['api_id']}'")
        sys.exit(1)

    return api_id, config["API"]["api_hash"].strip()


async def resolve_peer_safe(client, peer):
    try:
        entity = await client.get_entity(peer)
        return entity
    except UsernameNotOccupiedError:
        print(f"\n❌ Username does not exist: {peer}")
        sys.exit(1)
    except UsernameInvalidError:
        print(f"\n❌ Invalid username format: {peer}")
        sys.exit(1)
    except PhoneNumberInvalidError:
        print(f"\n❌ Invalid phone number format: {peer}")
        print("   Example: +4915231603943 (with + and country code, no spaces)")
        sys.exit(1)
    except ValueError:
        print(f"\n❌ User not found: {peer}")
        print("   Possible reasons:")
        print("   • User has hidden their phone number in privacy settings")
        print("   • You have never chatted with this user")
        print("   💡 Try @username instead of phone number")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Could not find user {peer}: {type(e).__name__}: {e}")
        print("   💡 Try @username instead of phone number")
        sys.exit(1)


# ─────────────────────────────────────────────
# MAIN FUNCTION
# ─────────────────────────────────────────────

async def delete_imported(peer, for_everyone=False, test_only=False, limit=None):
    api_id, api_hash = load_config()

    try:
        async with TelegramClient("tg_session", api_id, api_hash) as client:
            me = await client.get_me()
            print(f"✅ Logged in as: {me.first_name} ({me.phone})")

            print(f"🔍 Looking up user: {peer}")
            entity = await resolve_peer_safe(client, peer)
            chat_name = getattr(entity, 'first_name', '') or getattr(entity, 'title', peer)
            print(f"   ✅ Found: {chat_name}")

            print(f"\n🔍 Scanning messages{f' (limit: {limit})' if limit else ' (all)'}...")
            if test_only:
                print("⚠️  TEST MODE — no messages will be deleted")
            print(f"{'🗑  Mode: delete for both participants' if for_everyone else '🗑  Mode: delete only for yourself'}")
            print()

            imported_ids = []
            total_scanned = 0
            scan_errors = 0

            try:
                async for message in client.iter_messages(entity, limit=limit, wait_time=0):
                    total_scanned += 1

                    if total_scanned % 1000 == 0:
                        print(f"   Scanned: {total_scanned}, found: {len(imported_ids)}...")

                    try:
                        if message.fwd_from and getattr(message.fwd_from, 'imported', False):
                            imported_ids.append(message.id)
                    except Exception:
                        scan_errors += 1
                        continue

            except FloodWaitError as e:
                print(f"\n⏳ Telegram asks to wait {e.seconds} sec — this is normal, resuming after pause...")
                for remaining in range(e.seconds, 0, -1):
                    print(f"   ⏱  Remaining: {remaining} sec...   ", end="\r")
                    await asyncio.sleep(1)
                print()
            except ChatAdminRequiredError:
                print("\n❌ No admin rights to view this chat's history")
                sys.exit(1)
            except Exception as e:
                print(f"\n❌ Error while fetching messages: {type(e).__name__}: {e}")
                sys.exit(1)

            print(f"\n📊 Scanned: {total_scanned} messages")
            if scan_errors > 0:
                print(f"⚠️  Scan errors: {scan_errors}")
            print(f"📥 Imported messages found: {len(imported_ids)}")

            if total_scanned == 0:
                print("\n⚠️  No messages found in this chat")
                return

            if not imported_ids:
                print("\n✨ No imported messages found!")
                if limit:
                    print(f"   ℹ️  Only the last {limit} messages were checked")
                    print(f"   💡 Try without --limit to scan the entire chat")
                return

            if test_only:
                print(f"\n🔍 TEST: {len(imported_ids)} messages would be deleted")
                print(f"   First 10 IDs: {imported_ids[:10]}")
                return

            if len(imported_ids) > 500:
                print(f"\n⚠️  {len(imported_ids)} messages will be deleted. Continue? (y/n): ", end="")
                if input().strip().lower() != "y":
                    print("Cancelled.")
                    return

            # Delete in batches of 100
            print(f"\n🗑  Deleting {len(imported_ids)} messages...")
            deleted = 0
            failed = 0
            batch_size = 100

            for i in range(0, len(imported_ids), batch_size):
                batch = imported_ids[i:i + batch_size]
                try:
                    await client.delete_messages(entity, batch, revoke=for_everyone)
                    deleted += len(batch)
                    print(f"   Deleted: {deleted}/{len(imported_ids)}")
                except FloodWaitError as e:
                    print(f"   ⏳ Flood wait {e.seconds} sec...")
                    await asyncio.sleep(e.seconds)
                    try:
                        await client.delete_messages(entity, batch, revoke=for_everyone)
                        deleted += len(batch)
                    except Exception as e2:
                        print(f"   ⚠️  Could not delete batch after waiting: {e2}")
                        failed += len(batch)
                except MessageDeleteForbiddenError:
                    print(f"   ⚠️  No permission to delete some messages (may be too old)")
                    failed += len(batch)
                except Exception as e:
                    print(f"   ⚠️  Batch error: {type(e).__name__}: {e}")
                    failed += len(batch)
                    await asyncio.sleep(2)

            print(f"\n✅ Done!")
            print(f"   Deleted: {deleted} messages")
            if failed > 0:
                print(f"   ⚠️  Failed to delete: {failed} messages")

    except ApiIdInvalidError:
        print("❌ Invalid api_id or api_hash in config.ini!")
        print("   Get your keys at: https://my.telegram.org/apps")
        sys.exit(1)
    except AuthKeyUnregisteredError:
        print("❌ Session expired or was revoked!")
        print("   Delete tg_session.session and run again")
        sys.exit(1)
    except SessionPasswordNeededError:
        print("❌ Two-factor authentication password required")
        sys.exit(1)
    except UserDeactivatedError:
        print("❌ Account is banned or deactivated")
        sys.exit(1)
    except PeerFloodError:
        print("❌ Account is temporarily restricted by Telegram")
        print("   Wait a few hours and try again")
        sys.exit(1)
    except KeyboardInterrupt:
        print(f"\n⛔ Interrupted by user")
        sys.exit(0)
    except Exception as e:
        print(f"❌ Unexpected error: {type(e).__name__}: {e}")
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description="Telegram Imported Messages Deleter")
    parser.add_argument("--peer", required=True, help="@username or phone number (+4915231603943)")
    parser.add_argument("--for_everyone", action="store_true", help="Delete for both participants")
    parser.add_argument("--test_only", action="store_true", help="Only show count, do not delete")
    parser.add_argument("--limit", type=int, default=None, help="Check only the last N messages")
    args = parser.parse_args()

    asyncio.run(delete_imported(
        peer=args.peer,
        for_everyone=args.for_everyone,
        test_only=args.test_only,
        limit=args.limit
    ))


if __name__ == "__main__":
    main()
