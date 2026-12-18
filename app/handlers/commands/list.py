from telethon import events
from telethon.tl.types import Channel, User

from app.client import client
from app.services.mapping import MappingService
from app.logger import logger
from app.config import settings
from app.handlers.commands import is_authorized, send_response


@client.on(events.NewMessage(pattern=r"^.list$"))
async def list_mappings(event: events.NewMessage.Event):
    if not await is_authorized(event):
        return

    logger.info("Command | .list")

    mappings = await MappingService.get_all_mappings()

    if not mappings:
        await send_response(event, "📭 No mappings configured.")
        return

    status_msg = await send_response(event, "🔄 Loading mappings...")

    # Cache entity lookups to avoid resolving the same chat repeatedly
    entity_cache: dict[int, str] = {}

    async def get_name(chat_id: int) -> str:
        if chat_id not in entity_cache:
            try:
                entity = await client.get_entity(chat_id)

                if getattr(entity, "title", None):
                    name = entity.title
                elif getattr(entity, "username", None):
                    name = f"@{entity.username}"
                else:
                    name = str(chat_id)

                # Construct clickable link if possible
                link = None
                username = getattr(entity, "username", None)
                if username:
                    link = f"https://t.me/{username}"
                elif isinstance(entity, Channel):
                    link = f"https://t.me/c/{entity.id}/1"
                elif isinstance(entity, User):
                    link = f"tg://user?id={entity.id}"

                if link:
                    # Escape brackets in the name to prevent breaking markdown
                    safe_name = name.replace("[", "\\[").replace("]", "\\]")
                    entity_cache[chat_id] = f"[{safe_name}]({link})"
                else:
                    entity_cache[chat_id] = name

            except Exception:
                entity_cache[chat_id] = "Unknown Chat"

        return entity_cache[chat_id]

    max_length = 4000
    header = "**🔗 Configured Mappings**"
    chunks: list[str] = []
    current_parts: list[str] = [header]
    current_length = len(header)

    for i, mapping in enumerate(mappings, 1):
        source = await get_name(mapping.source_chat_id)
        destination = await get_name(mapping.destination_chat_id)

        status = "🟢" if mapping.enabled else "🔴"

        entry = (
            f"**{i}.** {status}\n"
            f"• **From:** {source} [`{mapping.source_chat_id}`]\n"
            f"• **To:** {destination} [`{mapping.destination_chat_id}`]"
        )

        # Account for the "\n\n" separator between blocks
        if current_parts and current_length + 2 + len(entry) > max_length:
            chunks.append("\n\n".join(current_parts))
            current_parts = [entry]
            current_length = len(entry)
        else:
            current_parts.append(entry)
            current_length += 2 + len(entry)

    if current_parts:
        chunks.append("\n\n".join(current_parts))

    await status_msg.edit(chunks[0])
    for chunk in chunks[1:]:
        await event.respond(chunk)