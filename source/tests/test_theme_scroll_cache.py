"""Switching the desktop palette must not reuse page pixels captured under the old palette."""
from crownwatch_ui.appearance import DARK, LIGHT, SYSTEM
from crownwatch_ui.scroll_cache import _bgra_pixel


def test_theme_switch_discards_scroll_material_for_both_palettes(production_hud):
    app, ui = production_hud
    root, appearance = app.root, ui.appearance
    root.deiconify()
    ui.switch_tab('general')
    root.update()
    # Start in the reported state: following a dark system theme.
    appearance._detect_system_theme = lambda: DARK
    appearance.ordinary.set(SYSTEM)
    appearance.apply_saved()
    assert appearance.mode == DARK
    cache = ui.scroll_cache
    assert cache.prime()
    original = cache.texture
    dark_background = tuple(cache.background)
    assert dark_background == _bgra_pixel(root, ui.page.strip)
    assert ui.scroll_motion.texture is original
    # Make the transition observations synchronous; the normal daemon would
    # otherwise race these assertions by rebuilding the cache between them.
    if cache.after_job is not None:
        root.after_cancel(cache.after_job)
        cache.after_job = None
    schedule = cache._schedule_tick
    cache._schedule_tick = lambda: None
    try:
        appearance.ordinary.set(LIGHT)
        appearance.set_ordinary()
        assert appearance.mode == LIGHT
        assert not cache.ready and cache.texture is None and not cache.history
        assert ui.scroll_motion.texture is None
        # A fresh owned texture must be captured from the recoloured widgets,
        # rather than archiving/reusing the previous theme's stored blocks.
        assert cache.prime()
        light_texture = cache.texture
        light_background = tuple(cache.background)
        assert light_texture is not original
        assert light_background == _bgra_pixel(root, ui.page.strip)
        assert light_background != dark_background
        assert bytes(light_texture.pixels) != bytes(original.pixels)
        assert ui.scroll_motion.texture is light_texture and cache.ready

        appearance.ordinary.set(DARK)
        appearance.set_ordinary()
        assert appearance.mode == DARK
        assert not cache.ready and cache.texture is None and not cache.history
        assert ui.scroll_motion.texture is None
        assert cache.prime()
        assert cache.texture is not light_texture
        assert tuple(cache.background) == dark_background
        assert bytes(cache.texture.pixels) != bytes(light_texture.pixels)
        assert ui.scroll_motion.texture is cache.texture and cache.ready

        # The same invalidation is needed when "follow system" changes by
        # polling rather than by a direct click.
        appearance.ordinary.set(SYSTEM)
        appearance.set_ordinary()
        assert appearance.mode == DARK and cache.ready
        appearance._detect_system_theme = lambda: LIGHT
        appearance._poll_system()
        assert appearance.mode == LIGHT
        assert not cache.ready and cache.texture is None and not cache.history
        assert ui.scroll_motion.texture is None
    finally:
        cache._schedule_tick = schedule
