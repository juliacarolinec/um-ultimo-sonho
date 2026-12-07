import importlib
import bordas_comodos
importlib.reload(bordas_comodos)
import legendas_padrao
importlib.reload(legendas_padrao)
legendas_padrao.preparar()
import integracao_sonho
integracao_sonho.subtitle_layout = legendas_padrao.SubtitleLayout()
state = integracao_sonho.sonho.state
if state is not None:
    for key in state.sprites:
        updated = legendas_padrao.dream_sprite(*key)
        if updated:
            state.sprites[key] = updated
    if state.dialogue is not None:
        state.panel_sprite.set_sprite(state.sprites[state.dialogue,state.page])
