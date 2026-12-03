from homeassistant.components.switch import SwitchEntity
from .entity import RenderEntity

async def async_setup_entry(hass, entry, async_add_entities):
    p=entry.runtime_data.playback
    entities=[RendererSwitch(entry,"renderer_enabled","Renderer enabled")]
    if p.library:
        entities.extend([PlaybackSwitch(entry,k,n) for k,n in [("auto","Automatic scheduling"),("repeat","Playlist repeat"),("shuffle","Playlist shuffle")]])
        entities.extend(CollectionSwitch(entry,"schedule_"+n.lower().replace(" ","_"),n+" scheduling",n) for n in sorted(p.library))
    from .lunar import FILTERS
    entities.append(LunarSwitch(entry,"lunar_notices","Lunar notices",None))
    entities.extend(LunarSwitch(entry,"lunar_filter_"+k,"Lunar "+k.replace("_"," "),k) for k in FILTERS)
    async_add_entities(entities)

class RendererSwitch(RenderEntity, SwitchEntity):
    @property
    def is_on(self): return self.renderer.enabled
    async def async_turn_on(self, **kwargs): await self.entry.runtime_data.playback.authorize(True)
    async def async_turn_off(self, **kwargs): await self.entry.runtime_data.playback.authorize(False)

class PlaybackSwitch(RenderEntity,SwitchEntity):
    def __init__(self,entry,key,name):
        super().__init__(entry,key,name); self.key=key
    @property
    def is_on(self): return getattr(self.entry.runtime_data.playback,self.key)
    async def set(self,value):
        p=self.entry.runtime_data.playback
        if self.key=="auto": await p.set_auto(value)
        else: setattr(p,self.key,value); p.changed()
    async def async_turn_on(self,**kwargs): await self.set(True)
    async def async_turn_off(self,**kwargs): await self.set(False)

class CollectionSwitch(RenderEntity,SwitchEntity):
    def __init__(self,entry,key,name,collection):
        super().__init__(entry,key,name); self.collection=collection
    @property
    def is_on(self): return self.collection in self.entry.runtime_data.playback.enabled
    async def set(self,value):
        p=self.entry.runtime_data.playback
        if value: p.enabled.add(self.collection)
        else: p.enabled.discard(self.collection)
        p.save(); await p.evaluate()
    async def async_turn_on(self,**kwargs): await self.set(True)
    async def async_turn_off(self,**kwargs): await self.set(False)

class LunarSwitch(RenderEntity,SwitchEntity):
    def __init__(self,entry,key,name,filter_key):
        super().__init__(entry,key,name); self.filter_key=filter_key
    @property
    def is_on(self):
        p=self.entry.runtime_data.providers
        return p.lunar_on if self.filter_key is None else self.filter_key in p.enabled
    async def set(self,value):
        p=self.entry.runtime_data.providers
        if self.filter_key is None: p.lunar_on=value
        elif value: p.enabled.add(self.filter_key)
        else: p.enabled.discard(self.filter_key)
        p.save(); p.changed()
    async def async_turn_on(self,**kwargs): await self.set(True)
    async def async_turn_off(self,**kwargs): await self.set(False)
