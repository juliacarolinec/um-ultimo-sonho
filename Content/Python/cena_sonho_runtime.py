"""Play-in-editor logic for /Game/Sonho/CenaDoSonho."""
import json
import math
from pathlib import Path

import unreal as u
from legendas_padrao import dream_sprite
from bordas_comodos import ROOM_BOUNDS, largura_enquadramento
from ajustes_floresta import trail_center

MAP = "/Game/Sonho/CenaDoSonho"
ART = "/Game/Sonho/Arte/"
SPEED = 95
RADIUS = 7
BODY_HEIGHT = 19
FOOT_HALF_WIDTH = 4
FOOT_DEPTH = 4
START = ("QuartoGemeas", 217, 105)
SPEC = json.loads(Path(__file__).with_suffix(".json").read_text(encoding="utf-8-sig"))
ROOMS = SPEC["rooms"]
LINES = SPEC["lines"]
CLUES = frozenset(SPEC["pistas_principais"])
INTERACTION_ZONES = SPEC["zonas_interacao"]
OBJECT_REACH = 14
DOOR_REACH = 12
RUGS = {
    "QuartoGemeas": ((23, 79, 80, 141), (176, 79, 234, 141)),
    "QuartoPais": ((88, 101, 169, 157),),
    "Sala": ((113, 107, 204, 181),),
    "Banheiro": ((62, 92, 90, 135),),
    "Corredor": ((136, 218, 187, 244), (45, 187, 102, 221)),
}
state = None


def scene_framing(room):
    if room in ROOM_BOUNDS:
        left, top, right, bottom = ROOM_BOUNDS[room]
        height = ROOMS[room]["size"][1]
        return largura_enquadramento(right - left, bottom - top), (height - top - bottom) / 2
    if room == "Quintal":
        return 300.0, 0.0
    return 328.32, -31.5


def floor_surface(room, x, y):
    if room in ("Quintal", "Corredor"):
        return "Grama"
    if any(left <= x <= right and top <= y <= bottom
           for left, top, right, bottom in RUGS.get(room, ())):
        return "Carpete"
    return "Madeira"


def valid_position(room, x, y):
    x, y = round(x), round(y)
    left, top, right, bottom = ROOMS[room]["bounds"]
    # The parents' wall must contain the complete 20-pixel character frame.
    wall_radius = 10 if room == "QuartoPais" else RADIUS
    wall_height = (20 if room == "QuartoPais" else
                   FOOT_DEPTH if room == "Quintal" else BODY_HEIGHT)
    if room == "QuartoPais":
        # Blend the approach to the picture instead of a vertical invisible step.
        wall_height = 20 - max(0, min(14, x - 165, 211 - x))
    body_left, body_top = x - wall_radius, y - wall_height
    body_right, body_bottom = x + wall_radius, y
    if not (left <= body_left and body_right <= right and top <= body_top and body_bottom <= bottom):
        return False
    areas = ROOMS[room].get("walk_areas")
    if areas and not all(any(a <= px <= c and b <= py <= d for a, b, c, d in areas)
                         for px, py in ((body_left, body_top), (body_right, body_top),
                                        (body_left, body_bottom), (body_right, body_bottom))):
        return False
    for a, b, c, d in ROOMS[room]["blocks"]:
        # Rounded feet also let the player slide past outdoor furniture.
        foot_y = y - FOOT_DEPTH / 2
        nearest_x = max(a, min(x, c))
        nearest_y = max(b, min(foot_y, d))
        if ((x - nearest_x) / FOOT_HALF_WIDTH) ** 2 + ((foot_y - nearest_y) / (FOOT_DEPTH / 2)) ** 2 < 1:
            return False
    return True


def interaction_distance(x, y, anchor_x, anchor_y, name):
    if name == "Relogio":
        return math.hypot(x-anchor_x, y-anchor_y)
    if name != "Tapete":
        y -= 5
    areas = INTERACTION_ZONES.get(name)
    if not areas:
        return math.hypot(x-anchor_x, y-anchor_y)
    return min(
        math.hypot(max(left-x, 0, x-right), max(top-y, 0, y-bottom))
        for left,top,right,bottom in areas
    )


def door_distance(x, y, anchor_x, anchor_y):
    # A doorway has width: Enter should not require its exact centre pixel.
    return math.hypot((x - anchor_x) * DOOR_REACH / 16, y - anchor_y)


class Dream:
    def __init__(self, world, pc, ratio, report):
        self.world, self.ratio, self.report = world, ratio, report
        self.room, self.x, self.y = START
        self.seen = set()
        self.last_enter = True
        self.met = False
        self.revealed = False
        self.clue_hud_complete = False
        self.finished = False
        self.final_walk = None
        self.helena_entry = None
        self.is_child = False
        self.dialogue = None
        self.page = 0
        self.sprites = {}
        for name in LINES:
            for index, _ in enumerate(LINES[name]):
                sprite = dream_sprite(name,index)
                if not sprite:
                    sprite = u.load_asset(f"{ART}Fala_{name}_{index}_Balao_Sprite")
                if name == "Tapete" and not dream_sprite(name,index):
                    sprite = u.load_asset(ART + "Fala_Tapete_0_SemFranjas_Sprite")
                if not sprite:
                    raise RuntimeError(f"Missing dream dialogue sprite: {name}/{index}")
                self.sprites[name, index] = sprite
        self.player = self.actor("SonhoLivia")
        self.helena = self.actor("SonhoHelena")
        self.player_sprite = self.player.get_component_by_class(u.PaperSpriteComponent)
        # Reference character proportions, without changing the navigation footprint.
        self.player.set_actor_scale3d(u.Vector(1.51, 1, 1.51))
        self.helena.set_actor_scale3d(u.Vector(1.3, 1, 1.3))
        self.walk_frames = {
            direction: [u.load_asset(f"/Game/Sonho/Personagens/Livia_{direction}_{frame}_Nitida")
                        for frame in range(4)]
            for direction in ("Frente", "Esquerda", "Direita", "Costas")
        }
        self.facing = "Frente"
        self.walk_time = 0.0
        self.step_remaining = 0.0
        self.step_surface = None
        self.grass_step = 0
        self.step_audio = None
        self.clock_audio = None
        self.clock_remaining = 0.0
        self.helena_sound_played = False
        self.sounds = {name: u.load_asset("/Game/Sonho/Audio/" + name)
                       for name in ("Madeira", "Carpete", "Grama1", "Grama2", "Porta", "Relogio", "HelenaPrimeiraAparicao")}
        self.sounds["Grama1"] = u.load_asset("/Game/Floresta/Sons/passo_grama_1")
        self.sounds["Grama2"] = u.load_asset("/Game/Floresta/Sons/passo_grama_2")
        self.player_sprite.set_sprite(self.walk_frames[self.facing][0])
        self.helena.get_component_by_class(u.PaperSpriteComponent).set_sprite(
            u.load_asset("/Game/Sonho/Personagens/Helena_Frente_0_Nitida"))
        self.panel = self.actor("SonhoBalao")
        self.panel_base_scale = self.panel.get_actor_scale3d()
        self.panel_sprite = self.panel.get_component_by_class(u.PaperSpriteComponent)
        self.panel_sprite.set_material(0,u.load_asset('/Game/CasaAtual/Dialogos/Material_Dialogo_SemRastro'))
        self.panel.set_actor_location(u.Vector(0, 420, -104 / self.ratio), False, True)
        self.backgrounds = {name: self.actor("Sonho_" + name) for name in (*ROOMS, "Corredor")}
        self.clock_actor = self.backgrounds["Corredor"]
        self.clock_sprite = u.load_asset(ART + "Horario2347_Centralizado_Sprite")
        self.centered_clock = self.clock_sprite is not None
        if not self.centered_clock:
            self.clock_sprite = u.load_asset(ART + "Hora2347_Sprite")
        self.corridor_sprite = self.clock_actor.get_component_by_class(u.PaperSpriteComponent).get_editor_property("source_sprite")
        self.corridor_scale = self.clock_actor.get_actor_scale3d()
        self.corridor_location = self.clock_actor.get_actor_location()
        self.forest_material = u.load_asset(ART + "M_FlorestaCaminhoNatural_V3")
        if self.forest_material:
            self.clock_actor.get_component_by_class(u.PaperSpriteComponent).set_material(0, self.forest_material)
        # Os fundos, recortes e materiais ficam configurados nos sprites do mapa.
        self.clock_visuals = u.GameplayStatics.get_all_actors_with_tag(world, "SonhoRelogioQuebrado")
        pawn = u.GameplayStatics.get_player_pawn(world,0)
        if pawn:
            pawn.set_actor_hidden_in_game(True)
            pawn.set_actor_enable_collision(False)
        camera = self.actor("SonhoCamera")
        component = camera.get_editor_property("camera_component")
        self.camera_component = component
        self.viewport_size = None
        for command in ("r.ScreenPercentage 100", "r.SecondaryScreenPercentage.GameViewport 100",
                        "r.DynamicRes.OperationMode 0", "r.Upscale.Quality 0",
                        "r.TemporalAA.Upsampling 0"):
            u.SystemLibrary.execute_console_command(world, command, pc)
        self.update_pixel_camera(pc)
        # A casa usa o visual salvo na câmera, igual ao quarto da despedida.
        settings = component.get_editor_property("post_process_settings")
        self.room_lighting = settings.copy()
        self.forest_lighting = settings.copy()
        # A trilha de transição preserva o tratamento que já tinha.
        self.forest_lighting.set_editor_properties(dict(
            override_color_gain=False, override_color_gamma=False,
            override_color_saturation=False, override_vignette_intensity=False,
            override_auto_exposure_bias=True, auto_exposure_bias=-0.25,
            override_auto_exposure_min_brightness=True, auto_exposure_min_brightness=0.0,
            override_auto_exposure_max_brightness=True, auto_exposure_max_brightness=0.0))
        pc.set_view_target_with_blend(camera,0.0)
        self.enter_room(*START)
        self.wake_elapsed = 0.0
        self.speak("Despertar")
        self.player.set_actor_rotation(u.Rotator(-75, 0, 0), False)
        self.clue_hud = self.actor("SonhoContadorPistas")
        self.clue_hud_component = self.clue_hud.get_component_by_class(u.PaperSpriteComponent)
        self.clue_hud_sprites = [u.load_asset(ART + f"ContadorPistas_{i}_Sprite")
                                 for i in range(len(CLUES) + 1)]
        self.clue_hud_count = None
        self.update_clue_hud()

    def update_clue_hud(self):
        self.clue_hud.set_actor_scale3d(u.Vector(0.13, 0.13, 0.13))
        count = len(self.seen & CLUES)
        if count != self.clue_hud_count:
            self.clue_hud_component.set_sprite(self.clue_hud_sprites[count])
            self.clue_hud_count = count
        self.clue_hud.set_actor_hidden_in_game(
            not self.met or self.finished or self.revealed or self.clue_hud_complete)
        width = self.camera_component.get_editor_property("ortho_width")
        aspect = self.camera_component.get_editor_property("aspect_ratio")
        camera = self.camera_component.get_owner().get_actor_location()
        # Keep an eight-pixel margin from the viewport's upper-right corner.
        self.clue_hud.set_actor_location(u.Vector(
            camera.x + width / 2 - 31.4 / self.ratio,
            camera.y - 80,
            camera.z + width / max(aspect, 0.01) / 2 - 13.85 / self.ratio), False, True)

    def update_waking(self, dt):
        if self.wake_elapsed is None:
            return False
        self.wake_elapsed += max(0.0, min(dt, 0.1))
        elapsed = self.wake_elapsed
        if elapsed < 1.0:
            rise = max(0.0, min(1.0, (elapsed - 0.45) / 0.55))
            self.player.set_actor_rotation(u.Rotator(-75 * (1 - rise), 0, 0), False)
            self.x, self.y = 217, 105
        elif elapsed < 1.65:
            self.player.set_actor_rotation(u.Rotator(0, 0, 0), False)
            self.x, self.y = 217, 105 + 41 * ((elapsed - 1.0) / 0.65)
            self.player_sprite.set_sprite(self.walk_frames["Frente"][int(elapsed * 8) % 4])
        elif elapsed < 2.15:
            self.x, self.y = 217 - 30 * ((elapsed - 1.65) / 0.5), 146
            self.player_sprite.set_sprite(self.walk_frames["Esquerda"][int(elapsed * 8) % 4])
        else:
            self.x, self.y = 187, 146
            self.facing = "Frente"
            self.player.set_actor_rotation(u.Rotator(0, 0, 0), False)
            self.player_sprite.set_sprite(self.walk_frames[self.facing][0])
            self.wake_elapsed = None
        self.place(self.player, self.x, self.y, 15)
        return True

    def log(self, message):
        try:
            self.report.write_text(message, encoding="utf-8")
        except OSError:
            u.log(message)

    def update_pixel_camera(self, pc):
        width, height = pc.get_viewport_size()
        room = getattr(self, "room", START[0])
        camera_width, camera_center = scene_framing(room)
        interior = room in ROOM_BOUNDS
        # Each room keeps a fixed camera; walking or returning through its door
        # must not shift the scenery or the dialogue panel.
        framing_key = (width, height, room, camera_center)
        if width <= 0 or height <= 0 or self.viewport_size == framing_key:
            return
        self.viewport_size = framing_key
        self.camera_component.get_owner().set_actor_location(
            u.Vector(0, 600, camera_center / self.ratio), False, True)
        panel_factor = camera_width/328.32 if interior else 1.0
        base = self.panel_base_scale
        self.panel.set_actor_scale3d(u.Vector(base.x*panel_factor,base.y,base.z*panel_factor))
        panel_z = camera_center-camera_width/2+21 if interior else -166
        self.panel.set_actor_location(u.Vector(0, 420, panel_z / self.ratio), False, True)
        self.camera_component.set_editor_properties(dict(
            ortho_width=camera_width / self.ratio,
            aspect_ratio=1.0, constrain_aspect_ratio=True,
            override_aspect_ratio_axis_constraint=True,
            aspect_ratio_axis_constraint=u.AspectRatioAxisConstraint.ASPECT_RATIO_MAINTAIN_XFOV))

    def actor(self, tag):
        return u.GameplayStatics.get_all_actors_with_tag(self.world, tag)[0]

    def place(self, actor, x, y, depth):
        width, height = ROOMS[self.room]["size"] if self.room in ROOMS else (320, 256)
        actor.set_actor_location(u.Vector((round(x)-width/2)/self.ratio, depth, (height/2-round(y))/self.ratio), False, True)

    def enter_room(self, room, x, y):
        self.stop_steps()
        self.room, self.x, self.y = room, x, y
        self.camera_component.set_editor_property(
            "post_process_settings", self.forest_lighting if room == "Corredor" else self.room_lighting)
        for name, actor in self.backgrounds.items():
            actor.set_actor_hidden_in_game(name != room)
        for actor in self.clock_visuals:
            actor.set_actor_hidden_in_game(room != "Sala")
        self.player.set_actor_hidden_in_game(False)
        self.place(self.player, x, y, 15)
        self.helena.set_actor_hidden_in_game(room not in ("Sala", "Corredor") or (room == "Sala" and self.met))
        if room == "Sala":
            self.place(self.helena, 230, 114, 16)
        elif room == "Corredor":
            self.place(self.helena, 160, 77, 16)
        self.log(f"Sonho: {room} ({x}, {y})")

    def show_dialogue_page(self):
        # Prepare texto, tamanho e posição antes de mostrar o balão.
        self.panel.set_actor_hidden_in_game(True)
        sprite = self.sprites[self.dialogue, self.page]
        self.panel_sprite.set_sprite(sprite)
        rect = ROOM_BOUNDS.get(self.room)
        if rect:
            left, top, right, bottom = rect
            image_width, image_height = ROOMS[self.room]['size']
            panel_width = (right - left) / self.ratio
            panel_x = (left + right - image_width) / (2 * self.ratio)
            frame_bottom = (image_height / 2 - bottom) / self.ratio
        else:
            origin, extent = self.backgrounds[self.room].get_actor_bounds(False)
            panel_width, panel_x = extent.x * 2, origin.x
            frame_bottom = origin.z - extent.z
        size = sprite.get_editor_property('source_dimension')
        ppu = max(0.001, sprite.get_editor_property('pixels_per_unreal_unit'))
        scale = panel_width * ppu / size.x
        current = self.panel.get_actor_location()
        self.panel.set_actor_scale3d(u.Vector(scale, self.panel_base_scale.y, scale))
        self.panel.set_actor_location(u.Vector(
            panel_x, current.y, frame_bottom + size.y * scale / (2 * ppu)), False, True)
        self.panel.set_actor_hidden_in_game(False)

    def speak(self, name):
        self.stop_steps()
        if name == "Revelacao":
            self.clue_hud_complete = True
            self.update_clue_hud()
        if name == "Abertura" and not self.helena_sound_played:
            self.helena_sound_played = True
            u.GameplayStatics.play_sound2d(
                self.world, self.sounds["HelenaPrimeiraAparicao"], volume_multiplier=0.75)
        self.player_sprite.set_sprite(self.walk_frames[self.facing][0])
        self.dialogue, self.page = name, 0
        self.show_dialogue_page()
        self.log(f"Sonho: {name} 1")

    def advance(self):
        name = self.dialogue
        self.page += 1
        if self.page < len(LINES[name]):
            self.show_dialogue_page()
            self.log(f"Sonho: {name} {self.page+1}")
            return
        self.panel.set_actor_hidden_in_game(True)
        self.dialogue = None
        if name == "Abertura":
            self.met = True
            self.update_clue_hud()
            self.helena.set_actor_hidden_in_game(True)
        elif name == "Revelacao":
            self.revealed = True
            for actor in self.backgrounds.values():
                actor.set_actor_hidden_in_game(True)
            self.player.set_actor_hidden_in_game(True)
            self.helena.set_actor_hidden_in_game(True)
            self.clock_actor.get_component_by_class(u.PaperSpriteComponent).set_sprite(self.clock_sprite)
            self.clock_actor.get_component_by_class(u.PaperSpriteComponent).set_material(0, None)
            # Match Julia's HUD clock size regardless of the current room zoom.
            view_height = (self.camera_component.get_editor_property('ortho_width') /
                           max(0.01,self.camera_component.get_editor_property('aspect_ratio')))
            clock_scale = view_height / 1080.0 if self.centered_clock else view_height / 440.0
            self.clock_actor.set_actor_scale3d(u.Vector(clock_scale, 1, clock_scale))
            camera = self.camera_component.get_owner().get_actor_location()
            self.clock_actor.set_actor_location(u.Vector(camera.x, 420, camera.z), False, True)
            self.clock_actor.set_actor_hidden_in_game(False)
            self.clock_remaining = 3.0
            self.clock_audio = u.GameplayStatics.spawn_sound2d(
                self.world, self.sounds["Relogio"], volume_multiplier=0.7)
        elif name == "CorpoCrianca":
            self.helena.set_actor_hidden_in_game(False)
            self.helena_entry = 20.0
            self.helena_entry_time = 0.0
            self.helena_entry_frames = [u.load_asset(
                f"/Game/Sonho/Personagens/Helena_Frente_{frame}_Nitida") for frame in range(4)]
            self.place(self.helena, 160, self.helena_entry, 16)
        elif name == "Final":
            self.final_walk = "forest"
            self.facing = "Costas"
            self.helena_forest_y = 128.0
            self.helena_forest_frames = [u.load_asset(
                f"/Game/Sonho/Personagens/Helena_Costas_{frame}_Nitida") for frame in range(4)]
            self.player_sprite.set_sprite(self.walk_frames["Costas"][0])
            self.log("Sonho: Livia segue automaticamente para a floresta.")
        elif (self.met and name in CLUES) or name in ("Camas", "CamaRoxa"):
            clue = "Camas" if name == "CamaRoxa" else name
            if clue in self.seen:
                return
            self.seen.add(clue)
            self.update_clue_hud()
            if self.seen == CLUES:
                self.speak("Lembrete")

    def become_child(self):
        self.is_child = True
        self.walk_frames = {
            direction: [u.load_asset(
                f"/Game/Sonho/Personagens/LiviaCrianca_{direction}_{frame}") for frame in range(4)]
            for direction in ("Frente", "Esquerda", "Direita", "Costas")
        }
        self.player.set_actor_scale3d(u.Vector(1, 1, 1))
        self.helena.set_actor_scale3d(u.Vector(1, 1, 1))
        self.facing = "Frente"
        self.player_sprite.set_sprite(self.walk_frames[self.facing][0])

    def update_final_walk(self, dt):
        step = 36 * self.ratio * min(max(dt, 0), 0.05)
        target = 38
        previous_x, previous_y = self.x, self.y
        next_y = max(target, self.y - step)
        next_x = 320 * (1.0 - trail_center(next_y / 256))
        dx, dy = next_x - self.x, next_y - self.y
        distance = math.hypot(dx, dy)
        # Caminhe até o caminho; não encaixe a personagem nele de uma vez.
        fraction = min(1.0, step / distance) if distance > 0 else 0.0
        self.x += dx * fraction
        self.y += dy * fraction
        self.place(self.player, self.x, self.y, 15)
        self.walking(self.x - previous_x, self.y - previous_y, distance > 0.001, dt)
        # Helena leads along the same trail instead of blocking Livia's path.
        next_helena_y = min(128.0, max(20.0, self.y - 18))
        moving = next_helena_y < self.helena_forest_y
        self.helena_forest_y = next_helena_y
        self.place(self.helena, 320 * (1.0 - trail_center(self.helena_forest_y / 256)), self.helena_forest_y, 16)
        self.helena.get_component_by_class(u.PaperSpriteComponent).set_sprite(
            self.helena_forest_frames[int(self.walk_time * 8) % 4 if moving else 0])
        self.helena.set_actor_hidden_in_game(False)
        if self.y > target:
            return
        self.stop_steps()
        self.final_walk = None
        self.finished = True
        self.log("Sonho: Livia voltou ao corpo de crianca e seguiu pela floresta.")

    def stop_steps(self):
        if u.SystemLibrary.is_valid(self.step_audio):
            self.step_audio.stop()
        self.step_audio = None
        self.step_remaining = 0.0
        self.step_surface = None
        self.walk_time = 0.0

    def walking(self, dx, dy, moved, dt):
        if not moved:
            self.stop_steps()
            self.player_sprite.set_sprite(self.walk_frames[self.facing][0])
            return
        if dy:
            self.facing = "Frente" if dy > 0 else "Costas"
        else:
            self.facing = "Direita" if dx > 0 else "Esquerda"
        self.walk_time += min(dt, 0.05)
        self.player_sprite.set_sprite(self.walk_frames[self.facing][int(self.walk_time * 8) % 4])
        self.step_remaining -= min(dt, 0.05)
        surface = floor_surface(self.room, self.x, self.y)
        if surface != self.step_surface:
            self.step_remaining = 0.0
        self.step_surface = surface
        if self.step_remaining <= 0:
            if u.SystemLibrary.is_valid(self.step_audio):
                self.step_audio.stop()
            if surface == "Grama":
                surface = "Grama1" if self.grass_step % 2 == 0 else "Grama2"
                self.grass_step += 1
            self.step_audio = u.GameplayStatics.spawn_sound2d(
                self.world, self.sounds[surface],
                volume_multiplier=0.85 if surface == "Carpete" else 0.5)
            self.step_remaining = 0.46

    def update(self, pc, keys, dt):
        self.update_pixel_camera(pc)
        self.update_clue_hud()
        def down(*names):
            return any(pc.is_input_key_down(keys[n]) or pc.was_input_key_just_pressed(keys[n]) for n in names)

        enter = down("Enter")
        pressed = enter and not self.last_enter
        self.last_enter = enter
        if self.finished:
            return
        if self.update_waking(dt):
            return
        if self.clock_remaining > 0:
            self.clock_remaining -= dt
            if self.clock_remaining <= 0:
                if u.SystemLibrary.is_valid(self.clock_audio):
                    self.clock_audio.stop()
                self.clock_actor.set_actor_hidden_in_game(True)
                self.clock_actor.get_component_by_class(u.PaperSpriteComponent).set_sprite(self.corridor_sprite)
                if self.forest_material:
                    self.clock_actor.get_component_by_class(u.PaperSpriteComponent).set_material(0, self.forest_material)
                self.clock_actor.set_actor_scale3d(self.corridor_scale)
                self.clock_actor.set_actor_location(self.corridor_location, False, True)
                self.become_child()
                self.enter_room("Corredor", 160, 218)
                self.helena.set_actor_hidden_in_game(True)
                self.speak("CorpoCrianca")
            return
        if self.helena_entry is not None:
            self.helena_entry_time += min(max(dt, 0), 0.05)
            self.helena_entry = min(128.0, self.helena_entry + 25 * min(max(dt, 0), 0.05))
            self.place(self.helena, 160, self.helena_entry, 16)
            self.helena.get_component_by_class(u.PaperSpriteComponent).set_sprite(
                self.helena_entry_frames[int(self.helena_entry_time * 8) % 4])
            if self.helena_entry >= 128.0:
                self.helena_entry = None
                self.speak("Final")
            return
        if self.dialogue:
            if pressed:
                self.advance()
            return
        if self.final_walk:
            self.update_final_walk(dt)
            return
        if self.room == "Sala" and not self.met:
            self.speak("Abertura")
            return
        dx = int(down("D","Right")) - int(down("A","Left"))
        dy = int(down("S","Down")) - int(down("W","Up"))
        old_x, old_y = self.x, self.y
        if dx or dy:
            # Substep in texture pixels so narrow barriers cannot be skipped.
            distance = SPEED*self.ratio*min(dt,0.05)
            count = max(1, math.ceil(distance))
            step = distance/(count*math.hypot(dx,dy))
            for _ in range(count):
                if valid_position(self.room,self.x+dx*step,self.y):
                    self.x += dx*step
                if valid_position(self.room,self.x,self.y+dy*step):
                    self.y += dy*step
            self.place(self.player,self.x,self.y,15)
        self.walking(dx, dy, math.hypot(self.x-old_x, self.y-old_y) > 0.01, dt)
        if not pressed:
            return
        room = ROOMS[self.room]
        candidates = [(door_distance(self.x,self.y,x,y),DOOR_REACH,(target,tx,ty))
                      for x,y,target,tx,ty in room["doors"]]
        candidates += [(interaction_distance(self.x,self.y,x,y,name),{"Relogio":5,"Tapete":0,"PlantaSala":5,"Chuveiro":6,"Balanco":9}.get(name,OBJECT_REACH),name)
                       for x,y,name in room["items"]]
        close = [candidate for candidate in candidates if candidate[0] <= candidate[1]]
        if self.room == "Quintal":
            doors = [candidate for candidate in close if isinstance(candidate[2], tuple)]
            if doors:
                close = doors
        # Furniture on a rug must be examinable without the rug taking every interaction.
        floor_objects = {"Tapete", "Tapetinhos", "TapetePais", "TapeteBanheiro", "CaminhoPedras"}
        objects = [candidate for candidate in close if candidate[2] not in floor_objects]
        if objects:
            close = objects
        if not close:
            return
        action = min(close,key=lambda candidate:candidate[0])[2]
        if isinstance(action,tuple):
            if self.room != "Quintal" and action[0] != "Quintal":
                u.GameplayStatics.play_sound2d(self.world, self.sounds["Porta"], volume_multiplier=0.5)
            self.enter_room(*action)
        elif action == "PortaRetrato" and self.seen == CLUES and not self.revealed:
            self.speak("Revelacao")
        else:
            self.speak(action)


def tick(world, pc, keys, dt, ratio, report):
    global state
    if state is None or state.world != world:
        state = Dream(world, pc, ratio, report)
    state.update(pc, keys, dt)


def reset():
    global state
    state = None



