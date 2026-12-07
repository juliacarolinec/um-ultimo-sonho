"""Temporary visual review in PIE only; never saves a level or gameplay state."""
import unreal as u
import time
import gc
import types
import importlib
import bordas_comodos
importlib.reload(bordas_comodos)
import cena_sonho_runtime as dream_runtime

for previous in gc.get_objects():
    if isinstance(previous,types.FunctionType) and previous.__name__ == '_review_tick':
        handle = previous.__globals__.get('_review_handle')
        if handle is not None:
            u.unregister_slate_post_tick_callback(handle)

u.get_editor_subsystem(u.LevelEditorSubsystem).load_level('/Game/Sonho/CenaDoSonho')
_review_start = None
_review_stage = -1
_review_editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)

def _review_tick(dt):
    global _review_start, _review_stage
    world = _review_editor.get_game_world()
    state = dream_runtime.state
    if not world or state is None:
        return
    if _review_start is None:
        _review_start = time.monotonic()
    stage = min(2, int((time.monotonic()-_review_start)/16))
    if stage == _review_stage:
        return
    _review_stage = stage
    state.dialogue = None
    room,x,y,line = [('QuartoGemeas',125,165,'Camas'),
                     ('QuartoGemeas',125,165,'EstanteQuarto'),
                     ('Sala',180,145,'Relogio')][stage]
    state.enter_room(room,x,y)
    state.speak(line)
    if stage == 2:
        u.unregister_slate_post_tick_callback(_review_handle)

_review_handle = u.register_slate_post_tick_callback(_review_tick)
