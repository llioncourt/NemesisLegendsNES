"""Composição das matrizes de caracteres de objetos em SCREEN 2."""
import numpy as np
from PIL import Image


def tile_image(vram, cells, screen_row, palette, clear_zero=False):
    cells = np.asarray(cells, dtype=np.uint8)
    height, width = cells.shape
    screen_thirds = ((np.arange(height) + screen_row) // 8) % 3
    address = (screen_thirds[:, None, None] * 2048 + cells.astype(int)[:, :, None] * 8 +
               np.arange(8))
    data = np.frombuffer(vram, dtype=np.uint8)
    patterns = np.unpackbits(data[0x2000 + address][:, :, :, None], axis=3)
    colours = data[address][:, :, :, None]
    indices = np.where(patterns, colours >> 4, colours & 15)
    inks = np.asarray([(*rgb, 255 if i else 0) for i, rgb in enumerate(palette)], dtype=np.uint8)
    rgba = inks[indices]
    if clear_zero:
        rgba[cells == 0] = 0
    return Image.fromarray(rgba.transpose(0, 2, 1, 3, 4).reshape(height * 8, width * 8, 4))


def assemble(pieces, transparent_tile=None):
    """Peças na ordem de pintura. A origem resultante é medida em tiles."""
    left = min(x for x, y, grid in pieces)
    top = min(y for x, y, grid in pieces)
    right = max(x + grid.shape[1] for x, y, grid in pieces)
    bottom = max(y + grid.shape[0] for x, y, grid in pieces)
    result = np.zeros((bottom-top, right-left), np.uint8)
    for x, y, grid in pieces:
        patch = result[y-top:y-top+grid.shape[0], x-left:x-left+grid.shape[1]]
        if transparent_tile is None:
            patch[:] = grid
        else:
            np.copyto(patch, grid, where=grid != transparent_tile)
    return result, (left, top)

