"""Forest trail material and companion during Julia's forest exploration."""
import re
import math
import unreal as u
from legendas_padrao import forest_sprite

TRAIL = ((0.0,.50),(.45,.50),(.59,.52),(.70,.48),(.81,.44),(.92,.47),(1.0,.50))

def trail_center(y):
    y = max(0.0,min(1.0,y))
    for (ya,xa),(yb,xb) in zip(TRAIL,TRAIL[1:]):
        if y <= yb:
            t = (y-ya)/(yb-ya)
            return xa+(xb-xa)*t
    return TRAIL[-1][1]


def mover_na_trilha(x, z, dx, dz, dt, bounds, limite_z=None):
    magnitude = math.hypot(dx, dz)
    if not magnitude:
        return x, z
    step = 36 * min(max(dt, 0.0), 0.05) / magnitude
    new_z = z + dz * step
    lateral = dx * step
    if bounds is None:
        return x + lateral, min(new_z, limite_z) if limite_z is not None else new_z
    ox, oz, ex, ez = bounds
    top = min(oz + ez - 10, limite_z) if limite_z is not None else oz + ez - 10
    new_z = max(oz - ez + 10, min(top, new_z))
    before = ox + (2 * trail_center((oz + ez - z) / (2 * ez)) - 1) * ex
    after = ox + (2 * trail_center((oz + ez - new_z) / (2 * ez)) - 1) * ex
    half = ex * 18.0 / 288.0
    offset = x - before
    goal = max(-half, min(half, offset + lateral))
    correction = max(-abs(step), min(abs(step), goal - offset))
    return after + offset + correction, new_z


def preparar_personagens():
    """Place persistent characters using the supported editor spawning API."""
    from pathlib import Path
    import shutil
    project = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
    map_file = project/'Content/Floresta/Trilha.umap'
    tags = ('SonhoFloresta_LiviaCrianca','SonhoFloresta_Helena')
    if map_file.exists() and all(tag.encode() in map_file.read_bytes() for tag in tags):
        return
    editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
    if editor.get_game_world():
        raise RuntimeError('Pare o Play antes de preparar os personagens da trilha.')
    levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    previous = editor.get_editor_world().get_path_name().split('.')[0]
    backup = project/'Saved/BackupFloresta/Trilha_antes_personagens.umap'
    backup.parent.mkdir(parents=True,exist_ok=True)
    if not backup.exists():
        shutil.copy2(map_file,backup)
    if previous != '/Game/Floresta/Trilha' and not levels.load_level('/Game/Floresta/Trilha'):
        raise RuntimeError('Não foi possível abrir a segunda parte da floresta.')
    try:
        world = editor.get_editor_world()
        visuals = u.GameplayStatics.get_all_actors_of_class(world,u.PaperFlipbookActor)
        if not visuals:
            raise RuntimeError('Animação da Lívia não encontrada na trilha.')
        original = visuals[0]
        loc = original.get_actor_location()
        material = u.load_asset('/Paper2D/TranslucentUnlitSpriteMaterial')
        for tag, sprite_path, ahead in (
            (tags[0],'/Game/Sonho/Personagens/LiviaCrianca_Costas_0',0),
            (tags[1],'/Game/Sonho/Personagens/Helena_Costas_0_Nitida',18)):
            existing = u.GameplayStatics.get_all_actors_with_tag(world,tag)
            actor = existing[0] if existing else actors.spawn_actor_from_class(
                u.PaperSpriteActor,u.Vector(loc.x,loc.y+2,loc.z+ahead),original.get_actor_rotation())
            if not actor:
                raise RuntimeError('Não foi possível criar '+tag)
            actor.set_editor_property('tags',[u.Name(tag)])
            actor.set_actor_label(tag)
            actor.set_actor_scale3d(u.Vector(1,1,1))
            actor.set_actor_enable_collision(False)
            actor.set_actor_hidden_in_game(False)
            component = actor.get_component_by_class(u.PaperSpriteComponent)
            component.set_mobility(u.ComponentMobility.MOVABLE)
            component.set_sprite(u.load_asset(sprite_path))
            component.set_material(0,material)
        original.get_component_by_class(u.PaperFlipbookComponent).set_visibility(False,True)
        if not levels.save_current_level():
            raise RuntimeError('Não foi possível salvar os personagens na trilha.')
        u.log('Floresta: Lívia criança e Helena gravadas no mapa Trilha.')
    finally:
        if previous != '/Game/Floresta/Trilha':
            levels.load_level(previous)


def preparar():
    path = '/Game/Sonho/Arte/M_FlorestaCaminhoNatural_V3'
    if u.EditorAssetLibrary.does_asset_exist(path):
        return
    tools = u.AssetToolsHelpers.get_asset_tools()
    mat = tools.create_asset('M_FlorestaCaminhoNatural_V3', '/Game/Sonho/Arte',
                             u.Material, u.MaterialFactoryNew())
    mat.set_editor_properties(dict(shading_model=u.MaterialShadingModel.MSM_UNLIT,
                                    blend_mode=u.BlendMode.BLEND_OPAQUE, two_sided=True))
    tex = u.MaterialEditingLibrary.create_material_expression(mat, u.MaterialExpressionTextureObjectParameter)
    tex.set_editor_properties(dict(parameter_name='Forest',
                                   texture=u.load_asset('/Game/ReferenciaFloresta/T_SPR_Trilha')))
    uv = u.MaterialEditingLibrary.create_material_expression(mat, u.MaterialExpressionTextureCoordinate)
    shader = u.MaterialEditingLibrary.create_material_expression(mat, u.MaterialExpressionCustom)
    inputs = []
    for name in ('Forest', 'UV'):
        item = u.CustomInput()
        item.set_editor_property('input_name', name)
        inputs.append(item)
    shader.set_editor_properties(dict(output_type=u.CustomMaterialOutputType.CMOT_FLOAT3,
        inputs=inputs, code='''
float2 pixel = floor(UV * float2(288.0,256.0));
float2 snapped = (pixel+0.5)/float2(288.0,256.0);
float2 uv = float2(1.0-snapped.x,snapped.y);
float3 ground = Texture2DSample(Forest,ForestSampler,saturate(uv)).rgb;
// Keep the reference trail's bends. Repair only its interrupted middle section.
float t = saturate((snapped.y-0.45)/0.18);
float center = lerp(0.5,0.478,smoothstep(0.0,1.0,t));
float band = smoothstep(0.43,0.48,snapped.y)*(1.0-smoothstep(0.59,0.65,snapped.y));
float edgeNoise = (frac(sin(floor(pixel.y/2.0)*12.9898)*43758.5453)-0.5)*0.008;
float path = band*(1.0-step(0.038+edgeNoise,abs(snapped.x-center)));
// Sample a continuous patch, avoiding repeated tiles and horizontal seams.
float2 trailUV = float2(0.5+(snapped.x-center)*0.80,0.16+0.18*t);
float3 trail = Texture2DSample(Forest,ForestSampler,trailUV).rgb;
float existingRoad = saturate((ground.r-ground.g)*20.0);
return lerp(ground,trail,path*(1.0-existingRoad));
'''))
    assert u.MaterialEditingLibrary.connect_material_expressions(tex, '', shader, 'Forest')
    assert u.MaterialEditingLibrary.connect_material_expressions(uv, '', shader, 'UV')
    assert u.MaterialEditingLibrary.connect_material_property(shader, '', u.MaterialProperty.MP_EMISSIVE_COLOR)
    u.MaterialEditingLibrary.recompile_material(mat)
    u.EditorAssetLibrary.save_loaded_asset(mat)


class ForestCompanion:
    def __init__(self):
        self.world = None
        self.actor = None
        self.child_actor = None
        self.previous = None
        self.elapsed = 0.0
        self.heading = (0.0, 1.0)
        self.arrival_time = 0.0
        self.player = None
        self.cameras = []
        self.setup_remaining = 0.0
        self.control = None
        self.trail_bounds = None
        self.helena_time = 0.0
        self.intro_complete = False
        self.intro_started = False
        self.intro_dialogue_started = False
        self.dialogue_finished = False
        self.memory_started = False
        self.memory_page = -1
        self.transition_requested = False
        self.enter_was_down = True
        self.movement_script = None
        self.dialogue_script = None
        self.initial_line_swapped = False
        self.paused_scripts = []
        self.intro_dialogues = []
        # Load once during editor initialization, before entering the forest.
        self.frames = {direction: [u.load_asset(
            f'/Game/Sonho/Personagens/Helena_{direction}_{i}_Nitida') for i in range(4)]
            for direction in ('Frente','Costas','Esquerda','Direita')}
        self.sprite_material = u.load_asset('/Paper2D/TranslucentUnlitSpriteMaterial')
        self.child_frames = {direction: [u.load_asset(
            f'/Game/Sonho/Personagens/LiviaCrianca_{direction}_{i}') for i in range(4)]
            for direction in ('Frente','Costas','Esquerda','Direita')}
        self.dialogue_pages = {i:forest_sprite(f'Trilha_Roteiro_{i}')
                               for i in range(4)}
        self.search_page = forest_sprite('Trilha_Inicio_0')
        self.grass_steps = [u.load_asset(f'/Game/Floresta/Sons/passo_grama_{i}') for i in (1, 2)]
        self.step_index = 0
        self.step_distance = 10.0
        self.bridge_previous = None

    def play_grass_steps(self, distance):
        if distance <= 0.001:
            self.step_distance = 10.0
            return
        self.step_distance += distance
        if self.step_distance >= 10.0:
            sound = self.grass_steps[self.step_index]
            if sound:
                u.GameplayStatics.play_sound2d(self.world, sound, volume_multiplier=0.5)
            self.step_index = 1 - self.step_index
            self.step_distance %= 10.0


    def tick(self, world, dt):
        package = world.get_path_name().split('.')[0] if world else ''
        if re.sub(r'^UEDPIE_\d+_', '', package.rsplit('/', 1)[-1]) not in ('Trilha', 'Ponte'):
            self.world = None
            self.actor = None
            self.child_actor = None
            self.previous = None
            self.heading = (0.0, 1.0)
            self.arrival_time = 0.0
            self.player = None
            return
        if world != self.world:
            self.world = world
            self.step_distance = 10.0
            self.bridge_previous = None
            self.actor = None
            self.child_actor = None
            self.previous = None
            self.player = None
            self.control = None
            self.trail_bounds = None
            self.helena_time = 0.0
            self.intro_complete = False
            self.intro_started = False
            self.intro_dialogue_started = False
            self.dialogue_finished = False
            self.memory_started = False
            self.memory_page = -1
            self.transition_requested = False
            self.enter_was_down = True
            self.movement_script = None
            self.dialogue_script = None
            self.initial_line_swapped = False
            self.paused_scripts = []
            self.intro_dialogues = []
            self.setup_remaining = 0.0
            self.cameras = list(u.GameplayStatics.get_all_actors_of_class(world,u.CameraActor))
            self.last_game_time = u.GameplayStatics.get_time_seconds(world)
            for camera in self.cameras:
                camera.get_editor_property('camera_component').set_editor_properties(dict(
                    aspect_ratio=1.0, constrain_aspect_ratio=True,
                    override_aspect_ratio_axis_constraint=True,
                    aspect_ratio_axis_constraint=u.AspectRatioAxisConstraint.ASPECT_RATIO_MAINTAIN_XFOV))
        game_time = u.GameplayStatics.get_time_seconds(world)
        dt = min(0.05,max(0.0,game_time-self.last_game_time))
        self.last_game_time = game_time
        # O volume do ambiente é controlado no Blueprint, sem alterar o arquivo de som.
        # The bridge keeps its native movement and dialogue.
        if re.sub(r'^UEDPIE_\d+_', '', package.rsplit('/', 1)[-1]) == 'Ponte':
            if self.player is None:
                players = u.GameplayStatics.get_all_actors_with_tag(world, 'VisualPersonagem')
                self.player = players[0] if players else None
            if self.player:
                here = self.player.get_actor_location()
                previous = self.bridge_previous
                self.bridge_previous = here
                distance = math.hypot(here.x - previous.x, here.z - previous.z) if previous else 0.0
                self.play_grass_steps(distance if distance <= 12 else 0.0)
            return
        if self.player is None:
            self.setup_remaining -= max(dt,0)
            if self.setup_remaining > 0:
                return
            self.setup_remaining = 0.25
            players = list(u.GameplayStatics.get_all_actors_with_tag(world, 'VisualPersonagem'))
            if not players:
                players = list(u.GameplayStatics.get_all_actors_of_class(world,u.PaperFlipbookActor))
            if not players:
                return
            self.player = players[0]
            # The positional mesh remains available for movement and collision,
            # but only the Paper2D character should be rendered.
            proxies = list(u.GameplayStatics.get_all_actors_with_tag(world,'Personagem'))
            proxies.extend(u.GameplayStatics.get_all_actors_of_class(world,u.DefaultPawn))
            for proxy in u.GameplayStatics.get_all_actors_of_class(world,u.StaticMeshActor):
                if proxy.get_actor_label().casefold().startswith('personagem'):
                    self.control = proxy
                    proxies.append(proxy)
            for proxy in proxies:
                for mesh in proxy.get_components_by_class(u.StaticMeshComponent):
                    mesh.set_visibility(False,True)
                    mesh.set_hidden_in_game(True,True)
            for background in u.GameplayStatics.get_all_actors_of_class(world,u.PaperSpriteActor):
                sprite = background.get_component_by_class(u.PaperSpriteComponent).get_editor_property('source_sprite')
                if sprite and sprite.get_name() == 'SPR_Trilha':
                    origin,extent = background.get_actor_bounds(False)
                    if extent.x < 32 or extent.z < 32:
                        # Render bounds can still be empty on the first frame.
                        size = sprite.get_editor_property('source_dimension')
                        ppu = max(0.001,sprite.get_editor_property('pixels_per_unreal_unit'))
                        scale = background.get_actor_scale3d()
                        origin = background.get_actor_location()
                        extent = u.Vector(size.x*abs(scale.x)/(2*ppu),0,
                                          size.y*abs(scale.z)/(2*ppu))
                    if extent.x>=32 and extent.z>=32:
                        self.trail_bounds = (origin,extent)
                    break
        player = self.player
        raw_location = player.get_actor_location()
        saved_position = getattr(self,'position',None) if self.intro_started else None
        loc = u.Vector(saved_position.x,saved_position.y,saved_position.z) if saved_position else raw_location
        if not self.intro_started:
            self.intro_location = u.Vector(loc.x,loc.y,loc.z)
            self.control_start = self.control.get_actor_location() if self.control else None
            self.controller = u.GameplayStatics.get_player_controller(world,0)
            self.input_keys = {}
            for name in ('Enter','W','A','S','D','Up','Down','Left','Right'):
                key = u.Key()
                key.set_editor_property('key_name',u.Name(name))
                self.input_keys[name] = key
            for class_path in ('/Game/Floresta/BP_Trilha.BP_Trilha_C',
                               '/Game/Floresta/BP_FalasDaTrilha.BP_FalasDaTrilha_C'):
                actor_class = u.load_class(None,class_path)
                if actor_class:
                    for script in u.GameplayStatics.get_all_actors_of_class(world,actor_class):
                        if 'BP_FalasDaTrilha' in class_path:
                            self.dialogue_script = script
                        else:
                            self.movement_script = script
                        self.paused_scripts.append((script,script.is_actor_tick_enabled()))
                        script.set_actor_tick_enabled(False)
            dialogue_class = u.load_class(None,'/Game/CasaNova/Dialogos/BP_BalaoDespertar.BP_BalaoDespertar_C')
            if dialogue_class:
                self.intro_dialogues = list(u.GameplayStatics.get_all_actors_of_class(world,dialogue_class))
            self.intro_started = True
            self.position = u.Vector(loc.x,loc.y,loc.z)
        enter_down = bool(self.controller and (
            self.controller.is_input_key_down(self.input_keys['Enter']) or
            self.controller.was_input_key_just_pressed(self.input_keys['Enter'])))
        enter_pressed = enter_down and not self.enter_was_down
        self.enter_was_down = enter_down
        if self.intro_complete and self.intro_dialogue_started and not self.dialogue_finished:
            # One owner for the opening: native ticks stay paused so they cannot
            # replace the automatic line or keep the movement actor locked.
            if enter_pressed:
                self.dialogue_finished = True
                for dialogue in self.intro_dialogues:
                    dialogue.set_actor_hidden_in_game(True)
        middle_z = self.trail_bounds[0].z if self.trail_bounds else self.intro_location.z+110
        move_x = move_z = 0
        if self.dialogue_finished and self.controller:
            if self.memory_page >= 0:
                if enter_pressed:
                    self.memory_page += 1
                    if self.memory_page > 3:
                        self.memory_page = -1
                        for dialogue in self.intro_dialogues:
                            dialogue.set_actor_hidden_in_game(True)
                    else:
                        self.show_memory_page()
            else:
                down = lambda *names: any(self.controller.is_input_key_down(self.input_keys[n]) for n in names)
                move_x = int(down('D','Right')) - int(down('A','Left'))
                move_z = int(down('W','Up')) - int(down('S','Down'))
                bounds = None
                if self.trail_bounds:
                    origin, extent = self.trail_bounds
                    bounds = origin.x, origin.z, extent.x, extent.z
                limit = None if self.memory_started else middle_z
                nx, nz = mover_na_trilha(loc.x, loc.z, move_x, move_z, dt, bounds, limit)
                loc = u.Vector(nx, loc.y, nz)
                if not self.memory_started and loc.z >= middle_z:
                    self.memory_started = True
                    self.memory_page = 1
                    self.show_memory_page()
                if self.trail_bounds and self.memory_started and self.memory_page < 0:
                    if loc.z >= origin.z + extent.z - 10 and not self.transition_requested:
                        self.transition_requested = True
                        u.GameplayStatics.open_level(world, u.Name('/Game/Floresta/Ponte'))
        if not self.intro_complete or not self.dialogue_finished:
            loc = u.Vector(self.intro_location.x,self.intro_location.y,self.intro_location.z)
            player.set_actor_location(loc,False,True)
            if self.control and self.control_start:
                self.control.set_actor_location(self.control_start,False,True)
            if not self.intro_dialogue_started:
                for dialogue in self.intro_dialogues:
                    dialogue.set_actor_hidden_in_game(True)
        if self.dialogue_finished:
            player.set_actor_location(loc,False,True)
            if self.control and self.control_start:
                self.control.set_actor_location(u.Vector(loc.x,self.control_start.y,
                    self.control_start.z+loc.z-self.intro_location.z),False,True)
        self.position = u.Vector(loc.x,loc.y,loc.z)
        if not self.child_actor:
            children = u.GameplayStatics.get_all_actors_with_tag(world,'SonhoFloresta_LiviaCrianca')
            if not children:
                raise RuntimeError('Lívia criança ainda não foi preparada no mapa Trilha.')
            self.child_actor = children[0]
            self.child_actor.set_actor_enable_collision(False)
            self.child_actor.set_actor_rotation(player.get_actor_rotation(),False)
            self.child_actor.set_actor_scale3d(u.Vector(1,1,1))
            self.child_component = self.child_actor.get_component_by_class(u.PaperSpriteComponent)
            self.child_component.set_material(0,self.sprite_material)
            self.last_child_frame = None
            # Preserve Julia's animated actor for movement/blueprint logic.
            # Only replace its rendering with the same child sprites as part one.
            original = player.get_component_by_class(u.PaperFlipbookComponent)
            self.original_component = original
            if original:
                original.set_visibility(False,True)
                original.set_hidden_in_game(True,True)
        if self.original_component:
            self.original_component.set_visibility(False,True)
            self.original_component.set_hidden_in_game(True,True)
        if not self.actor:
            sisters = u.GameplayStatics.get_all_actors_with_tag(world,'SonhoFloresta_Helena')
            if not sisters:
                raise RuntimeError('Helena ainda não foi preparada no mapa Trilha.')
            self.actor = sisters[0]
            self.actor.set_actor_enable_collision(False)
            self.actor.set_actor_rotation(player.get_actor_rotation(), False)
            self.actor.set_actor_scale3d(u.Vector(1,1,1))
            self.component = self.actor.get_component_by_class(u.PaperSpriteComponent)
            self.component.set_visibility(True,True)
            self.component.set_hidden_in_game(False,True)
            self.component.set_material(0,self.sprite_material)
            self.last_frame = None
            self.direction = 'Costas'
            self.helena_position = u.Vector(loc.x,loc.y+1,loc.z+18)
            self.helena_start_z = self.helena_position.z
        dx = loc.x-self.previous.x if self.previous else 0
        dz = loc.z-self.previous.z if self.previous else 0
        distance = math.hypot(dx, dz) if move_x or move_z else 0.0
        moving = distance > 0.001
        self.play_grass_steps(distance)
        if moving:
            self.direction = ('Direita' if move_x > 0 else 'Esquerda') if abs(move_x) > abs(move_z) else ('Costas' if move_z > 0 else 'Frente')
            self.elapsed += min(max(dt,0),0.05)
        else:
            self.elapsed = 0.0
        self.previous = u.Vector(loc.x,loc.y,loc.z)
        self.child_actor.set_actor_location(u.Vector(loc.x,loc.y+2,loc.z),False,True)
        self.child_actor.set_actor_hidden_in_game(False)
        child_frame = self.child_frames[self.direction][int(self.elapsed*8)%4]
        if child_frame != self.last_child_frame:
            self.child_component.set_sprite(child_frame)
            self.last_child_frame = child_frame
        # Retain ownership even if a previously scheduled Blueprint delay fires.
        # No attempt is made to edit protected Blueprint state properties.
        page = (self.search_page if self.intro_complete and not self.dialogue_finished else
                self.dialogue_pages[self.memory_page] if self.memory_page>=1 else
                self.dialogue_pages[0] if not self.intro_complete and self.intro_dialogue_started else None)
        for dialogue in self.intro_dialogues:
            if page:
                component = dialogue.get_component_by_class(u.PaperSpriteComponent)
                component.set_visibility(True,True)
                component.set_hidden_in_game(False,True)
                if component.get_editor_property('source_sprite') != page:
                    component.set_sprite(page)
            dialogue.set_actor_hidden_in_game(page is None)
        if self.intro_complete:
            self.actor.set_actor_hidden_in_game(True)
            return
        # Helena crosses this scene alone. Livia and the opening dialogue wait.
        desired = self.helena_position
        target_z = (self.trail_bounds[0].z+self.trail_bounds[1].z-10
                    if self.trail_bounds else loc.z+220)
        if self.cameras:
            camera = self.cameras[0]
            comp = camera.get_editor_property('camera_component')
            visible_top = camera.get_actor_location().z + comp.get_editor_property('ortho_width')/(2*max(0.01,comp.get_editor_property('aspect_ratio')))
            target_z = min(target_z,visible_top-12)
        npc_moving = desired.z < target_z
        npc_direction = 'Costas'
        if npc_moving:
            desired = u.Vector(desired.x,desired.y,min(target_z,desired.z+25*min(max(dt,0),0.05)))
            if self.trail_bounds:
                origin,extent = self.trail_bounds
                row = (origin.z+extent.z-desired.z)/max(extent.z*2,0.001)
                desired.x = origin.x-extent.x+trail_center(row)*extent.x*2
            self.helena_time += min(max(dt,0),0.05)
        # The destination already lies inside the visible map. Do not clamp
        # Helena short of that destination, which would prevent the exit line.
        self.actor.set_actor_location(desired,False,True)
        self.helena_position = desired
        self.actor.set_actor_hidden_in_game(False)
        frame = self.frames[npc_direction][int(self.helena_time*6)%4 if npc_moving else 0]
        if frame != getattr(self,'last_frame',None):
            self.component.set_sprite(frame)
            self.last_frame = frame
        halfway = (self.helena_start_z+target_z)/2
        if not self.intro_dialogue_started and desired.z >= halfway:
            self.intro_dialogue_started = True
            for dialogue in self.intro_dialogues:
                dialogue.get_component_by_class(u.PaperSpriteComponent).set_sprite(
                    self.dialogue_pages[0])
                dialogue.set_actor_hidden_in_game(False)
        if desired.z >= target_z:
            self.actor.set_actor_hidden_in_game(True)
            self.intro_complete = True
            # Movement remains frozen while Helena is walking, even when the
            # player advances the dialogue that starts halfway through.
            for dialogue in self.intro_dialogues:
                dialogue.get_component_by_class(u.PaperSpriteComponent).set_sprite(
                    self.search_page)
                dialogue.set_actor_hidden_in_game(False)

    def show_memory_page(self):
        sprite = self.dialogue_pages[self.memory_page]
        for dialogue in self.intro_dialogues:
            dialogue.get_component_by_class(u.PaperSpriteComponent).set_sprite(sprite)
            dialogue.set_actor_hidden_in_game(False)
