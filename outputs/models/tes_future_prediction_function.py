
import numpy as np

def predict_tes_future(historical_data, params, periods, season_length=12):
    """Prediksi TES untuk periode masa depan"""
    alpha, beta, gamma = params
    n = len(historical_data)

    level = np.mean(historical_data[-season_length:])
    trend = (np.mean(historical_data[-season_length:]) - np.mean(historical_data[-2*season_length:-season_length])) / season_length

    seasonal = []
    for month in range(1, season_length + 1):
        month_data = []
        for i in range(len(historical_data)):
            if (i % season_length) + 1 == month:
                month_data.append(historical_data[i])
        if month_data:
            seasonal.append(np.mean(month_data[-2:]) - level)
        else:
            seasonal.append(0)

    future_pred = []
    for i in range(periods):
        pred = level + trend * (i + 1) + seasonal[i % season_length]
        future_pred.append(pred)

    return np.array(future_pred)
