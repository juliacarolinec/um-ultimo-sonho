"""Julia's opening subtitle format, shared by the imported dream and forest."""
from pathlib import Path
import json
import unreal as u

DEST = '/Game/Sonho/LegendasModeloJulia'
RESOURCES = Path(__file__).parent/'Recursos/LegendasModeloJulia'


def preparar():
    # As legendas já estão importadas como recursos nativos do projeto.
    preparar_margens()


def preparar_margens():
    entries = json.loads((RESOURCES/'manifesto.json').read_text(encoding='utf-8-sig'))
    for entry in entries:
        sprite = u.load_asset(DEST+'/'+entry['name']+'_Sprite')
        if not sprite:
            continue
        texture = sprite.get_editor_property('source_texture')
        width, height = texture.blueprint_get_size_x(), texture.blueprint_get_size_y()
        size = sprite.get_editor_property('source_dimension')
        if abs(size.x-width) < .01 and abs(size.y-height) < .01:
            continue
        geometry = sprite.get_editor_property('render_geometry')
        geometry.set_editor_property('geometry_type',u.SpritePolygonMode.SOURCE_BOUNDING_BOX)
        sprite.set_editor_properties(dict(source_uv=u.Vector2D(0,0),
            source_texture_dimension=u.Vector2D(width,height),
            source_dimension=u.Vector2D(width,height),render_geometry=geometry,
            pivot_mode=u.SpritePivotMode.CENTER_CENTER))
        u.EditorAssetLibrary.save_loaded_asset(sprite)


def dream_sprite(name,index):
    if name == 'Abertura' and index == 3:
        updated = u.load_asset(f'{DEST}/Fala_Abertura_3_ObjetivoVermelho_Sprite')
        if updated:
            return updated
    return u.load_asset(f'{DEST}/Fala_{name}_{index}_Sprite')


def forest_sprite(name):
    if name == 'Trilha_Roteiro_2':
        updated = u.load_asset(f'{DEST}/Trilha_Roteiro_2_ComLembranca_Sprite')
        if updated:
            return updated
    return u.load_asset(f'{DEST}/{name}_Sprite') or u.load_asset('/Game/Floresta/Falas/'+name)


class SubtitleLayout:
    """Use Julia's original caption framing; leave her original captions intact."""
    def __init__(self):
        self.world = None
        self.panels = []
        self.retries = 0

    def tick(self,world):
        if world != self.world:
            self.world = world
            self.panels = []
            self.retries = 3
        if not world:
            return
        if self.retries:
            self.retries -= 1
            for actor in u.GameplayStatics.get_all_actors_of_class(world,u.Actor):
                component = actor.get_component_by_class(u.PaperSpriteComponent)
                if not component or any(actor==a for a,c in self.panels):
                    continue
                sprite = component.get_editor_property('source_sprite')
                path = sprite.get_path_name() if sprite else ''
                known_panel = actor.get_actor_label() in ('SonhoBalao', 'Balão da floresta') or actor.get_class().get_name() == 'BP_BalaoDespertar_C'
                if not known_panel and DEST not in path and '/Game/CasaAtual/Dialogos/' not in path and not ('/Game/Floresta/' in path and '/Falas/' in path):
                    continue
                if '/CasaAtual/' in path and ('Abertura' in path or 'Mapa_Final_' in world.get_path_name()):
                    continue
                component.set_mobility(u.ComponentMobility.MOVABLE)
                component.set_material(0,u.load_asset('/Game/CasaAtual/Dialogos/Material_Dialogo_SemRastro'))
                component.set_sprite_color(u.LinearColor(1,1,1,1))
                self.panels.append((actor,component))
        controller = u.GameplayStatics.get_player_controller(world,0)
        camera = controller.get_view_target() if controller else None
        component = camera.get_component_by_class(u.CameraComponent) if camera else None
        if not component:
            return
        width = component.get_editor_property('ortho_width')
        view_height = width/max(.01,component.get_editor_property('aspect_ratio'))
        center = camera.get_actor_location()
        # A caixa acompanha a largura da imagem, sem ficar abaixo do cenário.
        panel_width = width * (204.3108 / 234.84)
        panel_x = center.x
        frame_bottom = center.z - view_height * 0.39
        import cena_sonho_runtime
        dream = cena_sonho_runtime.state
        if dream is not None and dream.world == world:
            from bordas_comodos import ROOM_BOUNDS
            rect = ROOM_BOUNDS.get(dream.room)
            if rect:
                image_width,image_height = cena_sonho_runtime.ROOMS[dream.room]['size']
                left,top,right,bottom = rect
                panel_width = (right-left)/dream.ratio
                panel_x = ((left+right-image_width)/2)/dream.ratio
                frame_bottom = (image_height/2-bottom)/dream.ratio
            else:
                background = dream.backgrounds[dream.room]
                origin,extent = background.get_actor_bounds(False)
                panel_width = extent.x * 2
                panel_x = origin.x
                frame_bottom = origin.z - extent.z
        elif world.get_path_name().split('.')[0].endswith(('Trilha','Ponte')):
            panel_width, panel_x, frame_bottom = 288., -18., -128.
        else:
            room = u.GameplayStatics.get_current_level_name(world, True)
            bounds = {'CenárioUm':(-144.,144.,-112.), 'Teste_Sala':(-144.,144.,-112.),
                      'Teste_Quarto':(-104.,104.,-93.), 'Teste_Cozinha':(-102.,102.,-99.),
                      'Teste_Banheiro':(-76.,119.,-145.)}.get(room)
            if bounds:
                left,right,frame_bottom=bounds
                panel_width,panel_x=right-left,(left+right)/2
        for actor,sprite_component in self.panels:
            if actor.get_editor_property('hidden'):
                continue
            sprite = sprite_component.get_editor_property('source_sprite')
            if not sprite:
                continue
            size = sprite.get_editor_property('source_dimension')
            ppu = max(.001,sprite.get_editor_property('pixels_per_unreal_unit'))
            scale = panel_width*ppu/size.x
            panel_height = size.y*scale/ppu
            z = frame_bottom + panel_height/2
            current = actor.get_actor_location()
            current_scale = actor.get_actor_scale3d()
            if abs(current_scale.x-scale)>.0001 or abs(current_scale.z-scale)>.0001:
                actor.set_actor_scale3d(u.Vector(scale,current_scale.y,scale))
            if abs(current.x-panel_x)>.001 or abs(current.z-z)>.001:
                actor.set_actor_location(u.Vector(panel_x,current.y,z),False,True)
