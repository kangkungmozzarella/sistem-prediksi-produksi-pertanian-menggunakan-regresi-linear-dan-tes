
import numpy as np

def triple_exponential_smoothing(data, alpha=0.3, beta=0.3, gamma=0.3, season_length=12):
    """
    Implementasi Triple Exponential Smoothing
    """
    n = len(data)
    result = np.zeros(n)

    # Inisialisasi
    level = np.mean(data[:season_length])
    trend = (np.mean(data[season_length:2*season_length]) - np.mean(data[:season_length])) / season_length

    # Inisialisasi seasonal dengan array, bukan list
    seasonal = np.zeros(n)
    for i in range(season_length):
        seasonal[i] = data[i] - level

    # Smoothing
    for i in range(n):
        if i < season_length:
            result[i] = level + trend * (i + 1) + seasonal[i]
        else:
            # Update level
            old_level = level
            level = alpha * (data[i] - seasonal[i - season_length]) + (1 - alpha) * (level + trend)

            # Update trend
            trend = beta * (level - old_level) + (1 - beta) * trend

            # Update seasonal
            seasonal[i] = gamma * (data[i] - level) + (1 - gamma) * seasonal[i - season_length]

            # Forecast
            result[i] = level + trend + seasonal[i % season_length]

    return result
