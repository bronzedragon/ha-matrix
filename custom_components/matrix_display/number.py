from homeassistant.components.number import NumberEntity, NumberMode
from .entity import RenderEntity, ProgramEntity

async def async_setup_entry(hass, entry, async_add_entities):
    entities=[Duration(entry,"duration","Playback duration")]
    if entry.runtime_data.playback.library:
        entities.extend(Offset(entry,key,key.replace("_"," ").capitalize()+" offset") for key in entry.runtime_data.playback.offsets)
        entities.extend(AirtimeFactor(entry,"airtime_factor_"+name.lower().replace(" ","_"),
                                      name+" airtime factor",name)
                        for name in sorted(entry.runtime_data.playback.airtime_factors))
    async_add_entities(entities)

class Duration(RenderEntity, NumberEntity):
    _attr_native_min_value = 5
    _attr_native_max_value = 900
    _attr_native_step = 1
    _attr_native_unit_of_measurement = "s"
    @property
    def native_value(self):
        return self.renderer.duration
    async def async_set_native_value(self,value):
        if not 5 <= value <= 900:
            raise ValueError("Duration out of range")
        self.renderer.duration = int(value)
        self.renderer.changed()

class Offset(RenderEntity,NumberEntity):
    _attr_native_min_value=-360
    _attr_native_max_value=360
    _attr_native_step=5
    _attr_native_unit_of_measurement="min"
    def __init__(self,entry,key,name):
        super().__init__(entry,key,name); self.key=key
    @property
    def native_value(self): return self.entry.runtime_data.playback.offsets[self.key]
    async def async_set_native_value(self,value):
        from homeassistant.exceptions import HomeAssistantError
        p=self.entry.runtime_data.playback
        updated={**p.offsets,self.key:int(value)}
        prefix=self.key.split("_")[0]
        if not -360<=value<=360 or updated[prefix+"_start"]>=updated[prefix+"_end"]:
            raise HomeAssistantError("Window start must precede end")
        p.offsets=updated; p.save(); await p.evaluate()

class AirtimeFactor(ProgramEntity,NumberEntity):
    _attr_mode=NumberMode.BOX
    _attr_native_min_value=1
    _attr_native_max_value=1000
    _attr_native_step=1
    _attr_native_unit_of_measurement="%"

    def __init__(self,entry,key,name,collection):
        super().__init__(entry,key,name); self.collection=collection

    @property
    def native_value(self):
        return self.entry.runtime_data.playback.airtime_factors[self.collection]

    async def async_set_native_value(self,value):
        from homeassistant.exceptions import HomeAssistantError
        try:
            if int(value)!=value: raise ValueError("Airtime factor must be an integer")
            await self.entry.runtime_data.playback.set_airtime_factor(self.collection,int(value))
        except (ValueError,TypeError,OverflowError) as err:
            raise HomeAssistantError(str(err)) from err
