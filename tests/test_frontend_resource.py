import importlib.util
from pathlib import Path
import unittest

spec=importlib.util.spec_from_file_location("frontend_resource",Path(__file__).resolve().parents[1]/"custom_components/matrix_display/frontend_resource.py")
m=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

class Collection:
    def __init__(self,items=()):
        self.items=list(items)
        self.loaded=False
    async def async_get_info(self):
        self.loaded=True
    def async_items(self):
        assert self.loaded
        return self.items
    async def async_create_item(self,data):
        self.items.append({"id":"new","url":data["url"],"type":data["res_type"]})
    async def async_update_item(self,id,data):
        item=next(i for i in self.items if i["id"]==id)
        item.update(url=data["url"],type=data["res_type"])
    async def async_delete_item(self,id):
        self.items=[i for i in self.items if i["id"]!=id]

class ResourceTests(unittest.IsolatedAsyncioTestCase):
    async def test_create_and_idempotent(self):
        c=Collection()
        self.assertEqual(await m.register_resource(c),"created")
        self.assertEqual(await m.register_resource(c),"unchanged")
        self.assertEqual(len(c.items),1)
        self.assertEqual(c.items[0]["url"],m.RESOURCE_URL)
    async def test_migrate_and_deduplicate(self):
        c=Collection([{"id":"old","url":"/local/matrix-adaptive-preview-card.js?v=0.8.0","type":"module"},{"id":"dup","url":m.RESOURCE_PATH+"?v=0.8.1","type":"module"},{"id":"other","url":"/local/other.js","type":"module"},{"id":"remote","url":"https://example.com"+m.RESOURCE_PATH,"type":"module"}])
        self.assertEqual(await m.register_resource(c),"updated")
        self.assertEqual(len(c.items),3)
        self.assertEqual(c.items[0]["url"],m.RESOURCE_URL)
        self.assertEqual({i["id"] for i in c.items},{"old","other","remote"})
    async def test_yaml(self):
        self.assertEqual(await m.register_resource(object()),"yaml")
