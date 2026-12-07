from pathlib import Path
import unreal as u

ROOT = Path(__file__).resolve().parent
DEST = "/Game/Personagem"
TAG = "VisualPersonagem"
MARKER = ROOT / "personagem_instalado.txt"
ROOMS = ("CenárioUm", "Teste_Cozinha", "Teste_Quarto", "Teste_Banheiro")

def frame_path(row, column):
    return f"{DEST}/Quadro_{row}_{column}"

def install_character():
    if MARKER.exists() and u.EditorAssetLibrary.does_asset_exist(frame_path(3,3)):
        return

    assets = u.EditorAssetLibrary
    levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
    editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    previous = editor.get_editor_world().get_path_name().split(".")[0]
    texture_path = DEST + "/Personagem_Folha"
    texture = u.load_asset(texture_path) if assets.does_asset_exist(texture_path) else None
    if texture is None:
        task = u.AssetImportTask()
        task.filename = str(ROOT / "Personagem_Folha.png")
        task.destination_path = DEST
        task.destination_name = "Personagem_Folha"
        task.automated = True
        u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
        texture = task.get_objects()[0]
    texture.set_editor_property("filter", u.TextureFilter.TF_NEAREST)
    texture.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    texture.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_EDITOR_ICON)
    assets.save_loaded_asset(texture)

    template = u.load_asset("/Game/CasaAtual/Cozinha_Pixel_Sprite")
    for row in range(4):
        for column in range(4):
            path = frame_path(row,column)
            sprite = u.load_asset(path) if assets.does_asset_exist(path) else assets.duplicate_loaded_asset(template,path)
            sprite.set_editor_property("source_texture",texture)
            sprite.set_editor_property("source_uv",u.Vector2D(column*20,row*20))
            sprite.set_editor_property("source_dimension",u.Vector2D(20,20))
            assets.save_loaded_asset(sprite)
    idle = u.load_asset(frame_path(0,0))
    ratio = idle.get_editor_property("pixels_per_unreal_unit")

    def install_in_room():
        room_actors = actors.get_all_level_actors()
        player = next(a for a in room_actors if a.actor_has_tag("TesteCozinhaPersonagem"))
        visual = next((a for a in room_actors if a.actor_has_tag(TAG)),None)
        if visual is None:
            loc = player.get_actor_location()
            visual = actors.spawn_actor_from_class(u.PaperSpriteActor,
                u.Vector(loc.x,loc.y+14,loc.z+5/ratio),u.Rotator())
            visual.set_actor_label("Sprite da personagem")
            visual.set_editor_property("tags",[TAG])
            visual.set_actor_enable_collision(False)
        component = visual.get_component_by_class(u.PaperSpriteComponent)
        component.set_mobility(u.ComponentMobility.MOVABLE)
        component.set_sprite(idle)
        if not levels.save_current_level():
            raise RuntimeError("Falha ao salvar o sprite no mapa")

    for name in ROOMS:
        path = "/Game/CasaAtual/" + name
        current = editor.get_editor_world().get_path_name().split(".")[0]
        if current != path and not levels.load_level(path):
            raise RuntimeError(f"Não foi possível abrir {path}")
        install_in_room()
    if previous.startswith("/Game/") and previous != "/Game/CasaAtual/" + ROOMS[-1]:
        levels.load_level(previous)
    MARKER.write_text("Sprites instalados nos quatro cômodos.", encoding="utf-8")
