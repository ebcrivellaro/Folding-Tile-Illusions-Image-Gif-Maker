# giffer.py — versão: corrige apenas o sentido da transição (animação)
import os
import cv2
import numpy as np
from pathlib import Path
from PIL import Image

# ----------------------------------------------------------
# Utilidades
# ----------------------------------------------------------
def delta_rot(angulo_final):
    """Normaliza qualquer ângulo para a faixa -180..180, garantindo o menor caminho."""
    return ((angulo_final + 180) % 360) - 180

def determinar_rotacao_final(cols, linhas, i, j, cell_num):
    """Retorna ângulo final REAL da célula (+90 ou -90)."""
    if cols == 4 and linhas == 4:
        padrao = [
            [ 90, -90,  90, -90 ],
            [-90,  90, -90,  90 ],
            [ 90, -90,  90, -90 ],
            [-90,  90, -90,  90 ],
        ]
        return padrao[j][i]
    else:
        return -90 if cell_num % 2 != 0 else 90

def rotacionar_preciso(cell, ang):
    """Rotaciona célula mantendo tamanho e usando borda refletida."""
    h, w = cell.shape[:2]
    center = (w/2, h/2)
    M = cv2.getRotationMatrix2D(center, ang, 1.0)
    return cv2.warpAffine(cell, M, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

# ----------------------------------------------------------
# Frame-a-frame ANIMAÇÃO usando ângulos reais das células
# (Ajuste-chave: invertemos o sinal do ângulo apenas durante a animação)
# ----------------------------------------------------------
def gerar_frames_animacao(img_orig, img_rot, cols, linhas,
                          duracao_parado=5, fps=25, duracao_anim_seg=2):

    frames = []
    altura, largura = img_orig.shape[:2]
    cw = largura // cols
    ch = altura // linhas

    total_parado = int(duracao_parado * fps)
    total_anim = int(duracao_anim_seg * fps)

    # Pré-calcular ângulos finais por célula
    angulos_finais = np.zeros((linhas, cols), dtype=float)
    for i in range(cols):
        for j in range(linhas):
            num = i + j*cols + 1
            angulos_finais[j, i] = determinar_rotacao_final(cols, linhas, i, j, num)

    # 1) Parado na imagem original
    frame_pil = Image.fromarray(cv2.cvtColor(img_orig, cv2.COLOR_BGR2RGB))
    for _ in range(total_parado):
        frames.append(frame_pil)

    # 2) Animação 0 -> angulo_final
    for f in range(total_anim):
        prog = (f+1) / total_anim  # 0..1
        frame = np.zeros_like(img_orig)

        for i in range(cols):
            for j in range(linhas):
                x1 = i*cw; x2 = x1+cw
                y1 = j*ch; y2 = y1+ch
                cell = img_orig[y1:y2, x1:x2].copy()

                ang_final = angulos_finais[j, i]
                # <-- AQUI invertemos o sinal apenas para a animação:
                ang = -delta_rot(ang_final) * prog

                cell_rot = rotacionar_preciso(cell, ang)
                frame[y1:y2, x1:x2] = cell_rot

        frames.append(Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)))

    # 3) Parado na imagem rotacionada (imagem final não alterada)
    frame_pil = Image.fromarray(cv2.cvtColor(img_rot, cv2.COLOR_BGR2RGB))
    for _ in range(total_parado):
        frames.append(frame_pil)

    # 4) Animação ang_final -> 0 (retorno)
    for f in range(total_anim):
        prog = (f+1) / total_anim  # 0..1
        frame = np.zeros_like(img_orig)

        for i in range(cols):
            for j in range(linhas):
                x1 = i*cw; x2 = x1+cw
                y1 = j*ch; y2 = y1+ch
                cell = img_orig[y1:y2, x1:x2].copy()

                ang_final = angulos_finais[j, i]
                # <-- Também invertemos aqui, mantendo a consistência do retorno:
                ang = -delta_rot(ang_final) * (1.0 - prog)

                cell_rot = rotacionar_preciso(cell, ang)
                frame[y1:y2, x1:x2] = cell_rot

        frames.append(Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)))

    return frames

# ----------------------------------------------------------
# Geração do GIF final
# ----------------------------------------------------------
def gerar_gif(img_original, img_rotacionada, nome_saida, cols, linhas,
              duracao_parado=5, fps=10, duracao_anim_seg=2):

    frames = gerar_frames_animacao(
        img_original, img_rotacionada, cols, linhas,
        duracao_parado, fps, duracao_anim_seg
    )

    duration_ms = int(1000/fps)

    frames[0].save(
        nome_saida,
        save_all=True,
        append_images=frames[1:],
        duration=duration_ms,
        loop=0,
        optimize=False
    )
    print("GIF salvo em:", nome_saida)

# ----------------------------------------------------------
# Criar imagem final usando rotações reais (SEM alteração)
# ----------------------------------------------------------
def criar_imagem_rotacionada_por_celula(img, cols, linhas):
    altura, largura = img.shape[:2]
    out = np.zeros_like(img)
    cw = largura // cols
    ch = altura // linhas

    for i in range(cols):
        for j in range(linhas):
            x1 = i*cw; x2 = x1+cw
            y1 = j*ch; y2 = y1+ch
            num = i + j*cols + 1

            ang = determinar_rotacao_final(cols, linhas, i, j, num)
            cell = img[y1:y2, x1:x2].copy()

            if ang == 90:
                cell_rot = cv2.rotate(cell, cv2.ROTATE_90_CLOCKWISE)
            else:
                cell_rot = cv2.rotate(cell, cv2.ROTATE_90_COUNTERCLOCKWISE)

            out[y1:y2, x1:x2] = cell_rot

    return out

# ----------------------------------------------------------
# Processo principal — igual ao seu
# ----------------------------------------------------------
def processar_todas_pastas():

    pastas_entrada = {
        "entrada3x4": (3, 4),
        "entrada4x3": (4, 3),
        "entrada3x3": (3, 3),
        "entrada4x4": (4, 4)
    }

    Path("saida_gif").mkdir(parents=True, exist_ok=True)

    for pasta, (cols, linhas) in pastas_entrada.items():
        if not os.path.exists(pasta):
            print(f"Pasta {pasta} não encontrada, pulando...")
            continue

        print(f"\nProcessando {pasta} ({cols}x{linhas})...")

        for arq in os.listdir(pasta):
            if not arq.lower().endswith((".png", ".jpg", ".jpeg")):
                continue

            caminho = os.path.join(pasta, arq)
            img = cv2.imread(caminho)
            if img is None:
                print("Erro ao carregar:", arq)
                continue

            # garantir divisibilidade
            h, w = img.shape[:2]
            img = img[: (h//linhas)*linhas, : (w//cols)*cols]

            img_rot = criar_imagem_rotacionada_por_celula(img, cols, linhas)

            base = os.path.splitext(arq)[0]
            nome_gif = os.path.join("saida_gif", f"{base}_{cols}x{linhas}.gif")

            gerar_gif(img, img_rot, nome_gif, cols, linhas)

    print("\nProcessamento concluído!")

if __name__ == "__main__":
    processar_todas_pastas()
