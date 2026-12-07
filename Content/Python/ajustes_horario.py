"""Prepare the centered clock once the editor asset registry is ready."""
from pathlib import Path
import unreal as u


def preparar():
    path = '/Game/Sonho/Arte/Horario2347_Centralizado_Sprite'
    if u.EditorAssetLibrary.does_asset_exist(path):
        return
    task = u.AssetImportTask()
    task.filename = str(Path(__file__).parent / 'Recursos' / 'Horario2347.png')
    task.destination_path = '/Game/Sonho/Arte'
    task.destination_name = 'Horario2347_Centralizado'
    task.automated = True
    task.save = True
    tools = u.AssetToolsHelpers.get_asset_tools()
    tools.import_asset_tasks([task])
    texture = u.load_asset('/Game/Sonho/Arte/Horario2347_Centralizado')
    if not texture:
        raise RuntimeError('Não foi possível importar o horário centralizado.')
    factory = u.PaperSpriteFactory()
    sprite = tools.create_asset('Horario2347_Centralizado_Sprite',
                                '/Game/Sonho/Arte', u.PaperSprite, factory)
    if not sprite:
        raise RuntimeError('Não foi possível criar o sprite do horário.')
    sprite.set_editor_properties(dict(source_texture=texture,
        source_uv=u.Vector2D(0,0), source_dimension=u.Vector2D(256,96),
        pivot_mode=u.SpritePivotMode.CENTER_CENTER, pixels_per_unreal_unit=1.0,
        default_material=u.load_asset('/Paper2D/TranslucentUnlitSpriteMaterial')))
    u.EditorAssetLibrary.save_loaded_asset(sprite)
