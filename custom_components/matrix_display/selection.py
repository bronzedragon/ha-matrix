"""Manual display selection; never alters scheduler ownership or WLED state."""
NONE = "None / Off"
ALL = "All themes"
LABELS = {"st_patrick": "St. Patrick's Day", "new_year": "New Year",
          "independence_day": "Independence Day", "memorial_day": "Memorial Day"}

def theme_for(key, display):
    if key.startswith("lunar_"):
        return "Lunar"
    category = getattr(display, "category", None)
    if category is None:
        return "Diagnostic"
    return LABELS.get(category, category.replace("_", " ").title())

def themes(displays):
    return [ALL, *sorted({theme_for(k,d) for k,d in displays.items()}, key=str.casefold)]

def options(displays, theme):
    return [NONE, *(d.name for k,d in displays.items()
                    if theme == ALL or theme_for(k,d) == theme)]

def choose_theme(renderer, theme):
    if theme not in themes(renderer.displays):
        raise ValueError("Invalid theme")
    renderer.theme = theme
    if renderer.display is not None and renderer.displays[renderer.display].name not in options(renderer.displays, theme):
        renderer.display = None
    renderer.changed()

def choose_display(renderer, name):
    if name not in options(renderer.displays, renderer.theme):
        raise ValueError("Display unavailable in selected theme")
    renderer.display = None if name == NONE else next(k for k,d in renderer.displays.items() if d.name == name)
    renderer.changed()
