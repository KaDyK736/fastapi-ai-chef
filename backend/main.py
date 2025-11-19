import asyncio
from typing import List
from fastapi import FastAPI, File, HTTPException, Body, status, Request, Form,UploadFile
from fastapi.responses import JSONResponse, HTMLResponse
from fastapi.encoders import jsonable_encoder
from fastapi.responses import FileResponse
from fastapi.responses import RedirectResponse, PlainTextResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from pathlib import Path

import httpx


from pydantic import BaseModel

import sqlite3;

from itsdangerous import URLSafeTimedSerializer
import os

from fastapi.middleware.cors import CORSMiddleware



# Секретный ключ (в реальном проекте храните в переменных окружения!)
SECRET_KEY = os.getenv("SECRET_KEY", "your-secret-key-here")
serializer = URLSafeTimedSerializer(SECRET_KEY)

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # или список доверенных доменов
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Подключаем шаблоны
templates = Jinja2Templates(directory="../public")

# Подключаем статические файлы (CSS, JS, изображения и т.д.)
app.mount("/static", StaticFiles(directory="../public"), name="static")

app.mount("/uploads", StaticFiles(directory="../public/uploads"), name="uploads")

# авторизация
# авторизация
@app.get("/", response_class=HTMLResponse)
async def get_form(request: Request, error: str = None):
    return templates.TemplateResponse("auth.html", {"request": request, "error": error})

@app.post("/auth")
async def handle_form(request: Request, email: str = Form(...), password: str = Form(...)):
    con = sqlite3.connect("../bd/my_database.db")
    cursor = con.cursor()

    # Ищем пользователя по email
    cursor.execute("SELECT id_user, password FROM User WHERE email = ?", (email,))
    result = cursor.fetchone()
    
    con.close()

    if result is None:
        # Пользователь не найден
        return templates.TemplateResponse("auth.html", {
            "request": request,
            "error": "Пользователь с таким email не найден",
            "email": email  # Сохраняем введенный email для удобства
        })
    
    if result[1] != password:
        # Неверный пароль
        return templates.TemplateResponse("auth.html", {
            "request": request,
            "error": "Неверный пароль",
            "email": email  # Сохраняем введенный email для удобства
        })

    # Успешная авторизация
    print(f"Успешная авторизация для пользователя {result[0]}")
    
    # Создаём подписанную cookie с user_id
    session_data = serializer.dumps(result[0])

    response = RedirectResponse(url="/result", status_code=303)
    response.set_cookie(key="session", value=session_data, httponly=True, max_age=3600)  # 1 час
    return response


# Регистрация
@app.get("/registration", response_class=HTMLResponse)
async def get_form(request: Request):
    return templates.TemplateResponse("reg.html", {"request": request})


@app.post("/reg")
async def handle_form(name: str = Form(...), email: str = Form(...),password: str = Form(...)):
    data = (email, name, password)

    con = sqlite3.connect("../bd/my_database.db")
    cursor = con.cursor()

    # добавляем строку в таблицу User
    cursor.execute("INSERT INTO User (email, login, password) VALUES (?, ?, ?)", data)
    # выполняем транзакцию
    con.commit() 
    cursor.execute("select id_user, password from User where email = (?)", (email,))
    result = cursor.fetchone()
    con.close()

    # Автоматическая авторизация после регистрации
    session_data = serializer.dumps(result[0])
    response = RedirectResponse(url="/result", status_code=303)
    response.set_cookie(key="session", value=session_data, httponly=True, max_age=3600)
    return response


def get_current_user(request: Request):
    session_cookie = request.cookies.get("session")
    if not session_cookie:
        return None
    try:
        id_user = serializer.loads(session_cookie, max_age=3600)
        return id_user
    except Exception:
        return None

#Главная страница
# Заранее заготовленные продукты и рецепты для теста
products_by_file = {
    "1.jpg": ["сыр", "перец", "броколи", "курица"],
    "2.jpg": ["сыр", "творог", "яйца", "молоко"],
    "3.jpg": ["орехи", "рыба", "яйца", "авокадо", "грибы", "яблоки"],
}

recipes_by_file = {
    "1.jpg": [
        {
            "title": "Курица с брокколи и сыром",
            "steps": "Нарежьте курицу и брокколи. Обжарьте на сковороде. Добавьте сыр, томите 15 минут."
        },
        {
            "title": "Перец, фаршированный сыром и курицей",
            "steps": "Разрежьте перец, удалите семена. Начините смесью курицы и сыра. Запеките 20 минут."
        },
        {
            "title": "Запеканка из брокколи с курицей и сыром",
            "steps": "Смешайте брокколи, курицу и сыр. Запекайте в духовке при 180°C 30 минут."
        }
    ],
    "2.jpg": [
        {
            "title": "Омлет с творогом и сыром",
            "steps": "1. Взбейте яйца с молоком.\n2. Добавьте творог и натёртый сыр.\n3. Вылейте смесь на сковороду.\n4. Готовьте под крышкой до готовности."
        },
        {
            "title": "Запечённые яйца с молоком и творогом",
            "steps": "1. В миску выложите яйца и творог.\n2. Залейте молоком.\n3. Запекайте в духовке 20 минут при 180°C."
        },
        {
            "title": "Творожная запеканка с молоком и яйцами",
            "steps": "1. Смешайте творог, яйца и молоко.\n2. Переложите в форму.\n3. Запекайте 35 минут при 180°C."
        }
    ],
    "3.jpg": [
        {
            "title": "Рыба с авокадо и орехами",
            "steps": "1. Обжарьте филе рыбы до готовности.\n2. Нарежьте авокадо кубиками.\n3. Посыпьте рыбу орехами и авокадо.\n4. Подавайте с зеленью."
        },
        {
            "title": "Яичница с грибами и яблоками",
            "steps": "1. Нарежьте грибы и яблоки.\n2. Обжарьте грибы на сковороде.\n3. Добавьте яблоки и яйца.\n4. Жарьте до готовности яиц."
        },
        {
            "title": "Салат с рыбой, орехами и авокадо",
            "steps": "1. Смешайте рыбу, орехи и нарезанное авокадо.\n2. Заправьте салат соусом по вкусу.\n3. Подавайте охлаждённым."
        }
    ],
}

@app.get("/result", response_class=HTMLResponse)
async def show_result(request: Request):
    return templates.TemplateResponse("main.html", {"request": request})

@app.post("/test-vlm", response_class=RedirectResponse)
async def test_vlm(file: UploadFile):
    if not file.filename.lower().endswith((".jpg", ".jpeg", ".png")):
        raise HTTPException(status_code=400, detail="Файл должен быть изображением (jpg/png)")

    save_path = Path(f"./public/uploads/{file.filename}")
    save_path.parent.mkdir(parents=True, exist_ok=True)

    with open(save_path, "wb") as f:
        f.write(await file.read())

    # Перенаправляем на страницу с результатами, передаём имя файла
    return RedirectResponse(url=f"/results/{file.filename}", status_code=status.HTTP_303_SEE_OTHER)


# Профиль
@app.get("/profile", response_class=HTMLResponse)
async def get_form(request: Request):
    id_user = get_current_user(request)

    con = sqlite3.connect("../bd/my_database.db")
    cursor = con.cursor()

    
    # Данные пользователя
    cursor.execute("SELECT email, login, preferences_time, preferences_difficulty, preferences_calorie FROM User WHERE id_user = ?", (id_user,))
    user_data = cursor.fetchone()
    email, login, preferences_time, preferences_difficulty, preferences_calorie = user_data

    # Получаем все опции для селекторов
    cursor.execute("SELECT id_cooking_time, title FROM CookingTime")
    cooking_times = cursor.fetchall()

    cursor.execute("SELECT id_difficulty, title FROM Difficulty")
    difficulties = cursor.fetchall()

    cursor.execute("SELECT id_calorie_content, title FROM CalorieContent")
    calorie_contents = cursor.fetchall()

    # Получение запрещённых продуктов (ДОБАВЛЕНО В GET ЗАПРОС)
    cursor.execute("""
        SELECT p.title 
        FROM ProductsInProhibited pip 
        JOIN Product p ON pip.id_product = p.id_product
        WHERE pip.id_user = ?
    """, (id_user,))
    forbidden_products = [row[0] for row in cursor.fetchall()]
    
    con.close()

    return templates.TemplateResponse("profile.html", {
        "request": request,
        "email": email,
        "login": login,
        "cooking_times": cooking_times,
        "difficulties": difficulties,
        "calorie_contents": calorie_contents,
        "current_preferences": {
            "preferences_time": preferences_time,
            "preferences_difficulty": preferences_difficulty,
            "preferences_calorie": preferences_calorie
        },
        "forbidden_products": forbidden_products  # ДОБАВЛЕНО ЭТО
    })

# Добавление запрещённого продукта
@app.post("/profile/forbidden")
async def add_forbidden_product(request: Request, product_title: str = Form(...)):
    id_user = get_current_user(request)
    con = sqlite3.connect("../bd/my_database.db")
    cursor = con.cursor()

    # Проверяем есть ли продукт в базе
    cursor.execute("SELECT id_product FROM Product WHERE title = ?", (product_title,))
    row = cursor.fetchone()

    if row:
        id_product = row[0]
    else:
        # Добавляем новый продукт
        cursor.execute("INSERT INTO Product (title) VALUES (?)", (product_title,))
        con.commit()
        id_product = cursor.lastrowid

    # Добавляем запись в запрещённые продукты пользователя, если ещё нет
    cursor.execute("SELECT 1 FROM ProductsInProhibited WHERE id_user = ? AND id_product = ?", (id_user, id_product))
    exists = cursor.fetchone()
    if not exists:
        cursor.execute("INSERT INTO ProductsInProhibited (id_user, id_product) VALUES (?, ?)", (id_user, id_product))
        con.commit()

    # ПОСЛЕ ДОБАВЛЕНИЯ ПРОДУКТА ПЕРЕЗАГРУЖАЕМ СТРАНИЦУ
    return RedirectResponse(url="/profile", status_code=303)

# Удаление запрещённого продукта (ДОБАВЛЕНО)
@app.post("/profile/forbidden/remove")
async def remove_forbidden_product(request: Request, product_title: str = Form(...)):
    id_user = get_current_user(request)
    con = sqlite3.connect("../bd/my_database.db")
    cursor = con.cursor()

    # Находим id продукта
    cursor.execute("SELECT id_product FROM Product WHERE title = ?", (product_title,))
    row = cursor.fetchone()
    
    if row:
        id_product = row[0]
        # Удаляем из запрещённых
        cursor.execute("DELETE FROM ProductsInProhibited WHERE id_user = ? AND id_product = ?", (id_user, id_product))
        con.commit()

    con.close()
    return RedirectResponse(url="/profile", status_code=303)

@app.post("/profile/preferences")
async def save_preferences(
    request: Request,
    preferences_time: int = Form(...),
    preferences_difficulty: int = Form(...),
    preferences_calorie: int = Form(...)
):
    id_user = get_current_user(request)
    con = sqlite3.connect("../bd/my_database.db")
    cursor = con.cursor()

    cursor.execute("""
        UPDATE User SET preferences_time = ?, preferences_difficulty = ?, preferences_calorie = ?
        WHERE id_user = ?
    """, (preferences_time, preferences_difficulty, preferences_calorie, id_user))
    con.commit()

    # После сохранения предпочтений тоже перезагружаем страницу
    return RedirectResponse(url="/profile", status_code=303)

#результат
@app.get("/results/{filename}", response_class=HTMLResponse)
async def results(request: Request, filename: str):
    filename = filename.lower()

    # Получаем оригинальные продукты и рецепты
    original_products = products_by_file.get(filename, ["Нет данных для этого файла"])
    original_recipes = recipes_by_file.get(filename, [])

    # Получаем ID пользователя и его запрещенные продукты
    id_user = get_current_user(request)
    forbidden_products = []
    
    if id_user:
        con = sqlite3.connect("../bd/my_database.db")
        cursor = con.cursor()
        cursor.execute("""
            SELECT p.title 
            FROM ProductsInProhibited pip 
            JOIN Product p ON pip.id_product = p.id_product
            WHERE pip.id_user = ?
        """, (id_user,))
        forbidden_products = [row[0].lower() for row in cursor.fetchall()]
        con.close()

    # Фильтруем продукты
    filtered_products = []
    removed_products = []
    
    for product in original_products:
        if product == "Нет данных для этого файла":
            filtered_products.append(product)
            continue
            
        product_lower = product.lower()
        is_forbidden = False
        
        # Проверяем, является ли продукт запрещенным
        for forbidden in forbidden_products:
            # Прямое совпадение или частичное вхождение
            if (forbidden == product_lower or 
                forbidden in product_lower or 
                product_lower in forbidden):
                is_forbidden = True
                break
        
        if not is_forbidden:
            filtered_products.append(product)
        else:
            removed_products.append(product)

    # Фильтруем рецепты, убирая те, которые содержат запрещенные продукты
    filtered_recipes = []
    if forbidden_products and id_user:
        for recipe in original_recipes:
            # Проверяем, содержит ли рецепт запрещенные продукты в названии или шагах
            recipe_text = (recipe.get("title", "") + " " + recipe.get("steps", "")).lower()
            contains_forbidden = any(forbidden in recipe_text for forbidden in forbidden_products)
            
            if not contains_forbidden:
                filtered_recipes.append(recipe)
    else:
        # Если нет запрещенных продуктов или пользователь не авторизован, показываем все рецепты
        filtered_recipes = original_recipes

    return templates.TemplateResponse("recipes.html", {
        "request": request,
        "filename": filename,
        "products": filtered_products,
        "recipes": filtered_recipes,
        "removed_products": removed_products,
        "has_removed_products": len(removed_products) > 0
    })
'''
@app.post("/complete-recipe/{filename}")
async def complete_recipe(filename: str, request: Request):
    form = await request.form()
    id_user = get_current_user(request)
    if not id_user:
        raise HTTPException(status_code=401, detail="Unauthorized")

    # Получаем отфильтрованные рецепты для данного файла (уже без запрещенных)
    recipes = recipes_by_file.get(filename.lower(), [])
    
    # Но нам нужно получить оригинальные рецепты для проверки выполнения
    # или использовать те же, что отображались пользователю
    completed_recipe_indexes = set()

    # Определяем, какие рецепты пользователь выполнил, проверяя все steps
    for i, recipe in enumerate(recipes):
        steps_count = len(recipe["steps"].split("\n"))
        selected_steps = form.getlist(f"completed_steps_{i}")
        if len(selected_steps) == steps_count:
            completed_recipe_indexes.add(i)

    con = sqlite3.connect("../bd/my_database.db")
    cursor = con.cursor()

    for i in completed_recipe_indexes:
        recipe = recipes[i]
        # Проверяем есть ли рецепт в таблице Recipes
        cursor.execute("SELECT id_recipes FROM Recipes WHERE title=?", (recipe["title"],))
        row = cursor.fetchone()

        if row:
            id_recipes = row[0]
        else:
            # Если рецепта нет, добавляем
            cursor.execute(
                "INSERT INTO Recipes (title, description, id_cooking_time, id_difficulty, id_calorie_content) VALUES (?, ?, ?, ?, ?)",
                (recipe["title"], recipe.get("steps", ""), None, None, None)
            )
            id_recipes = cursor.lastrowid

        # Добавляем запись в историю выполнения
        cursor.execute(
            "INSERT INTO History (id_user, id_recipes, favorite, done) VALUES (?, ?, ?, ?)",
            (id_user, id_recipes, 0, 1)
        )

    con.commit()
    con.close()

    return RedirectResponse(url=f"/results/{filename}", status_code=303)
'''
#история
@app.get("/history", response_class=HTMLResponse)
async def get_history(request: Request):
    id_user = get_current_user(request)
    if not id_user:
        raise HTTPException(status_code=401, detail="Unauthorized")

    con = sqlite3.connect("../bd/my_database.db")
    cursor = con.cursor()

    cursor.execute("""
        SELECT h.id_history, r.title, r.description, h.favorite
        FROM History h
        JOIN Recipes r ON h.id_recipes = r.id_recipes
        WHERE h.id_user = ? AND h.done = 1
        ORDER BY h.id_history DESC
    """, (id_user,))
    rows = cursor.fetchall()
    con.close()

    history = [{"id_history": row[0], "title": row[1], "description": row[2], "favorite": row[3]} for row in rows]


    return templates.TemplateResponse("history.html", {"request": request, "history": history})


@app.post("/history/favorite/{id_history}")
async def toggle_favorite(id_history: int, request: Request):
    id_user = get_current_user(request)
    if not id_user:
        raise HTTPException(status_code=401, detail="Unauthorized")

    con = sqlite3.connect("../bd/my_database.db")
    cursor = con.cursor()

    # Проверяем, кому принадлежит запись
    cursor.execute("SELECT id_user, favorite FROM History WHERE id_history = ?", (id_history,))
    row = cursor.fetchone()
    if not row or row[0] != id_user:
        con.close()
        raise HTTPException(status_code=403, detail="Forbidden")

    current_fav = row[1]
    new_fav = 0 if current_fav else 1
    cursor.execute("UPDATE History SET favorite = ? WHERE id_history = ?", (new_fav, id_history))

    con.commit()
    con.close()

    # Перенаправляем обратно на страницу истории
    return RedirectResponse(url="/history", status_code=303)

#избранное
@app.get("/favorite", response_class=HTMLResponse)
async def get_favorites(request: Request):
    id_user = get_current_user(request)
    if not id_user:
        raise HTTPException(status_code=401, detail="Unauthorized")

    con = sqlite3.connect("../bd/my_database.db")
    cursor = con.cursor()

    cursor.execute("""
        SELECT h.id_history, r.title, r.description
        FROM History h
        JOIN Recipes r ON h.id_recipes = r.id_recipes
        WHERE h.id_user = ? AND h.favorite = 1
        ORDER BY h.id_history DESC
    """, (id_user,))
    rows = cursor.fetchall()
    con.close()

    favorites = [{"id_history": row[0], "title": row[1], "description": row[2]} for row in rows]

    return templates.TemplateResponse("favorite.html", {"request": request, "favorites": favorites})


@app.post("/favorite/remove/{id_history}")
async def remove_favorite(id_history: int, request: Request):
    id_user = get_current_user(request)
    if not id_user:
        raise HTTPException(status_code=401, detail="Unauthorized")

    con = sqlite3.connect("../bd/my_database.db")
    cursor = con.cursor()

    # Проверяем, что запись принадлежит пользователю
    cursor.execute("SELECT id_user FROM History WHERE id_history = ?", (id_history,))
    row = cursor.fetchone()
    if not row or row[0] != id_user:
        con.close()
        raise HTTPException(status_code=403, detail="Forbidden")

    # Снимаем отметку избранного
    cursor.execute("UPDATE History SET favorite = 0 WHERE id_history = ?", (id_history,))

    con.commit()
    con.close()

    return RedirectResponse(url="/favorite", status_code=303)



# отправка на другой сервер
# URL целевого сервера
REMOTE_URL = "http://127.0.0.1:8001/test-vlm"
TASK_RESULT_URL = "http://127.0.0.1:8001/task-result/"
COOK_FROM_IMAGE_URL = "http://127.0.0.1:8001/cook-from-image/"

# Путь к базе данных
DB_PATH = "../bd/my_database.db"

def get_forbidden_products(user_id: int) -> List[str]:
    """
    Получает список запрещенных продуктов для пользователя из базы данных.
    """
    if not user_id:
        return []
    
    try:
        # Проверяем существование файла базы данных
        if not os.path.exists(DB_PATH):
            print(f"⚠️ База данных не найдена по пути: {DB_PATH}")
            return []
        
        con = sqlite3.connect(DB_PATH)
        cursor = con.cursor()
        
        cursor.execute("""
            SELECT p.title 
            FROM ProductsInProhibited pip 
            JOIN Product p ON pip.id_product = p.id_product
            WHERE pip.id_user = ?
        """, (user_id,))
        
        forbidden_products = [row[0].lower() for row in cursor.fetchall()]
        con.close()
        
        print(f"🔍 Для пользователя {user_id} найдено запрещенных продуктов: {len(forbidden_products)}")
        if forbidden_products:
            print(f"🚫 Запрещенные продукты: {', '.join(forbidden_products)}")
        
        return forbidden_products
        
    except sqlite3.Error as e:
        print(f"❌ Ошибка базы данных: {e}")
        return []
    except Exception as e:
        print(f"❌ Неожиданная ошибка при получении запрещенных продуктов: {e}")
        return []

def filter_ingredients_by_forbidden(ingredients: List[str], forbidden_products: List[str]) -> List[str]:
    """
    Фильтрует ингредиенты, исключая запрещенные продукты.
    """
    if not forbidden_products:
        return ingredients
    
    filtered_ingredients = []
    removed_ingredients = []
    
    for ingredient in ingredients:
        ingredient_lower = ingredient.lower()
        # Проверяем, содержится ли запрещенный продукт в названии ингредиента
        is_forbidden = any(forbidden_product in ingredient_lower for forbidden_product in forbidden_products)
        
        if not is_forbidden:
            filtered_ingredients.append(ingredient)
        else:
            removed_ingredients.append(ingredient)
    
    if removed_ingredients:
        print(f"🚫 Удалены запрещенные ингредиенты: {', '.join(removed_ingredients)}")
    
    return filtered_ingredients

# Страница загрузки файла
@app.get("/upload", response_class=HTMLResponse)
async def get_upload_form(request: Request):
    return templates.TemplateResponse("upload.html", {"request": request})

# Первый запрос - отправка файла и получение task_id
@app.post("/start-processing")
async def start_processing(request: Request, file: UploadFile = File(...)):
    # Проверка типа файла
    if not file.filename.lower().endswith((".jpg", ".jpeg", ".png")):
        raise HTTPException(status_code=400, detail="Файл должен быть изображением (jpg/jpeg/png)")
    
    contents = await file.read()
    try:
        async with httpx.AsyncClient() as client:
            files = {'file': (file.filename, contents, file.content_type)}
            response = await client.post(REMOTE_URL, files=files)

        if response.status_code == 200:
            task_data = response.json()
            task_id = task_data.get("task_id")
            status = task_data.get("status", "queued")
            
            if not task_id:
                raise HTTPException(status_code=500, detail="Не получен task_id")
            
            return {
                "task_id": task_id, 
                "status": status,
                "message": "Задача поставлена в очередь на обработку"
            }
        else:
            error_detail = "Ошибка удаленного сервера"
            try:
                error_data = response.json()
                error_detail = error_data.get("detail", error_detail)
            except:
                pass
            raise HTTPException(status_code=response.status_code, detail=error_detail)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка запроса: {str(e)}")

# Второй запрос - получение результата по task_id
@app.get("/get-result/{task_id}")
async def get_result(request: Request, task_id: str):
    if not task_id:
        raise HTTPException(status_code=400, detail="task_id обязателен")
    
    print(f"🔧 Проверка статуса для task_id: {task_id}")
    
    try:
        async with httpx.AsyncClient() as client:
            # GET запрос с task_id в path
            url = f"{TASK_RESULT_URL}{task_id}"
            print(f"🔧 Запрос к URL: {url}")
            
            result_response = await client.get(url)
            print(f"🔧 Ответ от сервера: статус {result_response.status_code}")
            
            if result_response.status_code == 200:
                result_data = result_response.json()
                print(f"🔧 Данные ответа: {result_data}")
                
                status = result_data.get("status")
                
                if status == "done":
                    # Обрабатываем новую структуру данных
                    ingredients_data = result_data.get("ingredients", {})
                    print(f"🔧 Сырые данные ингредиентов: {ingredients_data}")
                    
                    # Если ingredients - это объект с ключом "ingredients"
                    if isinstance(ingredients_data, dict) and "ingredients" in ingredients_data:
                        ingredients_list = ingredients_data["ingredients"]
                        # Извлекаем названия ингредиентов из объектов
                        ingredients = [ingredient.get("name", "") for ingredient in ingredients_list if ingredient.get("name")]
                    # Если ingredients - это простой массив строк (старая структура)
                    elif isinstance(ingredients_data, list):
                        ingredients = ingredients_data
                    else:
                        ingredients = []
                    
                    # Получаем запрещенные продукты пользователя и фильтруем ингредиенты
                    user_id = get_current_user(request)
                    forbidden_products = get_forbidden_products(user_id)
                    
                    if forbidden_products:
                        original_count = len(ingredients)
                        ingredients = filter_ingredients_by_forbidden(ingredients, forbidden_products)
                        filtered_count = len(ingredients)
                        
                        if filtered_count < original_count:
                            print(f"🔧 Отфильтровано ингредиентов: {original_count} -> {filtered_count}")
                    
                    print(f"🔧 Обработанные ингредиенты: {ingredients}")
                    
                    return {
                        "status": "done", 
                        "ingredients": ingredients,
                        "raw_ingredients": ingredients_data,
                        "forbidden_products_removed": forbidden_products if forbidden_products else [],
                        "task_id": task_id
                    }
                    
                elif status == "processing":
                    print("⏳ Задача все еще обрабатывается")
                    return {
                        "status": "processing",
                        "task_id": task_id,
                        "message": "Задача все еще обрабатывается"
                    }
                    
                elif status == "error":
                    error_msg = result_data.get("error", "Неизвестная ошибка")
                    print(f"❌ Ошибка обработки: {error_msg}")
                    return {
                        "status": "error",
                        "task_id": task_id,
                        "error": error_msg
                    }
                    
                else:
                    print(f"⚠️ Неизвестный статус: {status}")
                    return {
                        "status": status,
                        "task_id": task_id,
                        "data": result_data
                    }
                    
            else:
                error_detail = "Ошибка при получении результата задачи"
                try:
                    error_data = result_response.json()
                    error_detail = error_data.get("detail", error_detail)
                    print(f"❌ Ошибка от сервера: {error_detail}")
                except:
                    print(f"❌ Ошибка HTTP: {result_response.status_code}")
                    pass
                    
                raise HTTPException(
                    status_code=result_response.status_code, 
                    detail=error_detail
                )
                
    except Exception as e:
        print(f"💥 Ошибка в get_result: {str(e)}")
        import traceback
        print(f"💥 Traceback: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"Ошибка запроса: {str(e)}")

# Третий запрос - генерация рецептов с расширенными параметрами
@app.post("/generate-recipes/{task_id}")
async def generate_recipes(
    request: Request,
    task_id: str,
    dietary: str = Form("нет"),
    user_feedback: str = Form("нет"),
    preferred_calorie_level: str = Form("нет"),
    preferred_cooking_time: str = Form("нет"),
    preferred_difficulty: str = Form("нет"),
    existing_recipes: str = Form("нет")
):
    if not task_id:
        raise HTTPException(status_code=400, detail="task_id обязателен")
    
    print(f"🔧 Начало генерации рецептов для task_id: {task_id}")
    
    # Получаем запрещенные продукты пользователя
    user_id = get_current_user(request)
    forbidden_products = get_forbidden_products(user_id)
    
    if forbidden_products:
        print(f"🚫 Учитываем запрещенные продукты пользователя: {', '.join(forbidden_products)}")
        # Добавляем запрещенные продукты в feedback для учета при генерации
        if user_feedback and user_feedback != "нет":
            user_feedback += f". Исключить: {', '.join(forbidden_products)}"
        else:
            user_feedback = f"Исключить: {', '.join(forbidden_products)}"
    
    max_retries = 5
    base_retry_delay = 10
    
    for attempt in range(max_retries):
        try:
            async with httpx.AsyncClient() as client:
                data = {
                    "dietary": dietary,
                    "user_feedback": user_feedback,
                    "preferred_calorie_level": preferred_calorie_level,
                    "preferred_cooking_time": preferred_cooking_time,
                    "preferred_difficulty": preferred_difficulty,
                    "existing_recipes": existing_recipes
                }
                
                print(f"🔧 Попытка {attempt + 1}/{max_retries}")
                print(f"🔧 Данные запроса: {data}")
                
                response = await client.post(
                    f"{COOK_FROM_IMAGE_URL}{task_id}",
                    data=data,
                    timeout=60.0
                )
                
                print(f"🔧 Получен ответ: статус {response.status_code}")
                
                if response.status_code == 200:
                    result_data = response.json()
                    print(f"🔧 Успешный ответ получен")
                    
                    # Обрабатываем ингредиенты из ответа
                    ingredients_data = result_data.get("ingredients", {})
                    
                    if isinstance(ingredients_data, dict) and "ingredients" in ingredients_data:
                        ingredients_list = ingredients_data["ingredients"]
                        ingredients = [ingredient.get("name", "") for ingredient in ingredients_list if ingredient.get("name")]
                    elif isinstance(ingredients_data, list):
                        ingredients = ingredients_data
                    else:
                        ingredients = []
                    
                    return {
                        "ingredients": ingredients,
                        "raw_ingredients": ingredients_data,
                        "recipes": result_data.get("recipes", []),
                        "feedback_used": result_data.get("feedback_used", ""),
                        "preferred_calorie_level": result_data.get("preferred_calorie_level", ""),
                        "preferred_cooking_time": result_data.get("preferred_cooking_time", ""),
                        "preferred_difficulty": result_data.get("preferred_difficulty", ""),
                        "excluded_recipes": result_data.get("excluded_recipes", ""),
                        "saved_to": result_data.get("saved_to", ""),
                        "forbidden_products_considered": forbidden_products if forbidden_products else [],
                        "task_id": task_id
                    }
                    
                elif response.status_code == 429:
                    wait_time = base_retry_delay * (2 ** attempt)
                    print(f"⚠️ Превышен лимит запросов к Mistral API. Ждем {wait_time} секунд...")
                    
                    if attempt < max_retries - 1:
                        print(f"⏳ Повторная попытка через {wait_time} секунд...")
                        await asyncio.sleep(wait_time)
                        continue
                    else:
                        error_msg = "Превышен лимит запросов к AI-сервису. Пожалуйста, подождите несколько минут."
                        print(f"❌ {error_msg}")
                        raise HTTPException(status_code=429, detail=error_msg)
                        
                else:
                    try:
                        error_data = response.json()
                        error_detail = error_data.get("detail", f"HTTP {response.status_code}")
                    except:
                        error_detail = f"HTTP {response.status_code}"
                    
                    raise HTTPException(
                        status_code=response.status_code, 
                        detail=f"Ошибка при генерации рецептов: {error_detail}"
                    )
                    
        except httpx.TimeoutException as e:
            print(f"⏰ Таймаут при попытке {attempt + 1}")
            if attempt < max_retries - 1:
                wait_time = base_retry_delay * (attempt + 1)
                await asyncio.sleep(wait_time)
                continue
            raise HTTPException(status_code=504, detail="Таймаут при подключении к серверу")
            
        except Exception as e:
            print(f"💥 Ошибка при попытке {attempt + 1}: {str(e)}")
            if attempt < max_retries - 1:
                wait_time = base_retry_delay * (attempt + 1)
                await asyncio.sleep(wait_time)
                continue
            raise HTTPException(status_code=500, detail=f"Ошибка запроса: {str(e)}")
    
    raise HTTPException(status_code=500, detail="Не удалось выполнить запрос после нескольких попыток")

# Дополнительный endpoint для получения информации о запрещенных продуктах
@app.get("/user/forbidden-products")
async def get_user_forbidden_products(request: Request):
    """
    Возвращает список запрещенных продуктов для текущего пользователя.
    """
    user_id = get_current_user(request)
    if not user_id:
        return {"error": "Пользователь не авторизован"}
    
    forbidden_products = get_forbidden_products(user_id)
    
    return {
        "user_id": user_id,
        "forbidden_products": forbidden_products,
        "count": len(forbidden_products)
    }

# Новый endpoint для завершения рецепта и сохранения в историю
@app.post("/complete-recipe/{task_id}")
async def complete_recipe(task_id: str, request: Request):
    """
    Сохраняет завершенные рецепты в историю пользователя
    """
    try:
        form = await request.form()
        user_id = get_current_user(request)
        
        if not user_id:
            raise HTTPException(status_code=401, detail="Пользователь не авторизован")

        print(f"🔧 Сохранение завершенных рецептов для пользователя {user_id}, task_id: {task_id}")
        
        # Получаем данные о рецептах из JSON файла
        recipes_path = Path(f"./recipes/{task_id}_recipes.json")
        if not recipes_path.exists():
            raise HTTPException(status_code=404, detail="Файл с рецептами не найден")

        with open(recipes_path, "r", encoding="utf-8") as f:
            recipes_data = json.load(f)

        recipes = recipes_data.get("recipes", [])
        completed_recipe_indexes = set()

        # Определяем, какие рецепты пользователь выполнил, проверяя все steps
        for i, recipe in enumerate(recipes):
            steps_count = len(recipe.get("steps", []))
            if steps_count == 0:
                continue
                
            selected_steps = form.getlist(f"completed_steps_{i}")
            print(f"🔧 Рецепт {i}: шагов {steps_count}, выполнено {len(selected_steps)}")
            
            # Проверяем, что выполнены все шаги
            if len(selected_steps) == steps_count:
                completed_recipe_indexes.add(i)
                print(f"✅ Рецепт '{recipe.get('name', '')}' полностью выполнен")

        # Сохраняем в базу данных
        con = sqlite3.connect(DB_PATH)
        cursor = con.cursor()

        saved_recipes = []
        
        for i in completed_recipe_indexes:
            recipe = recipes[i]
            recipe_name = recipe.get("name", f"Рецепт {i+1}")
            
            # Проверяем есть ли рецепт в таблице Recipes
            cursor.execute("SELECT id_recipes FROM Recipes WHERE title=?", (recipe_name,))
            row = cursor.fetchone()

            if row:
                id_recipes = row[0]
            else:
                # Если рецепта нет, добавляем
                steps_text = "\n".join([step.get("instruction", "") for step in recipe.get("steps", [])])
                cooking_time = recipe.get("cooking_time", "")
                difficulty = recipe.get("difficulty", "")
                calorie_level = recipe.get("calorie_level", "")
                
                cursor.execute(
                    "INSERT INTO Recipes (title, description, cooking_time, difficulty, calorie_level) VALUES (?, ?, ?, ?, ?)",
                    (recipe_name, steps_text, cooking_time, difficulty, calorie_level)
                )
                id_recipes = cursor.lastrowid
                print(f"📝 Добавлен новый рецепт в базу: {recipe_name}")

            # Проверяем, нет ли уже такой записи в истории
            cursor.execute(
                "SELECT id_history FROM History WHERE id_user=? AND id_recipes=?",
                (user_id, id_recipes)
            )
            existing_record = cursor.fetchone()
            
            if not existing_record:
                # Добавляем запись в историю выполнения
                cursor.execute(
                    "INSERT INTO History (id_user, id_recipes, favorite, done, completion_date) VALUES (?, ?, ?, ?, datetime('now'))",
                    (user_id, id_recipes, 0, 1)
                )
                saved_recipes.append(recipe_name)
                print(f"📚 Рецепт '{recipe_name}' добавлен в историю пользователя")
            else:
                print(f"ℹ️ Рецепт '{recipe_name}' уже есть в истории пользователя")

        con.commit()
        con.close()

        return {
            "success": True,
            "message": f"Успешно сохранено {len(saved_recipes)} рецептов в историю",
            "saved_recipes": saved_recipes,
            "task_id": task_id
        }

    except Exception as e:
        print(f"❌ Ошибка при сохранении рецептов: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Ошибка при сохранении рецептов: {str(e)}")