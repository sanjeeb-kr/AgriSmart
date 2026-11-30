# Mandi Price Prediction: ML Model Performance & Limitations

## Overview
- **Architecture**: 7 Direct Multi-Horizon Regressors (Horizons 1 to 7 days).
- **Algorithm**: XGBoost Regressor (outperformed Random Forest).
- **Target**: log(Price_(t+h) / Price_t).
- **Evaluation on 2025 Test**:
  - XGBoost Horizon 7 WAPE: 19.18%
  - Baseline (Last Price) WAPE: 12.54%
  - Baseline (7-Day Rolling Mean) WAPE: 12.61%

## Supported Commodities Summary
| Commodity | Model WAPE (h=7) | Baseline WAPE | Supported? | Typical Error |
|:---|:---:|:---:|:---:|:---:|
| Onion | 14.35% | 10.18% | NO | 6.8% |
| Potato | 19.00% | 9.33% | NO | 6.1% |
| Tomato | 22.74% | 19.01% | NO | 12.9% |
| Brinjal | 22.03% | 17.51% | NO | 11.2% |
| Green Chilli | 16.27% | 14.75% | NO | 9.4% |
| Wheat | 3.45% | 2.85% | NO | 2.2% |
| Bhindi (Ladies Finger) | 21.02% | 17.67% | NO | 12.0% |
| Cauliflower | 28.46% | 19.67% | NO | 12.9% |
| Cabbage | 28.06% | 15.78% | NO | 10.7% |
| Cucumbar (Kheera) | 20.22% | 16.84% | NO | 11.4% |
| Garlic | 19.54% | 12.81% | NO | 7.8% |
| Ginger (Green) | 17.38% | 10.66% | NO | 5.8% |
| Paddy (Dhan) (Common) | 5.85% | 4.73% | NO | 2.0% |
| Carrot | 22.42% | 13.61% | NO | 10.2% |
| Bitter Gourd | 19.55% | 14.62% | NO | 10.0% |
| Bottle Gourd | 22.78% | 17.27% | NO | 10.0% |
| Apple | 19.90% | 9.64% | NO | 5.4% |
| Banana | 15.97% | 8.19% | NO | 4.0% |
| Raddish | 29.39% | 15.21% | NO | 10.5% |
| Capsicum | 21.91% | 15.90% | NO | 10.3% |
| Pumpkin | 16.19% | 13.33% | NO | 8.1% |
| Beans | 33.09% | 20.02% | NO | 14.5% |
| Lemon | 20.54% | 12.92% | NO | 9.0% |
| Peas Wet | 24.40% | 25.07% | NO | 16.9% |
| Guava | 18.29% | 11.77% | NO | 8.3% |

## Limitations
1. Wholesale prices reflect APMC transactions; individual local village retail prices may deviate.
2. Forecasts are disabled when recent observations are missing or when commodity volatility renders predictions unreliable.
