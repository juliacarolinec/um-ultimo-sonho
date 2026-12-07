from pathlib import Path
import math
import json
import traceback
import unreal as u
from personagem import CharacterVisual
from interacao import alcanca_porta, objeto_a_frente

project_dir=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
report=Path(__import__("personagem").__file__).parent/"personagem_play_status.txt"
unused_report=project_dir/"Saved"/"Logs"/"CenarioUm.txt"

report.parent.mkdir(parents=True,exist_ok=True)

if globals().get("casa_portas_handle") is not None:
    u.unregister_slate_post_tick_callback(casa_portas_handle)

es=u.get_editor_subsystem(u.UnrealEditorSubsystem)
ratio=u.load_asset("/Game/CasaAtual/Cozinha_Pixel_Sprite").get_editor_property("pixels_per_unreal_unit")
def casa_key(name):
    key=u.Key()
    key.set_editor_property("key_name",u.Name(name))
    return key
keys={n:casa_key(n) for n in ("W","A","S","D","Up","Down","Left","Right","Enter")}
# Pontos de chegada, já dentro de cada cômodo.
doors={
    "Cozinha": [(219,130,"Sala",0)],
    "Sala": [(28,114,"Cozinha",0),(92,71,"Quarto",0),(222,71,"Banheiro",0)],
    "Quarto": [(125,206,"Sala",1)],
    "Banheiro": [(619,729,"Sala",2)],
}
# Centros acessíveis para apertar Enter, junto à abertura desenhada.
portas_de_saida={
    "Cozinha": [(218,140,"Sala",0)],
    "Sala": [(29,112,"Cozinha",0),(92,76,"Quarto",0),(222,76,"Banheiro",0)],
    "Quarto": [(125,205,"Sala",1)],
    "Banheiro": [(620,725,"Sala",2)],
}
# A TV é comprida na imagem e pode ser abordada ao longo do móvel.
pontos_interacao_sala={
    "Televisao": ((48,152),(48,168),(48,184),(48,200),(48,216)),
    "PortaEntrada": ((302,103),(302,115),(302,127)),
}
map_names={"Sala":"CenárioUm","Cozinha":"Teste_Cozinha","Quarto":"Teste_Quarto","Banheiro":"Teste_Banheiro"}
dimensions={"Cozinha":(256,256),"Sala":(320,256),"Quarto":(256,256),"Banheiro":(1200,1200)}
pending=None
last_enter=False

talks=json.loads(report.with_name("dialogos.json").read_text(encoding="utf-8-sig"))
active=None
original_dialogue_sprite=None
choice=None
walking=[]
medicine=False
lying=False
tempo_para_acordar=0.0

opening_started=False
opening_overlay=None
opening_fade_elapsed=0.0
camera_room=None
dialogue_material=u.load_asset("/Game/CasaAtual/Dialogos/Material_Dialogo_SemRastro")

def at(room,x,y,depth):
    w,h=dimensions[room]
    return u.Vector((x-w/2)/ratio,depth,(h/2-y)/ratio)

def show(world,room,obj,index,visible):
    panels=u.GameplayStatics.get_all_actors_with_tag(world,f"Fala_{room}_{obj}_{index}")
    for panel in panels:
        if visible and obj!="Abertura" and dialogue_material:

            panel.get_component_by_class(u.PaperSpriteComponent).set_material(0,dialogue_material)

        panel.set_actor_hidden_in_game(not visible)
    return bool(panels)

def replace_dialogue_page(world,room,obj,index):
    tag=f"Fala_{room}_{obj}_"
    host=u.GameplayStatics.get_all_actors_with_tag(world,tag+"0")
    source=u.GameplayStatics.get_all_actors_with_tag(world,tag+str(index))
    if not host or not source:
        return False
    component=host[0].get_component_by_class(u.PaperSpriteComponent)
    source_component=source[0].get_component_by_class(u.PaperSpriteComponent)
    component.set_mobility(u.ComponentMobility.MOVABLE)
    return component.set_sprite(source_component.get_editor_property("source_sprite"))



character=CharacterVisual(ratio)
previous_blueprint_location=None

def casa_tick(dt):
    global previous_blueprint_location, tempo_para_acordar, opening_overlay, opening_fade_elapsed
    global pending,last_enter,active,choice,walking,medicine,lying,opening_started,camera_room,original_dialogue_sprite
    world=es.get_game_world()
    if not world:

        last_enter=False

        camera_room=None
        opening_overlay=None
        opening_fade_elapsed=0.0
        previous_blueprint_location=None
        if pending is None:
            opening_started=False
        active=None
        original_dialogue_sprite=None
        choice=None
        walking=[]
        medicine=False
        lying=False
        tempo_para_acordar=0.0
        return
    package=world.get_path_name().split(".")[0]
    if package.endswith("Mapa_MenuInicial"):
        opening_started=False
        camera_room=None
        active=None
        pending=None
        original_dialogue_sprite=None
        choice=None
        walking=[]
        medicine=False
        lying=False
        last_enter=False
        previous_blueprint_location=None
    room=next((n for n in doors if (package.endswith(map_names[n]) or (n=="Sala" and package.endswith("Teste_Sala"))) and "/CasaAtual/" in package),None)
    # Este controle acompanha somente os quatro cômodos da primeira casa.
    # Ao sair dela, não reutilize sprites da cena que foi encerrada.
    if room is None:
        character.reset()
        camera_room=None
        previous_blueprint_location=None
        return
    first_scene=package.endswith(map_names["Sala"]) and "/CasaAtual/" in package
    modo=u.GameplayStatics.get_game_mode(world)
    abertura_nativa=bool(first_scene and modo and u.GameplayStatics.has_option(modo.get_editor_property("options_string"),"Abertura"))
    if not abertura_nativa and ((first_scene and not opening_started and pending is None) or opening_overlay is not None):
        viewport=u.get_engine_subsystem(u.GameViewportSubsystem)
        if not first_scene:
            viewport.remove_widget(opening_overlay)
            opening_overlay=None
        elif opening_overlay is None:
            overlay=u.new_object(u.Image,outer=world)
            overlay.set_brush_from_texture(u.load_asset('/Engine/EngineResources/WhiteSquareTexture'))
            overlay.set_color_and_opacity(u.LinearColor(0,0,0,1))
            overlay.set_visibility(u.SlateVisibility.HIT_TEST_INVISIBLE)
            slot=u.GameViewportWidgetSlot(
                anchors=u.Anchors(u.Vector2D(0,0),u.Vector2D(1,1)),
                z_order=1000,auto_remove_on_world_removed=True)
            if viewport.add_widget(overlay,slot):
                opening_overlay=overlay
                opening_fade_elapsed=0.0
        elif camera_room=="Sala" and opening_started:
            opening_fade_elapsed+=min(max(dt,0.0),0.05)
            progress=max(0.0,min(1.0,(opening_fade_elapsed-0.40)/2.0))
            opacity=1.0-progress*progress*(3.0-2.0*progress)
            opening_overlay.set_render_opacity(opacity)
            if progress>=1.0:
                viewport.remove_widget(opening_overlay)
                opening_overlay=None
    pc=u.GameplayStatics.get_player_controller(world,0)
    if not pc:
        return
    actors=u.GameplayStatics.get_all_actors_with_tag(world,"TesteCozinhaPersonagem")
    if not actors:
        return
    player=actors[0]
    if room and room!=camera_room:
        cameras=u.GameplayStatics.get_all_actors_of_class(world,u.CameraActor)
        if not cameras:
            return
        pc.set_view_target_with_blend(cameras[0],0.0)
        # O Pawn padrão do Unreal recebe as teclas, mas seu corpo 3D não faz parte do cenário.
        peao_padrao=u.GameplayStatics.get_player_pawn(world,0)
        if isinstance(peao_padrao,u.DefaultPawn):
            peao_padrao.set_actor_hidden_in_game(True)
            peao_padrao.set_actor_enable_collision(False)
        if room=="Sala":
            for wall in u.GameplayStatics.get_all_actors_of_class(world,u.StaticMeshActor):
                if wall.get_actor_label()=="Barreira 03":
                    wall.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)

                    position=wall.get_actor_location()
                    scale=wall.get_actor_scale3d()
                    wall.set_actor_location(u.Vector(position.x,position.y,(128-45)/ratio),False,True)
                    wall.set_actor_scale3d(u.Vector(scale.x,scale.y,50/ratio/100))
                    break
        character.bind(world,player)
        previous_blueprint_location=None
        camera_room=room
        report.write_text("Camera ativa: "+room,encoding="utf-8")
    if room and not opening_started:
        opening_started=True
        if room=="Sala" and pending is None:

            spawn=at("Sala",232,140,player.get_actor_location().y)

            player.set_actor_location(spawn,False,True)
            if show(world,"Sala","Abertura",0,True):
                active=("Abertura",0,1)

    if u.GameplayStatics.is_game_paused(world):
        return
    loc=player.get_actor_location()
    if pending and room==pending[0]:
        x,y,_,_=doors[room][pending[1]]
        w,h=dimensions[room]
        player.set_actor_location(u.Vector((x-w/2)/ratio,loc.y,(h/2-y)/ratio),False,True)
        loc=player.get_actor_location()
        report.write_text("Chegou: "+room,encoding="utf-8")
        pending=None
    descanso=next(iter(u.GameplayStatics.get_all_actors_with_tag(world,"DescansoBlueprint")),None) if room=="Quarto" else None
    em_descanso=bool(descanso and descanso.get_editor_property("EmDescanso"))
    enter=pc.is_input_key_down(keys["Enter"]) or pc.was_input_key_just_pressed(keys["Enter"])
    pressed=enter and not last_enter
    last_enter=enter
    movement=next(iter(u.GameplayStatics.get_all_actors_with_tag(world,"MovimentoBlueprint")),None)
    if movement:
        movement.set_actor_tick_enabled(not (active or choice is not None or walking or lying or em_descanso))
    if active or choice is not None:
        character.update(player,0)
        previous_blueprint_location=None
    if choice is not None:
        left=any(pc.was_input_key_just_pressed(keys[n]) for n in ("A","Left"))
        right=any(pc.was_input_key_just_pressed(keys[n]) for n in ("D","Right"))
        selected=2 if left else 1 if right else choice
        if selected!=choice:
            show(world,"Quarto","Comoda",choice,False)
            choice=selected
            show(world,"Quarto","Comoda",choice,True)
        if pressed:
            show(world,"Quarto","Comoda",choice,False)
            confirmed=choice==2
            choice=None
            report.write_text("Remedio: "+("Sim" if confirmed else "Nao"),encoding="utf-8")
            if confirmed:
                medicine=True
                if descanso:
                    descanso.call_method("IniciarDescanso")
                else:
                    walking=[(loc.x*ratio+128,155),(198,161),(198,111)]
        return
    if em_descanso:
        previous=previous_blueprint_location or loc
        fase_descanso=descanso.get_editor_property("Fase")
        # Phase two intentionally crosses the bed's collision to lie down.
        # Keep collisions for normal walking; the next map gets a fresh actor.
        if fase_descanso==2 and player.get_actor_enable_collision():
            player.set_actor_enable_collision(False)
        andando=fase_descanso in (1,2)
        character.update(player,dt,loc.x-previous.x if andando else 0,loc.z-previous.z if andando else 0,descanso.get_editor_property("Deitada"))
        previous_blueprint_location=loc
        return
    if active:
        if pressed:
            obj,index,count=active
            if index+1<count:
                if index==0:
                    host=u.GameplayStatics.get_all_actors_with_tag(world,f"Fala_{room}_{obj}_0")[0]
                    original_dialogue_sprite=host.get_component_by_class(u.PaperSpriteComponent).get_editor_property("source_sprite")
                if replace_dialogue_page(world,room,obj,index+1):
                    active=(obj,index+1,count)
                    report.write_text(f"Fala: {room} / {obj} / pagina {index+2}",encoding="utf-8")
                    return
            show(world,room,obj,0,False)

            if original_dialogue_sprite:
                host=u.GameplayStatics.get_all_actors_with_tag(world,f"Fala_{room}_{obj}_0")[0]
                host.get_component_by_class(u.PaperSpriteComponent).set_sprite(original_dialogue_sprite)
                original_dialogue_sprite=None
            active=None
        return
    if walking:
        previous=player.get_actor_location()
        tx,ty=walking[0]
        goal=at("Quarto",tx,ty,loc.y)
        dx,dz=goal.x-loc.x,goal.z-loc.z
        distance=math.hypot(dx,dz)
        step=105*min(dt,.05)
        if len(walking)==1:
            player.set_actor_enable_collision(False)
        if distance<=step:
            player.set_actor_location(goal,False,True)
            walking.pop(0)
            if not walking:
                size=player.get_actor_scale3d()
                player.set_actor_scale3d(u.Vector(size.x*1.6,size.y,size.z*.7))
                lying=True
                tempo_para_acordar=2.1
                manager=u.GameplayStatics.get_player_camera_manager(world,0)
                if manager:
                    manager.start_camera_fade(0.0,1.0,2.0,u.LinearColor(0,0,0,1),False,True)
        elif step>0:
            player.set_actor_location(u.Vector(loc.x+dx*step/distance,loc.y,loc.z+dz*step/distance),True,False)
        current=player.get_actor_location()
        character.update(player,dt,current.x-previous.x,current.z-previous.z,lying)
        return
    if lying:
        if tempo_para_acordar>0:
            tempo_para_acordar-=dt
            if tempo_para_acordar<=0:
                u.GameplayStatics.open_level(world,u.Name("/Game/Sonho/CenaDoSonho"))
        return
    def tecla_de_movimento(primeira, segunda):
        return int(any(pc.is_input_key_down(keys[n]) or pc.was_input_key_just_pressed(keys[n])
                       for n in (primeira, segunda)))

    horizontal=tecla_de_movimento("D","Right")-tecla_de_movimento("A","Left")
    vertical=tecla_de_movimento("W","Up")-tecla_de_movimento("S","Down")
    if movement:
        previous=previous_blueprint_location or loc
        previous_blueprint_location=loc
    else:
        previous=loc
        if horizontal or vertical:
            step=95*min(dt,.05)/math.hypot(horizontal,vertical)
            player.set_actor_location(u.Vector(loc.x+horizontal*step,loc.y,loc.z),True,False)
            loc=player.get_actor_location()
            player.set_actor_location(u.Vector(loc.x,loc.y,loc.z+vertical*step),True,False)
            loc=player.get_actor_location()
    character.update(player,dt,loc.x-previous.x,loc.z-previous.z,comando=(horizontal,vertical))
    if room and pressed and not pending:
        w,h=dimensions[room]
        x,z=loc.x*ratio+w/2,h/2-loc.z*ratio
        report.write_text(f"Enter em {room}: {x:.1f}, {z:.1f}",encoding="utf-8")
        for px,py,target,index in portas_de_saida[room]:
            if alcanca_porta(x,z,px,py):
                pending=(target,index)
                u.GameplayStatics.open_level(world,u.Name("/Game/CasaAtual/"+map_names[target]))
                break
        if pending:
            return
        pontos = pontos_interacao_sala if room=="Sala" else {}
        objetos = (
            (nome,px,py,paginas)
            for nome,cx,cy,paginas in talks[room]
            if not (room=="Quarto" and nome=="Cama" and medicine)
            for px,py in pontos.get(nome,((cx,cy),))
        )
        alvo = objeto_a_frente(objetos, character.direction, x, z)
        if alvo:
            obj,count=alvo
            if room=="Quarto" and obj=="Cabeceira":
                choice=1 if show(world,room,"Comoda",1,True) else None
                return
            if not show(world,room,obj,0,True):
                return
            active=(obj,0,count)
            report.write_text(f"Fala: {room} / {obj}",encoding="utf-8")

def casa_safe_tick(dt):
    global casa_portas_handle
    try:
        casa_tick(dt)
    except Exception:
        report.write_text(traceback.format_exc(),encoding="utf-8")
        u.unregister_slate_post_tick_callback(casa_portas_handle)
        casa_portas_handle=None

casa_portas_handle=u.register_slate_post_tick_callback(casa_safe_tick)
report.write_text("Portas e dialogos registrados",encoding="utf-8")












































