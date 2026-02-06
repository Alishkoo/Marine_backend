#!/bin/bash

echo "🌊 Marine Monitoring API Setup"
echo "============================="

# Создать виртуальное окружение
if [ ! -d "venv" ]; then
    echo "📦 Создаю виртуальное окружение..."
    python3 -m venv venv
fi

# Активировать
echo "🔧 Активирую виртуальное окружение..."
source venv/bin/activate

# Установить зависимости
echo "📚 Устанавливаю зависимости..."
pip install -r requirements.txt

# Создать .env если нет
if [ ! -f ".env" ]; then
    echo "⚙️  Создаю .env файл..."
    cp .env.example .env
    echo "⚠️  Отредактируйте .env файл!"
fi

# Запустить базу данных
echo "🐳 Запускаю PostgreSQL..."
docker-compose up -d

echo ""
echo "🎉 Готово!"
echo ""
echo "Запуск сервера:"
echo "  source venv/bin/activate"
echo "  python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload"
echo ""
echo "Документация: http://localhost:8000/docs"