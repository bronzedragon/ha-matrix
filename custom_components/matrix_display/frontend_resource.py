"""Idempotent registration through Lovelace's resource collection."""
from urllib.parse import urlsplit

RESOURCE_PATH = "/local/community/matrix-display/matrix-adaptive-preview-card.js"
RESOURCE_URL = RESOURCE_PATH + "?v=0.10.1"
MANAGED_PATHS = {RESOURCE_PATH, "/local/matrix-adaptive-preview-card.js",
                 "/hacsfiles/matrix-display/matrix-adaptive-preview-card.js"}

def managed(url):
    try:
        parts = urlsplit(url)
        return not parts.scheme and not parts.netloc and parts.path in MANAGED_PATHS
    except (ValueError, TypeError, AttributeError):
        return False

async def register_resource(resources):
    """Migrate old paths, preserve unrelated resources and avoid duplicate modules."""
    if not callable(getattr(resources, "async_create_item", None)):
        return "yaml"
    await resources.async_get_info()
    matches = [r for r in resources.async_items() if managed(r.get("url",""))]
    if not matches:
        await resources.async_create_item({"url":RESOURCE_URL,"res_type":"module"})
        return "created"
    primary = next((r for r in matches if r["url"] == RESOURCE_URL), matches[0])
    changed = False
    if primary["url"] != RESOURCE_URL or primary.get("type") != "module":
        await resources.async_update_item(primary["id"],{"url":RESOURCE_URL,"res_type":"module"})
        changed = True
    for r in matches:
        if r["id"] != primary["id"]:
            await resources.async_delete_item(r["id"])
            changed = True
    return "updated" if changed else "unchanged"
