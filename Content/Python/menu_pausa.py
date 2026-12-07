"""Menu de pausa do projeto integrado."""

import unreal as u


MENU = "/Game/MenuInicial/Mapas/Mapa_MenuInicial"
STAGES = frozenset({
    "/Game/CasaAtual/CenárioUm", "/Game/CasaAtual/Teste_Sala",
    "/Game/CasaAtual/Teste_Quarto", "/Game/CasaAtual/Teste_Cozinha",
    "/Game/CasaAtual/Teste_Banheiro", "/Game/Sonho/CenaDoSonho",
    "/Game/Floresta/Trilha", "/Game/Floresta/Ponte", "/Game/Floresta/Despedida",
    "/Game/CasaAtual/Mapa_Final_Quarto", "/Game/CasaAtual/Mapa_Final_Sala",
})


def game_map(world):
    package = world.get_path_name().split(".")[0]
    folder, _, name = package.rpartition("/")
    if name.startswith("UEDPIE_"):
        name = name.split("_", 2)[2]
    return folder + "/" + name


def button(world, label, action):
    widget = u.new_object(u.Button, outer=world)
    text = u.new_object(u.TextBlock, outer=widget)
    text.set_text(label)
    widget.set_content(text)
    widget.on_clicked.add_callable(action)
    return widget


class PauseMenu:
    def __init__(self):
        self.escape = u.Key()
        self.escape.set_editor_property("key_name", u.Name("Escape"))
        self.world = None
        self.panel = None
        self.was_pressed = False
        self.status = None

    def viewport(self):
        return u.get_engine_subsystem(u.GameViewportSubsystem)

    def show_pause(self, world):
        if self.panel is not None or not u.GameplayStatics.set_game_paused(world, True):
            return
        pc = u.GameplayStatics.get_player_controller(world, 0)
        self.cursor_before_pause = pc.get_editor_property("show_mouse_cursor")
        self.panel = u.new_object(u.Border, outer=world)
        self.panel.set_brush_color(u.LinearColor(.025, .02, .04, .97))
        self.panel.set_padding(u.Margin(18, 14, 18, 14))
        column = u.new_object(u.VerticalBox, outer=self.panel)
        self.panel.set_content(column)
        for label, action in (
            ("Voltar ao jogo", self.close),
            ("Menu inicial", self.exit_to_menu),
        ):
            item = column.add_child_to_vertical_box(button(world, label, action))
            item.set_padding(u.Margin(0, 4, 0, 4))
        self.status = u.new_object(u.TextBlock, outer=column)
        column.add_child_to_vertical_box(self.status)
        center = u.Vector2D(.5, .5)
        slot = u.GameViewportWidgetSlot(
            anchors=u.Anchors(center, center), alignment=center,
            offsets=u.Margin(0, 0, 290, 150), z_order=200,
            auto_remove_on_world_removed=True)
        if not self.viewport().add_widget(self.panel, slot):
            self.close()
            return
        pc.set_editor_property("show_mouse_cursor", True)
        u.WidgetLibrary.set_input_mode_game_and_ui_ex(pc, None, flush_input=True)

    def close(self):
        if self.panel is None:
            return
        self.viewport().remove_widget(self.panel)
        self.panel = None
        self.status = None
        pc = u.GameplayStatics.get_player_controller(self.world, 0)
        if pc:
            pc.set_editor_property("show_mouse_cursor", self.cursor_before_pause)
            u.WidgetLibrary.set_input_mode_game_only(pc, True)
        u.GameplayStatics.set_game_paused(self.world, False)

    def exit_to_menu(self):
        self.close()
        u.GameplayStatics.open_level(self.world, u.Name(MENU))

    def tick(self, world):
        if world != self.world:
            self.world = world
            self.panel = None
            self.status = None
            self.was_pressed = False
        if not world:
            return
        stage = game_map(world)
        if stage == MENU:
            return
        if stage not in STAGES:
            return
        pc = u.GameplayStatics.get_player_controller(world, 0)
        if not pc:
            return
        pressed = pc.is_input_key_down(self.escape) or pc.was_input_key_just_pressed(self.escape)
        edge = pressed and not self.was_pressed
        self.was_pressed = pressed
        if edge:
            if self.panel is None:
                self.show_pause(world)
            else:
                self.close()
