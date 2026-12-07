import unreal as u


def carregar_casa(_):
    editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
    if not editor.get_editor_world() or editor.get_game_world():
        return
    if u.AssetRegistryHelpers.get_asset_registry().is_loading_assets():
        return
    u.unregister_slate_post_tick_callback(ao_abrir_o_editor)
    try:
        import legendas_padrao
        legendas_padrao.preparar()
    except Exception as error:
        u.log_error('Preparação das legendas: ' + str(error))
    try:
        import ajustes_horario
        ajustes_horario.preparar()
    except Exception as error:
        u.log_error('Preparação do horário: ' + str(error))
    try:
        import ajustes_floresta
        ajustes_floresta.preparar()
    except Exception as error:
        u.log_error('Preparação da floresta: ' + str(error))
    try:
        import ajustes_floresta
        ajustes_floresta.preparar_personagens()
    except Exception as error:
        u.log_error('Preparação dos personagens da trilha: ' + str(error))
    try:
        import ajustes_abraco
        ajustes_abraco.preparar()
    except Exception as error:
        u.log_error('Preparação do abraço: ' + str(error))
    import personagem_blueprint_play
    import integracao_sonho


ao_abrir_o_editor = u.register_slate_post_tick_callback(carregar_casa)

