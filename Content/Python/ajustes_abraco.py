"""Rebuild the hug from its original frames and preserve Julia's cue."""
from pathlib import Path
import re
import shutil
import unreal as u

DEST = '/Game/Sonho/CorrecoesAbraco'
FIXED = DEST+'/FB_AbracoVisivel_V1'


def preparar():
    project = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
    marker = project/'Saved/AbracoReparado_V1.txt'
    if marker.exists() and u.EditorAssetLibrary.does_asset_exist(FIXED):
        return
    tools = u.AssetToolsHelpers.get_asset_tools()
    material = u.load_asset('/Paper2D/TranslucentUnlitSpriteMaterial')
    sprites = []
    for i in range(8):
        texture = u.load_asset(f'/Game/Floresta/Despedida/Abraco/T_Abraco_{i}')
        if not texture:
            raise RuntimeError('Textura do abraço ausente: '+str(i))
        path = DEST+f'/SPR_AbracoVisivel_{i}'
        sprite = u.load_asset(path) if u.EditorAssetLibrary.does_asset_exist(path) else tools.create_asset(
            f'SPR_AbracoVisivel_{i}',DEST,u.PaperSprite,u.PaperSpriteFactory())
        if not sprite:
            raise RuntimeError('Não foi possível reconstruir o quadro '+str(i))
        geometry = sprite.get_editor_property('render_geometry')
        geometry.set_editor_property('geometry_type',u.SpritePolygonMode.SOURCE_BOUNDING_BOX)
        sprite.set_editor_properties(dict(source_texture=texture,
            source_texture_dimension=u.Vector2D(40,20), source_uv=u.Vector2D(0,0),
            source_dimension=u.Vector2D(40,20), pixels_per_unreal_unit=1.0,
            pivot_mode=u.SpritePivotMode.CENTER_CENTER,
            render_geometry=geometry, default_material=material))
        if not u.EditorAssetLibrary.save_loaded_asset(sprite):
            raise RuntimeError('Falha ao salvar o quadro '+str(i))
        sprites.append(sprite)
    source = u.load_asset('/Game/Floresta/Despedida/Abraco/FB_Despedida_Abraco')
    flipbook = u.load_asset(FIXED) if u.EditorAssetLibrary.does_asset_exist(FIXED) else u.EditorAssetLibrary.duplicate_loaded_asset(source,FIXED)
    frames = list(flipbook.get_editor_property('key_frames'))
    if len(frames) != len(sprites):
        raise RuntimeError('Quantidade inesperada de quadros no abraço.')
    for frame,sprite in zip(frames,sprites):
        frame.set_editor_property('sprite',sprite)
    flipbook.set_editor_property('key_frames',frames)
    flipbook.set_editor_property('default_material',material)
    if not u.EditorAssetLibrary.save_loaded_asset(flipbook):
        raise RuntimeError('Falha ao salvar a animação do abraço.')
    editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
    if editor.get_game_world():
        raise RuntimeError('Pare o Play antes de reparar o abraço.')
    levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
    previous = editor.get_editor_world().get_path_name().split('.')[0]
    backup = project/'Saved/BackupAbraco/Despedida_antes_correcao.umap'
    backup.parent.mkdir(parents=True,exist_ok=True)
    if not backup.exists():
        shutil.copy2(project/'Content/Floresta/Despedida.umap',backup)
    if previous != '/Game/Floresta/Despedida' and not levels.load_level('/Game/Floresta/Despedida'):
        raise RuntimeError('Não foi possível abrir a despedida.')
    try:
        world = editor.get_editor_world()
        actors = u.GameplayStatics.get_all_actors_with_tag(world,'AnimacaoAbraco')
        if len(actors)!=1:
            raise RuntimeError('Ator do abraço não encontrado de forma única.')
        actor = actors[0]
        component = actor.get_component_by_class(u.PaperFlipbookComponent)
        component.set_flipbook(flipbook)
        component.set_material(0,material)
        component.set_sprite_color(u.LinearColor(1,1,1,1))
        component.set_visibility(True,True)
        component.set_hidden_in_game(False,True)
        actor.set_actor_enable_collision(False)
        # The original blueprint still decides WHEN to unhide the actor.
        if not levels.save_current_level():
            raise RuntimeError('Falha ao salvar a correção do abraço no mapa.')
        marker.write_text('8 quadros reconstruídos em 40x20; animação ligada ao ator AnimacaoAbraco.',encoding='utf-8')
        u.log('Abraço: quadros reconstruídos e animação reparada no mapa Despedida.')
    finally:
        if previous != '/Game/Floresta/Despedida':
            levels.load_level(previous)


class HugVisibility:
    def __init__(self):
        self.world = None
        self.actor = None
        self.started = False

    def tick(self,world):
        name = world.get_path_name().split('.')[0].rsplit('/',1)[-1] if world else ''
        if re.sub(r'^UEDPIE_\d+_','',name) != 'Despedida':
            self.world = None
            self.actor = None
            self.started = False
            return
        if self.world != world:
            self.world = world
            self.started = False
            actors = u.GameplayStatics.get_all_actors_with_tag(world,'AnimacaoAbraco')
            self.actor = actors[0] if actors else None
        if self.actor and not self.actor.get_editor_property('hidden') and not self.started:
            component = self.actor.get_component_by_class(u.PaperFlipbookComponent)
            component.set_visibility(True,True)
            component.set_hidden_in_game(False,True)
            component.set_sprite_color(u.LinearColor(1,1,1,1))
            component.set_component_tick_enabled(True)
            component.set_looping(False)
            component.play_from_start()
            self.started = True
