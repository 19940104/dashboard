APP_0915/
│── app/
│   ├── core/
│   │   ├── config.py
│   │   └── db.py
│   ├── models/
│   │   └── schemas.py
│   ├── routers/
│   │   ├── api.py
│   │   └── dashboard.py
│   ├── services/
│   │   ├── data_service.py
│   │   ├── promo_service.py
│   │   └── stats_service.py
│   ├── static/
│   │   ├── css/app.css
│   │   └── js/app.js
│   ├── templates/
│   │   ├── _base.html
│   │   ├── dashboard.html
│   │   ├── factory.html
│   │   ├── promo.html
│   │   ├── trend.html
│   │   └── weekly.html
│   └── main.py
│
├── data/資料.xlsx          # （可選，當 APP_MODE=excel 時）
├── tests/test_api.py
├── .env
├── .env.example
├── requirements.txt
└── README.md
