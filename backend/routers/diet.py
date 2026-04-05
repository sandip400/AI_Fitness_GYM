"""
Module 2 — AI Dietician & Calorie Coach
----------------------------------------
- Calculates BMI and TDEE (Total Daily Energy Expenditure)
- Generates personalised meal plans based on goal + dietary preference
- Searches USDA FoodData Central API (completely free, no key needed)
- Tracks daily calorie and macro intake
"""
import httpx
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from datetime import datetime, date

from database import get_db, User, DietLog
from schemas import DietRequest, MealPlan, FoodSearchResult, DietLogCreate
from auth import get_current_user
import os

router   = APIRouter()
USDA_KEY = os.getenv("USDA_API_KEY", "DEMO_KEY")


# ── Nutrition Calculations ────────────────────────────────

def calc_bmi(weight_kg: float, height_cm: float) -> float:
    h = height_cm / 100
    return round(weight_kg / (h * h), 1)


def calc_tdee(user: User) -> float:
    """
    Mifflin-St Jeor equation for BMR, then multiply by activity factor.
    BMR (male)   = 10*weight + 6.25*height − 5*age + 5
    BMR (female) = 10*weight + 6.25*height − 5*age − 161
    We use the male formula as default; add a gender field to User to personalise.
    """
    bmr = (10 * user.weight_kg) + (6.25 * user.height_cm) - (5 * user.age) + 5
    multipliers = {"sedentary": 1.2, "moderate": 1.55, "active": 1.725}
    return round(bmr * multipliers.get(user.activity_level, 1.4))


def calc_target_calories(tdee: float, goal: str) -> float:
    return tdee + {"lose_weight": -500, "build_muscle": +300, "maintain": 0}.get(goal, 0)


def calc_macros(calories: float, goal: str) -> dict:
    """Protein/carb/fat split in grams based on goal."""
    ratios = {
        "lose_weight":  {"protein": 0.35, "carbs": 0.40, "fat": 0.25},
        "build_muscle": {"protein": 0.30, "carbs": 0.45, "fat": 0.25},
        "maintain":     {"protein": 0.25, "carbs": 0.50, "fat": 0.25},
    }
    r = ratios.get(goal, ratios["maintain"])
    return {
        "protein_g": round(calories * r["protein"] / 4, 1),   # 4 kcal/g
        "carbs_g":   round(calories * r["carbs"]   / 4, 1),
        "fat_g":     round(calories * r["fat"]     / 9, 1),   # 9 kcal/g
    }


# ── Meal Plan Templates ───────────────────────────────────
# cal_pct = fraction of daily calories assigned to that meal

MEAL_TEMPLATES = {
    "vegetarian": {
        "lose_weight": [
            {"meal": "Breakfast", "items": ["Oatmeal with berries", "Greek yogurt (low fat)", "Green tea"],              "cal_pct": 0.25},
            {"meal": "Lunch",     "items": ["Lentil soup", "2 whole wheat rotis", "Cucumber salad"],                     "cal_pct": 0.30},
            {"meal": "Snack",     "items": ["Handful of almonds (20g)", "1 apple"],                                      "cal_pct": 0.10},
            {"meal": "Dinner",    "items": ["Paneer sabzi (100g paneer)", "1 small bowl brown rice", "Dal"],             "cal_pct": 0.35},
        ],
        "build_muscle": [
            {"meal": "Breakfast", "items": ["6 egg whites scrambled", "2 whole wheat toasts", "1 banana", "250ml milk"], "cal_pct": 0.28},
            {"meal": "Lunch",     "items": ["Rajma chawal (large bowl)", "Curd (200g)", "Mixed sabzi"],                  "cal_pct": 0.30},
            {"meal": "Snack",     "items": ["Protein shake (whey)", "2 tbsp peanut butter on toast"],                   "cal_pct": 0.15},
            {"meal": "Dinner",    "items": ["Tofu stir-fry (200g tofu)", "Quinoa (150g)", "Sautéed spinach"],            "cal_pct": 0.27},
        ],
        "maintain": [
            {"meal": "Breakfast", "items": ["Poha with peanuts", "Boiled egg x2", "Chai (no sugar)"],                   "cal_pct": 0.25},
            {"meal": "Lunch",     "items": ["Mixed dal rice", "Curd", "Salad"],                                          "cal_pct": 0.35},
            {"meal": "Snack",     "items": ["Fruit chaat", "Roasted makhana"],                                           "cal_pct": 0.10},
            {"meal": "Dinner",    "items": ["Paneer tikka (grilled)", "Chapati x2", "Soup"],                             "cal_pct": 0.30},
        ],
    },
    "non_veg": {
        "lose_weight": [
            {"meal": "Breakfast", "items": ["2 boiled eggs", "Multigrain toast x1", "Black coffee"],                    "cal_pct": 0.22},
            {"meal": "Lunch",     "items": ["Grilled chicken breast 150g", "Brown rice (small)", "Steamed broccoli"],   "cal_pct": 0.35},
            {"meal": "Snack",     "items": ["Greek yogurt 150g", "10 walnuts"],                                         "cal_pct": 0.10},
            {"meal": "Dinner",    "items": ["Baked fish 200g", "Steamed mixed vegetables", "Green salad"],              "cal_pct": 0.33},
        ],
        "build_muscle": [
            {"meal": "Breakfast", "items": ["4 whole eggs", "Chicken sausage x2", "Oats 80g", "250ml milk"],            "cal_pct": 0.28},
            {"meal": "Lunch",     "items": ["Chicken breast 200g", "White rice (large)", "Dal"],                        "cal_pct": 0.32},
            {"meal": "Snack",     "items": ["Whey protein shake", "1 banana", "1 tbsp peanut butter"],                  "cal_pct": 0.18},
            {"meal": "Dinner",    "items": ["Egg bhurji (4 eggs)", "Chapati x2", "Mixed vegetable sabzi"],              "cal_pct": 0.22},
        ],
        "maintain": [
            {"meal": "Breakfast", "items": ["Egg omelette x2", "Brown bread x2", "Orange juice"],                       "cal_pct": 0.25},
            {"meal": "Lunch",     "items": ["Chicken curry (150g chicken)", "Rice", "Dal", "Salad"],                    "cal_pct": 0.35},
            {"meal": "Snack",     "items": ["Mixed nuts 30g", "1 banana"],                                              "cal_pct": 0.10},
            {"meal": "Dinner",    "items": ["Grilled fish 150g", "Roti x2", "Sabzi"],                                   "cal_pct": 0.30},
        ],
    },
    "vegan": {
        "lose_weight": [
            {"meal": "Breakfast", "items": ["Chia seed pudding (250ml oat milk)", "Mixed berries", "Green smoothie"],   "cal_pct": 0.25},
            {"meal": "Lunch",     "items": ["Chickpea curry", "Brown rice (small bowl)", "Cucumber salad"],             "cal_pct": 0.35},
            {"meal": "Snack",     "items": ["Trail mix (seeds & nuts, 30g)", "1 orange"],                               "cal_pct": 0.10},
            {"meal": "Dinner",    "items": ["Tofu scramble (200g)", "Sautéed kale", "1 whole wheat wrap"],              "cal_pct": 0.30},
        ],
        "build_muscle": [
            {"meal": "Breakfast", "items": ["Pea protein shake", "Overnight oats with flaxseed", "Banana"],            "cal_pct": 0.28},
            {"meal": "Lunch",     "items": ["Tempeh stir-fry 200g", "Quinoa 150g", "Edamame"],                         "cal_pct": 0.32},
            {"meal": "Snack",     "items": ["Vegan protein bar", "Almond butter on rice cakes"],                       "cal_pct": 0.18},
            {"meal": "Dinner",    "items": ["Lentil dahl (large bowl)", "Brown rice", "Roasted vegetables"],            "cal_pct": 0.22},
        ],
        "maintain": [
            {"meal": "Breakfast", "items": ["Avocado toast x2", "Fruit salad", "Black coffee"],                        "cal_pct": 0.25},
            {"meal": "Lunch",     "items": ["Buddha bowl (chickpeas, quinoa, roasted veg)", "Tahini dressing"],        "cal_pct": 0.35},
            {"meal": "Snack",     "items": ["Hummus with carrot sticks", "Handful of cashews"],                        "cal_pct": 0.10},
            {"meal": "Dinner",    "items": ["Black bean tacos x2", "Guacamole", "Corn salsa"],                         "cal_pct": 0.30},
        ],
    },
    "keto": {
        "lose_weight": [
            {"meal": "Breakfast", "items": ["Scrambled eggs x3 with cheese", "Half avocado", "Black coffee"],          "cal_pct": 0.30},
            {"meal": "Lunch",     "items": ["Grilled salmon 200g", "Asparagus sautéed in butter", "Side salad"],       "cal_pct": 0.35},
            {"meal": "Snack",     "items": ["Cheese cubes 30g", "10 macadamia nuts"],                                  "cal_pct": 0.10},
            {"meal": "Dinner",    "items": ["Chicken thighs 200g", "Cauliflower rice", "Spinach sauté in olive oil"],  "cal_pct": 0.25},
        ],
        "build_muscle": [
            {"meal": "Breakfast", "items": ["4 whole eggs + bacon", "Avocado", "Bulletproof coffee"],                  "cal_pct": 0.30},
            {"meal": "Lunch",     "items": ["Ground beef 200g", "Zucchini noodles", "Cheese"],                         "cal_pct": 0.35},
            {"meal": "Snack",     "items": ["Beef jerky 40g", "String cheese"],                                        "cal_pct": 0.10},
            {"meal": "Dinner",    "items": ["Ribeye steak 200g", "Grilled mushrooms", "Caesar salad (no croutons)"],   "cal_pct": 0.25},
        ],
        "maintain": [
            {"meal": "Breakfast", "items": ["Omelette 3 eggs + spinach + feta", "Black coffee"],                       "cal_pct": 0.30},
            {"meal": "Lunch",     "items": ["Tuna salad with mayo", "Lettuce wraps", "Cherry tomatoes"],               "cal_pct": 0.35},
            {"meal": "Snack",     "items": ["Nuts mix 30g", "Olives"],                                                 "cal_pct": 0.10},
            {"meal": "Dinner",    "items": ["Pork belly 200g", "Roasted Brussels sprouts", "Sour cream"],              "cal_pct": 0.25},
        ],
    },
}

GROCERY_LISTS = {
    "vegetarian": ["Rolled oats 1kg", "Greek yogurt 500g", "Lentils (mixed) 1kg", "Paneer 400g",
                   "Brown rice 1kg", "Whole wheat flour 1kg", "Almonds 200g", "Eggs 12-pack",
                   "Mixed vegetables 1kg", "Spinach 500g", "Tofu 400g", "Quinoa 500g"],
    "non_veg":    ["Chicken breast 1kg", "Eggs 12-pack", "Fish fillet 500g", "Brown rice 1kg",
                   "Broccoli 500g", "Spinach 500g", "Greek yogurt 500g", "Walnuts 200g",
                   "Oats 500g", "Whole wheat bread loaf"],
    "vegan":      ["Tofu 400g", "Chickpeas 1kg (canned or dry)", "Chia seeds 250g",
                   "Oat milk 1L", "Quinoa 500g", "Mixed greens 500g", "Nutritional yeast 200g",
                   "Pumpkin seeds 200g", "Lentils 1kg", "Tempeh 400g", "Almond butter 250g"],
    "keto":       ["Eggs 12-pack", "Salmon fillet 500g", "Avocados x6", "Cheddar cheese 300g",
                   "Heavy cream 200ml", "Cauliflower 1 head", "Spinach 500g", "Chicken thighs 1kg",
                   "Macadamia nuts 200g", "Butter 250g", "Bacon 300g"],
}


# ── USDA FoodData Search ──────────────────────────────────

async def search_usda(food_name: str) -> list[FoodSearchResult]:
    """
    Query the USDA FoodData Central API — completely free.
    DEMO_KEY allows 30 requests/hour, 50/day.
    Get your own free key at: https://api.nal.usda.gov/
    """
    url    = "https://api.nal.usda.gov/fdc/v1/foods/search"
    params = {"query": food_name, "pageSize": 5, "api_key": USDA_KEY}
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.get(url, params=params)
        if resp.status_code != 200:
            return []
        results = []
        for item in resp.json().get("foods", [])[:5]:
            nutrients = {n["nutrientName"]: n.get("value", 0)
                         for n in item.get("foodNutrients", [])}
            results.append(FoodSearchResult(
                name               = item.get("description", food_name)[:60],
                calories_per_100g  = nutrients.get("Energy", 0),
                protein_g          = nutrients.get("Protein", 0),
                carbs_g            = nutrients.get("Carbohydrate, by difference", 0),
                fat_g              = nutrients.get("Total lipid (fat)", 0),
            ))
        return results
    except Exception:
        return []


# ── Endpoints ─────────────────────────────────────────────

@router.get("/bmi")
def get_bmi(current_user: User = Depends(get_current_user)):
    """GET /diet/bmi — Returns BMI value and category for the logged-in user."""
    bmi = calc_bmi(current_user.weight_kg, current_user.height_cm)
    if bmi < 18.5:   category = "Underweight"
    elif bmi < 25:   category = "Normal weight"
    elif bmi < 30:   category = "Overweight"
    else:            category = "Obese"
    return {
        "bmi":        bmi,
        "category":   category,
        "weight_kg":  current_user.weight_kg,
        "height_cm":  current_user.height_cm,
    }


@router.post("/plan", response_model=MealPlan)
def get_meal_plan(
    req:          DietRequest,
    db:           Session = Depends(get_db),
    current_user: User    = Depends(get_current_user),
):
    """
    POST /diet/plan
    Generate a full personalised meal plan.
    Body: { dietary_preference: "vegetarian"|"vegan"|"non_veg"|"keto", allergies: [] }
    """
    tdee             = calc_tdee(current_user)
    target_calories  = calc_target_calories(tdee, current_user.fitness_goal)
    macros           = calc_macros(target_calories, current_user.fitness_goal)

    pref      = req.dietary_preference
    goal      = current_user.fitness_goal
    templates = MEAL_TEMPLATES.get(pref, MEAL_TEMPLATES["vegetarian"])
    raw_meals = templates.get(goal, templates.get("maintain", []))

    meals = [
        {
            "meal":     m["meal"],
            "items":    m["items"],
            "calories": round(target_calories * m["cal_pct"]),
        }
        for m in raw_meals
    ]

    return MealPlan(
        target_calories = target_calories,
        protein_g       = macros["protein_g"],
        carbs_g         = macros["carbs_g"],
        fat_g           = macros["fat_g"],
        meals           = meals,
        grocery_list    = GROCERY_LISTS.get(pref, GROCERY_LISTS["vegetarian"]),
    )


@router.get("/search-food")
async def search_food(q: str):
    """
    GET /diet/search-food?q=chicken+breast
    Searches USDA FoodData Central and returns nutrition info.
    """
    results = await search_usda(q)
    if not results:
        raise HTTPException(status_code=404, detail=f"No food data found for '{q}'")
    return results


@router.post("/log")
def log_meal(
    data:         DietLogCreate,
    db:           Session = Depends(get_db),
    current_user: User    = Depends(get_current_user),
):
    """POST /diet/log — Log a meal eaten by the user."""
    log = DietLog(
        user_id   = current_user.id,
        meal_name = data.meal_name,
        calories  = data.calories,
        protein_g = data.protein_g,
        carbs_g   = data.carbs_g,
        fat_g     = data.fat_g,
    )
    db.add(log)
    db.commit()
    return {"message": "Meal logged successfully", "id": log.id}


@router.get("/today")
def get_today_intake(
    db:           Session = Depends(get_db),
    current_user: User    = Depends(get_current_user),
):
    """
    GET /diet/today
    Returns today's total calorie/macro intake vs daily target.
    """
    today_start = datetime.combine(date.today(), datetime.min.time())
    logs = db.query(DietLog).filter(
        DietLog.user_id   == current_user.id,
        DietLog.logged_at >= today_start,
    ).all()

    consumed_cals = round(sum(l.calories  for l in logs), 1)
    tdee          = calc_tdee(current_user)
    target        = calc_target_calories(tdee, current_user.fitness_goal)

    return {
        "calories_consumed":   consumed_cals,
        "target_calories":     target,
        "calories_remaining":  round(target - consumed_cals, 1),
        "protein_g":           round(sum(l.protein_g for l in logs), 1),
        "carbs_g":             round(sum(l.carbs_g   for l in logs), 1),
        "fat_g":               round(sum(l.fat_g     for l in logs), 1),
        "meals_logged":        len(logs),
        "percent_complete":    round((consumed_cals / target * 100) if target else 0, 1),
    }


@router.get("/history")
def get_diet_history(
    days:         int     = 7,
    db:           Session = Depends(get_db),
    current_user: User    = Depends(get_current_user),
):
    """GET /diet/history?days=7 — Returns diet logs for last N days."""
    from datetime import timedelta
    since = datetime.utcnow() - timedelta(days=days)
    logs  = db.query(DietLog).filter(
        DietLog.user_id   == current_user.id,
        DietLog.logged_at >= since,
    ).order_by(DietLog.logged_at.desc()).all()

    return [
        {
            "meal_name": l.meal_name, "calories": l.calories,
            "protein_g": l.protein_g, "carbs_g": l.carbs_g,
            "fat_g": l.fat_g, "logged_at": l.logged_at.isoformat(),
        }
        for l in logs
    ]
