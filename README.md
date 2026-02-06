# Marine Eco-Monitoring API

FastAPI приложение для мониторинга морской экологии с интеграцией Google Earth Engine.

## 🚀 Быстрый старт

### 1. Клонировать репозиторий
```bash
git clone <your-repo-url>
cd DiplomaBackend
```

### 2. Установить зависимости
```bash
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Настроить переменные окружения
```bash
cp .env.example .env
# Отредактируйте .env файл с вашими настройками
```

### 4. Запустить базу данных
```bash
docker-compose up -d
```

### 5. Запустить приложение
```bash
python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

## 📚 API Документация

- **Swagger UI:** http://localhost:8000/docs
- **ReDoc:** http://localhost:8000/redoc

## 🔑 Основные эндпоинты

### Аутентификация
- `POST /auth/register` - Регистрация
- `POST /auth/login` - Вход

### Данные (требуется токен)
- `GET /data/{port}` - Данные мониторинга (aktau/kuryk)
- `GET /forecast/{port}` - Прогноз NDCI
- `GET /images/{port}` - Спутниковые изображения

## ⚙️ Настройка GEE

1. Создайте Service Account в Google Cloud Console
2. Включите Google Earth Engine API
3. Скачайте JSON ключ и положите как `gee-service-key.json`
4. Укажите `GEE_PROJECT_ID` в `.env`

## 🐳 Docker команды

```bash
# Запустить БД
docker-compose up -d

# Остановить БД
docker-compose down

# Логи
docker-compose logs
```

## 🧪 Тестирование

```bash
# Регистрация
curl -X POST "http://localhost:8000/auth/register" \
  -H "Content-Type: application/json" \
  -d '{"username": "test", "email": "test@test.com", "password": "test"}'

# Вход
curl -X POST "http://localhost:8000/auth/login" \
  -H "Content-Type: application/json" \
  -d '{"username": "test", "password": "test"}'
```