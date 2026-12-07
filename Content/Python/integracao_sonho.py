"""Connect the imported dream to Julia's existing scenes; no gameplay changes."""
from pathlib import Path
import traceback
import unreal as u
import cena_sonho_runtime as sonho
from ajustes_floresta import ForestCompanion
from menu_pausa import PauseMenu
pause_menu = PauseMenu()
forest_companion = ForestCompanion()
from ajustes_abraco import HugVisibility
hug_visibility = HugVisibility()

project=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
report=project/'Saved/Logs/CenaSonhoIntegrada.txt'
report.parent.mkdir(parents=True,exist_ok=True)
editor=u.get_editor_subsystem(u.UnrealEditorSubsystem)
ratio=u.load_asset('/Game/Sonho/Arte/QuartoGemeas_Original_Sprite').get_editor_property('pixels_per_unreal_unit')
keys={}
for name in ('W','A','S','D','Up','Down','Left','Right','Enter'):
    key=u.Key()
    key.set_editor_property('key_name',u.Name(name))
    keys[name]=key
exit_requested=False
last_companion_error=None

if globals().get('dream_integration_handle') is not None:
    u.unregister_slate_post_tick_callback(dream_integration_handle)

def dream_integration_tick(dt):
    global exit_requested,last_companion_error
    world=editor.get_game_world()
    try:
        pause_menu.tick(world)
        if world and u.GameplayStatics.is_game_paused(world):
            return
        forest_companion.tick(world,dt)
        hug_visibility.tick(world)
        last_companion_error=None
    except Exception:
        error=traceback.format_exc()
        if error != last_companion_error:
            u.log_error(error)
            last_companion_error=error
    if not world or not world.get_path_name().split('.')[0].rsplit('/',1)[-1].endswith('CenaDoSonho'):
        sonho.reset()
        exit_requested=False
        return
    controller=u.GameplayStatics.get_player_controller(world,0)
    if not controller or exit_requested:
        return
    try:
        sonho.tick(world,controller,keys,dt,ratio,report)
        if sonho.state is not None and sonho.state.finished:
            exit_requested=True
            u.GameplayStatics.open_level(world,u.Name('/Game/Floresta/Trilha'))
    except Exception:
        report.write_text(traceback.format_exc(),encoding='utf-8')
        u.log_error(traceback.format_exc())

dream_integration_handle=u.register_slate_post_tick_callback(dream_integration_tick)
from legendas_padrao import SubtitleLayout
subtitle_layout = SubtitleLayout()
last_subtitle_error = None

def subtitle_tick(dt):
    global last_subtitle_error
    try:
        subtitle_layout.tick(editor.get_game_world())
        last_subtitle_error = None
    except Exception:
        error = traceback.format_exc()
        if error != last_subtitle_error:
            u.log_error(error)
            last_subtitle_error = error

if globals().get('subtitle_handle') is not None:
    u.unregister_slate_post_tick_callback(subtitle_handle)
subtitle_handle=u.register_slate_post_tick_callback(subtitle_tick)
