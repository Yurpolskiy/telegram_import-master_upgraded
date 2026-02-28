#!/usr/bin/env python3
"""
Telegram History Importer (Pyrogram)
=====================================
Imports exported Telegram chat (result.json) back into Telegram.

Usage:
    python telegram_import.py --path "C:\\Users\\zip\\Downloads\\Telegram Desktop\\chat" --peer "number or username"
    python telegram_import.py --path "..." --peer "number or username" --test_only
    python telegram_import.py --path "..." --peer "number or username" --limit 500
"""

import argparse
import configparser
import json
import math
import mimetypes
import os
import pathlib
import tempfile
import sys
import asyncio
import pandas as pd
from dateutil.parser import parse
from pyrogram import Client
from pyrogram.raw import functions, types as raw_types
from pyrogram.errors import (
    FloodWait, PeerIdInvalid, UsernameNotOccupied, UsernameInvalid,
    PhoneNumberInvalid, UserPrivacyRestricted, ChatAdminRequired,
    ChatWriteForbidden, UserNotParticipant, SessionPasswordNeeded,
    AuthKeyUnregistered, ApiIdInvalid, InputUserDeactivated,
    UserDeactivated, ChannelPrivate, PeerFlood
)
from tqdm import tqdm


# ─────────────────────────────────────────────
# UTILITIES
# ─────────────────────────────────────────────

def load_config():
    """Loads config.ini with detailed error messages."""
    config_path = "config.ini"

    if not os.path.exists(config_path):
        if os.path.exists("config_template.ini"):
            print("❌ config.ini not found!")
            print("   Copy config_template.ini → config.ini and fill in api_id and api_hash.")
        else:
            print("❌ config.ini not found!")
            print("   Create a config.ini file with the following content:")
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
        print("   Make sure the file starts with [API]")
        sys.exit(1)

    if "api_id" not in config["API"] or not config["API"]["api_id"].strip():
        print("❌ api_id is not set in config.ini!")
        print("   Get your keys at: https://my.telegram.org/apps")
        sys.exit(1)

    if "api_hash" not in config["API"] or not config["API"]["api_hash"].strip():
        print("❌ api_hash is not set in config.ini!")
        print("   Get your keys at: https://my.telegram.org/apps")
        sys.exit(1)

    if config["API"]["api_id"].strip() == "YOUR_API_ID":
        print("❌ You haven't replaced YOUR_API_ID with a real key in config.ini!")
        print("   Get your keys at: https://my.telegram.org/apps")
        sys.exit(1)

    try:
        api_id = int(config["API"]["api_id"].strip())
    except ValueError:
        print(f"❌ api_id must be a number, not '{config['API']['api_id']}'")
        sys.exit(1)

    api_hash = config["API"]["api_hash"].strip()
    return api_id, api_hash


def load_result_json(path):
    """Loads result.json with detailed error messages."""
    file = path / "result.json"

    if not path.exists():
        print(f"❌ Folder not found: {path}")
        print("   Check the path in the --path argument")
        sys.exit(1)

    if not file.exists():
        files_in_dir = list(path.iterdir()) if path.exists() else []
        print(f"❌ result.json not found in folder: {path}")
        if files_in_dir:
            print(f"   Files in folder: {[f.name for f in files_in_dir[:10]]}")
        print("   Make sure the export was done in JSON format (not HTML)")
        sys.exit(1)

    try:
        with open(file, encoding="utf-8") as f:
            data = json.load(f)
    except json.JSONDecodeError as e:
        print(f"❌ result.json is corrupted or not valid JSON: {e}")
        sys.exit(1)
    except PermissionError:
        print(f"❌ No permission to read file: {file}")
        sys.exit(1)

    if "messages" not in data:
        print("❌ result.json has no 'messages' field — possibly wrong export format")
        sys.exit(1)

    if len(data["messages"]) == 0:
        print("⚠️  result.json contains no messages to import")
        sys.exit(0)

    return data


async def resolve_peer_safe(client, peer):
    """Resolves peer with detailed error messages."""
    try:
        return await client.resolve_peer(peer)
    except PeerIdInvalid:
        print(f"❌ User not found: {peer}")
        print("   Possible reasons:")
        print("   • Invalid phone number (check format: +4915231603943)")
        print("   • User has hidden their phone number in privacy settings")
        print("   • You have never chatted with this user in Telegram")
        print("   💡 Try using @username instead of phone number")
        sys.exit(1)
    except UsernameNotOccupied:
        print(f"❌ Username does not exist: {peer}")
        sys.exit(1)
    except UsernameInvalid:
        print(f"❌ Invalid username format: {peer}")
        print("   Username must start with @ or be a phone number (+...)")
        sys.exit(1)
    except PhoneNumberInvalid:
        print(f"❌ Invalid phone number format: {peer}")
        print("   Example of correct format: +4915231603943")
        sys.exit(1)
    except ChannelPrivate:
        print(f"❌ This is a private channel/group, access denied: {peer}")
        sys.exit(1)
    except Exception as e:
        print(f"❌ Could not find user {peer}: {e}")
        print("   Try @username instead of phone number")
        sys.exit(1)


# ─────────────────────────────────────────────
# CONVERSION
# ─────────────────────────────────────────────

def convert_to_whatsapp_format(data, only_first_n_messages=math.inf):
    try:
        df = pd.DataFrame.from_dict(data["messages"]).sort_values(by=["date"])
    except Exception as e:
        print(f"❌ Error processing messages from result.json: {e}")
        sys.exit(1)

    if math.isfinite(only_first_n_messages):
        df = df[:int(only_first_n_messages)]

    filelist = dict()
    messages = list()
    skipped = 0

    for index, row in df.iterrows():
        try:
            date = parse(row["date"])
        except Exception:
            skipped += 1
            continue

        if (len(messages) == 0) and (data.get('type') in ['private_group', 'public_supergroup']):
            if row.get('action') == 'create_group':
                messages.append("{dt} - {actor} created group \"{title}\"\n".format(
                    dt=date.strftime("%d/%m/%y, %H:%M:%S"),
                    actor=row.get("actor", ""),
                    title=row.get("title", "")
                ))
                continue

        if row.get("type") != "message":
            skipped += 1
            continue

        sender = row.get("from", "Unknown")
        if pd.isnull(sender) if isinstance(sender, float) else False:
            sender = "Unknown"

        is_photo = False
        file = None
        if "file" in row.index and not pd.isnull(row["file"]):
            file = row["file"]
        elif "photo" in row.index and not pd.isnull(row["photo"]):
            file = row["photo"]
            is_photo = True
        elif "contact_vcard" in row.index and not pd.isnull(row["contact_vcard"]):
            file = row["contact_vcard"]

        text = row.get("text", "")
        media_type = row.get("media_type", None)

        if media_type == "sticker":
            emoji = row.get("sticker_emoji", "")
            text = emoji if not (isinstance(emoji, float) and pd.isnull(emoji)) else ""

        if isinstance(text, list):
            text = "".join(
                part["text"] if isinstance(part, dict) else part
                for part in text
            )

        if isinstance(text, float) or text is None:
            text = ""

        message = "{dt} - {sender}: ".format(
            dt=date.strftime("%d/%m/%y, %H:%M:%S"),
            sender=sender
        )

        if file is not None:
            filename = os.path.basename(file)
            filelist[file] = {
                "filename": filename,
                "media_type": media_type,
                "is_photo": is_photo,
                "duration_seconds": row.get("duration_seconds") if "duration_seconds" in row.index else None,
                "width": row.get("width") if "width" in row.index else None,
                "height": row.get("height") if "height" in row.index else None,
            }
            message += "{filename} (file attached)\n".format(filename=filename)

        message += text
        if not message.endswith("\n"):
            message += "\n"
        messages.append(message)

    if skipped > 0:
        print(f"   ⏭️  Skipped service/invalid messages: {skipped}")

    return messages, filelist


# ─────────────────────────────────────────────
# FILE UPLOAD
# ─────────────────────────────────────────────

async def upload_file(client, peer, history_import_id, path, file, file_data):
    file_path = path / file

    if not file_path.exists():
        if "(File not included" in str(file):
            raise FileNotFoundError(
                "File was not included in the export.\n"
                "   ⚠️  You must select all file types when exporting!\n"
                "   Re-export: three dots → Export chat history → select all file types"
            )
        raise FileNotFoundError(f"File not found: {file_path}")

    file_name = file_data["filename"]
    media_type = file_data["media_type"]
    is_photo = file_data["is_photo"]

    try:
        input_file = await client.save_file(file_path)
    except Exception as e:
        raise RuntimeError(f"Error uploading file {file_name}: {e}")

    ext = pathlib.Path(file_name).suffix or ".txt"
    if ext == ".vcard":
        ext = ".vcf"

    mime_type = mimetypes.types_map.get(ext)
    if mime_type is None:
        mime_type = {".opus": "audio/opus", ".webp": "image/webp"}.get(ext, "text/plain")

    def safe_int(val):
        try:
            return int(val) if val is not None and not (isinstance(val, float) and math.isnan(val)) else None
        except Exception:
            return None

    w = safe_int(file_data.get("width"))
    h = safe_int(file_data.get("height"))
    duration = safe_int(file_data.get("duration_seconds"))

    if mime_type in ("image/jpg", "image/jpeg") and is_photo:
        media = raw_types.InputMediaUploadedPhoto(file=input_file)
    else:
        attributes = []
        if media_type == "animation":
            attributes.append(raw_types.DocumentAttributeAnimated())
        if media_type == "video_file" and duration is not None and w and h:
            attributes.append(raw_types.DocumentAttributeVideo(duration=duration, w=w, h=h, supports_streaming=False))
        if media_type == "sticker":
            attributes.append(raw_types.DocumentAttributeSticker(alt="", stickerset=raw_types.InputStickerSetEmpty()))
            if w and h:
                attributes.append(raw_types.DocumentAttributeImageSize(w=w, h=h))
        if media_type == "audio_file":
            attributes.append(raw_types.DocumentAttributeAudio(duration=duration or 0))
        if not attributes:
            attributes.append(raw_types.DocumentAttributeFilename(file_name=file_name))

        media = raw_types.InputMediaUploadedDocument(
            file=input_file, mime_type=mime_type, attributes=attributes
        )

    await client.invoke(functions.messages.UploadImportedMedia(
        peer=peer,
        import_id=history_import_id,
        file_name=file_name,
        media=media
    ))


# ─────────────────────────────────────────────
# MAIN FUNCTION
# ─────────────────────────────────────────────

async def import_history(path, peer, test_only=False, only_first_n_messages=math.inf):
    api_id, api_hash = load_config()

    print("📂 Loading result.json...")
    data = load_result_json(path)
    print(f"   ✅ Found {len(data['messages'])} messages in export")

    print("🔄 Converting to WhatsApp format...")
    messages, file_list = convert_to_whatsapp_format(data, only_first_n_messages)

    if not messages:
        print("❌ No messages left after conversion")
        print("   All messages may have been service messages or empty")
        sys.exit(1)

    print(f"   ✅ Messages: {len(messages)}, files: {len(file_list)}")

    # Check files exist upfront
    missing_files = []
    not_included = []
    for f in file_list:
        full = path / f
        if not full.exists():
            if "(File not included" in str(f):
                not_included.append(f)
            else:
                missing_files.append(str(full))

    if not_included:
        print(f"\n⚠️  {len(not_included)} file(s) were not included in the export!")
        print("   You must select ALL file types and maximum size when exporting.")
        print("   Re-export the chat with correct settings.")
        print("   Continue anyway? (y/n): ", end="")
        if input().strip().lower() != "y":
            sys.exit(0)

    if missing_files:
        print(f"\n⚠️  {len(missing_files)} file(s) are physically missing from the folder:")
        for mf in missing_files[:5]:
            print(f"   • {mf}")
        print("   Import will continue, but these files will be skipped.")

    messages_head = "".join(messages[:100])

    try:
        async with Client("tg_session", api_id=api_id, api_hash=api_hash) as client:
            me = await client.get_me()
            print(f"\n✅ Logged in as: {me.first_name} ({me.phone_number})")

            print(f"🔍 Looking up user: {peer}")
            resolved_peer = await resolve_peer_safe(client, peer)
            print(f"   ✅ User found")

            # Validate import format
            try:
                await client.invoke(functions.messages.CheckHistoryImport(import_head=messages_head))
            except Exception as e:
                print(f"❌ Telegram rejected the import file format: {e}")
                print("   The WhatsApp txt format may not be recognized — check the first lines of the conversion")
                sys.exit(1)

            # Validate peer
            try:
                await client.invoke(functions.messages.CheckHistoryImportPeer(peer=resolved_peer))
            except ChatAdminRequired:
                print("❌ Admin rights are required to import into this group")
                sys.exit(1)
            except ChatWriteForbidden:
                print("❌ You don't have write permission in this chat")
                sys.exit(1)
            except UserNotParticipant:
                print("❌ You are not a participant of this chat")
                sys.exit(1)
            except Exception as e:
                print(f"❌ This chat does not support import: {e}")
                sys.exit(1)

            # Write temp file
            try:
                ntf = tempfile.NamedTemporaryFile(
                    mode="w+t", delete=False, encoding="utf-8",
                    prefix="_chat", suffix=".txt"
                )
                ntf.writelines(messages)
                ntf.close()
            except Exception as e:
                print(f"❌ Could not create temporary file: {e}")
                sys.exit(1)

            print("\n🚀 Starting import...")
            try:
                uploaded_txt = await client.save_file(ntf.name)
                os.remove(ntf.name)
            except Exception as e:
                print(f"❌ Error uploading text file to server: {e}")
                if os.path.exists(ntf.name):
                    os.remove(ntf.name)
                sys.exit(1)

            try:
                history_import = await client.invoke(functions.messages.InitHistoryImport(
                    peer=resolved_peer,
                    file=uploaded_txt,
                    media_count=len(file_list)
                ))
            except Exception as e:
                print(f"❌ Error initializing import: {e}")
                sys.exit(1)

            # Upload files
            print(f"📤 Uploading files ({len(file_list)} total)...")
            upload_errors = 0
            pbar = tqdm(file_list)
            for f in pbar:
                file_data = file_list[f]
                pbar.set_description(f"Uploading {file_data['filename']}")
                try:
                    await upload_file(client, resolved_peer, history_import.id, path, f, file_data)
                except FloodWait as e:
                    pbar.write(f"   ⏳ Flood wait {e.value} sec...")
                    await asyncio.sleep(e.value)
                    try:
                        await upload_file(client, resolved_peer, history_import.id, path, f, file_data)
                    except Exception as e2:
                        pbar.write(f"   ⚠️  Skipping {file_data['filename']}: {e2}")
                        upload_errors += 1
                except FileNotFoundError as e:
                    pbar.write(f"   ⚠️  {e}")
                    upload_errors += 1
                except Exception as e:
                    pbar.write(f"   ⚠️  Error on {file_data['filename']}: {e}")
                    upload_errors += 1

            if upload_errors > 0:
                print(f"\n⚠️  Files skipped due to errors: {upload_errors}")

            if test_only:
                print("\n🧪 Test complete — import not committed (--test_only)")
                return

            try:
                await client.invoke(functions.messages.StartHistoryImport(
                    peer=resolved_peer,
                    import_id=history_import.id
                ))
            except Exception as e:
                print(f"❌ Error committing import: {e}")
                sys.exit(1)

            print("✅ Import complete!")

    except ApiIdInvalid:
        print("❌ Invalid api_id or api_hash in config.ini!")
        print("   Get your keys at: https://my.telegram.org/apps")
        sys.exit(1)
    except AuthKeyUnregistered:
        print("❌ Session expired or was revoked!")
        print("   Delete tg_session.session and run again")
        sys.exit(1)
    except SessionPasswordNeeded:
        print("❌ Two-factor authentication is enabled — enter your password when prompted")
        sys.exit(1)
    except UserDeactivated:
        print("❌ Account is banned or deactivated")
        sys.exit(1)
    except PeerFlood:
        print("❌ Account is temporarily restricted by Telegram due to suspicious activity")
        print("   Wait a few hours and try again")
        sys.exit(1)
    except KeyboardInterrupt:
        print("\n⛔ Interrupted by user")
        sys.exit(0)
    except Exception as e:
        print(f"❌ Unexpected error: {type(e).__name__}: {e}")
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(prog="telegram_import")
    parser.add_argument("--path", required=True, help="Path to export folder (where result.json is)")
    parser.add_argument("--peer", required=True, help="Phone number (+4915231603943) or @username of the contact")
    parser.add_argument("--test_only", action="store_true", help="Test run without committing the import")
    parser.add_argument("--limit", type=int, default=None, help="Import only the first N messages")
    args = parser.parse_args()

    asyncio.run(import_history(
        path=pathlib.Path(args.path),
        peer=args.peer,
        test_only=args.test_only,
        only_first_n_messages=args.limit if args.limit else math.inf
    ))


if __name__ == "__main__":
    main()
