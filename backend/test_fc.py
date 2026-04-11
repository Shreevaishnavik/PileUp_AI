import sys
sys.path.insert(0, '/app')
import pandas as pd, numpy as np
from datetime import date, timedelta
from ml.prophet_runner import run_forecast

dates = [date(2024, 10, 1) + timedelta(days=i) for i in range(180)]
df = pd.DataFrame({'sale_date': dates, 'qty_sold': [15 + int(np.random.randint(-3,3)) for _ in dates]})
result = run_forecast('test-shop', 'test-sku', df, pd.DataFrame(), [])
print('Forecast OK! predicted_qty=' + str(result['predicted_qty']) + ' confidence=' + str(result['confidence']))
