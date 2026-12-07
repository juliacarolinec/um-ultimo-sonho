"""Limites das imagens e margem de enquadramento dos cômodos."""

ROOM_BOUNDS = {'QuartoGemeas': (16,24,240,229), 'QuartoPais': (16,27,240,225),
               'Banheiro': (16,16,240,240), 'Cozinha': (16,16,240,240),
               'Sala': (16,18,304,235)}

def largura_enquadramento(largura, altura):
    return max(largura, altura) / 0.84
