"""Estimativa exploratória por Otsu sobre o logaritmo da acumulação D8."""
import numpy as np


def thresholds(accumulation, order, receiver, *, preset=None):
    # Um trecho precisa de ao menos uma célula com receptor a jusante.
    usable = order[receiver[order] >= 0]
    if not usable.size:
        raise ValueError("O MDE não contém conexão de fluxo entre células válidas.")
    upper = int(accumulation[usable].max())
    if preset is not None:
        return min(preset, upper), upper
    if upper == 1:
        return 1, 1

    values, counts = np.unique(accumulation[order], return_counts=True)
    weight = np.cumsum(counts, dtype=np.float64)
    moment = np.cumsum(counts * np.log(values), dtype=np.float64)
    low = weight[:-1]
    high = weight[-1] - low
    mean_low = moment[:-1] / low
    mean_high = (moment[-1] - moment[:-1]) / high
    variance = low * high * (mean_low - mean_high) ** 2
    # O limiar é o menor valor observado na classe de maior acumulação.
    return min(upper, int(values[1 + np.argmax(variance)])), upper
