from math import hypot


# Mesma ordem das quatro linhas da folha de sprites. Na imagem, Y cresce para baixo.
DIRECOES = ((0, 1), (-1, 0), (1, 0), (0, -1))


def alcanca_porta(x, y, centro_x, centro_y, largura=20, profundidade=24):
    return abs(x - centro_x) <= largura and abs(y - centro_y) <= profundidade


def esta_de_frente(direcao, x, y, alvo_x, alvo_y):
    frente_x, frente_y = DIRECOES[direcao]
    dx, dy = alvo_x - x, alvo_y - y
    avanco = dx * frente_x + dy * frente_y
    lado = abs(dx * frente_y - dy * frente_x)
    return avanco > 0 and lado <= avanco


def objeto_a_frente(objetos, direcao, x, y, alcance=37):
    candidatos = (
        (hypot(px - x, py - y), nome, len(paginas))
        for nome, px, py, paginas in objetos
        if esta_de_frente(direcao, x, y, px, py)
    )
    mais_perto = min(candidatos, default=None)
    if mais_perto and mais_perto[0] <= alcance:
        return mais_perto[1:]
