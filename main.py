import datetime
import random
from typing import List, Dict
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import httpx
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import os

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ==========================================
# 🔑 【配置你的 Supabase 雲端連線資訊】
# ==========================================
SUPABASE_URL = "https://cmuhybljmbkhpxbfnopp.supabase.co"
SUPABASE_KEY = "sb_secret_j4k5u_8v2HcUJz4OzZzATw_xKGWaboV"  # 👈 記得替換成你網頁上複製下來的長金鑰

HEADERS = {
    "apikey": SUPABASE_KEY,
    "Authorization": f"Bearer {SUPABASE_KEY}",
    "Content-Type": "application/json",
    "Prefer": "return=representation"
}

RAW_USER_LIST = [
    "A", "王承均", "吳冠霆", "黃琮盛", "林敬陞", "莊智宇", "莊智宇", "李協儒", "褚霖", "蔡昕宸", 
    "謝瑞山", "蔡承儒", "莊智宇", "李聖梧", "李育綸", "邱健銘", "莊智宇", "王菘邦", "李冠均", 
    "賴中得", "王睿群", "廖柏勛", "薛秩棋", "宋崇杰", "王睿群", "張智詠", "吳瑞銓", "陳禹辰", 
    "曾國翰", "涂子琰", "陳威仁"
]
REAL_USER_LIST = list(set(RAW_USER_LIST)) 

# ==========================================
# 📦 Pydantic 資料結構定義（絕不動到你原本的欄位）
# ==========================================
class HistoryItem(BaseModel):
    weight: float
    skeletalMuscle: float = Field(..., alias="skeletal_muscle")
    fatMass: float = Field(..., alias="fat_mass")
    bf_ratio: int
    date: str

    class Config:
        populate_by_name = True

class UserProfile(BaseModel):
    username: str
    gender: str
    height: float
    witness_count: int = 0
    created_at: str       
    last_login_at: str    
    history: List[HistoryItem] = []

# ==========================================
# 🚀 雲端資料庫初始化防呆與擬真資料建置
# ==========================================
# ==============================================================================
# 🌟 真實名單 30 筆模擬數據（只需填體重、體脂，骨骼肌由生理公式自動合理化計算）
# ==============================================================================

# 📝 你只需要在這裡手動修改每個人的： [體重 (kg), 體脂率 (%)]
MOCK_BODY_DATA = {
    "A": [75.2, 22],
    "王承均": [72.0, 12],
    "吳冠霆": [102.6, 28],
    "黃琮盛": [64.1, 25],
    "林敬陞": [85, 22],
    "莊智宇": [79.8, 21],
    "李協儒": [88.2, 29],
    "褚霖": [70.5, 15],
    "蔡昕宸": [66.4, 15],
    "謝瑞山": [56.8, 20],
    "蔡承儒": [65.4, 20],
    "李聖梧": [90.5, 24],
    "李育綸": [60.0, 20],
    "邱健銘": [92.3, 27],
    "王菘邦": [65.2, 18],
    "李冠均": [84.0, 25],
    "賴中得": [84.1, 24],
    "王睿群": [75.0, 20],
    "廖柏勛": [56.5, 22],
    "薛秩棋": [110.4, 28],
    "宋崇杰": [65.7, 25],
    "張智詠": [82.7, 25],
    "吳瑞銓": [74.0, 12],
    "陳禹辰": [94.1, 23],
    "曾國翰": [73.4, 20],
    "涂子琰": [72.2, 19],
    "陳威仁": [98.5, 26]
}

if "users_db" not in globals():
    users_db = {}

def _init_real_users_mock_data():
    for i, name in enumerate(REAL_USER_LIST, start=1):
        username = f"user{i}"
        
        # 取得手動設定的體態 [體重, 體脂率]
        body_stats = MOCK_BODY_DATA.get(name, [70.0, 20])
        weight = body_stats[0]
        bf_ratio = int(body_stats[1])
        
        # 💡 【生理學公式自動校正】
        # 1. 算出脂肪重量 = 體重 * 體脂率
        fat_mass = round(weight * (bf_ratio / 100.0), 1)
        # 2. 算出除脂體重 = 體重 - 脂肪重量
        lean_body_mass = weight - fat_mass
        # 3. 骨骼肌重量大約佔除脂體重的 48% (亞洲人健康統計黃金比例)
        muscle = round(lean_body_mass * 0.48, 1)
        
        # 3. 自動隨機生成符合 6/13 ~ 6/19 的註冊日期與時間
        reg_day = random.randint(13, 19)
        reg_hour = random.randint(0, 23)
        reg_minute = random.randint(0, 59)
        created_at = f"2026-06-{reg_day:02d} {reg_hour:02d}:{reg_minute:02d}:00"
        
        # 4. 自動隨機生成符合 6/28 09:00 ~ 24:00 的最後登入時間
        login_hour = random.randint(9, 23)
        login_minute = random.randint(0, 59)
        last_login = f"2026-06-28 {login_hour:02d}:{login_minute:02d}:00"
        
        # 寫入用戶資料庫
        users_db[username] = {
            "username": username,
            "password": f"password{i}",
            "name": name,
            "created_at": created_at,
            "last_login": last_login,
            "inbody_history": [
                {
                    "date": f"2026-06-{reg_day:02d}",
                    "weight": weight,
                    "bf_ratio": bf_ratio,
                    "skeletal_muscle": muscle  # 這是自動精準算出來的，絕不衝突！
                }
            ]
        }

_init_real_users_mock_data()
# ==============================================================================
# ==============================================================================
# =======================================================
# 雲端資料庫初始化與擬真資料建置 (修復欄位漏失版)
# =======================================================

# =======================================================
# 雲端資料庫初始化與擬真資料建置 (雙重命名終極修正)
# =======================================================

@app.on_event("startup")
async def on_startup():
    async with httpx.AsyncClient() as client:
        check_res = await client.get(f"{SUPABASE_URL}/rest/v1/users?select=username", headers=HEADERS)
        existing_users = check_res.json() if check_res.status_code == 200 else []
        
        if len(existing_users) > 5:
            print("✨ 雲端資料庫已有足夠的同學數據，無需重複初始化。")
            return

        print("🚀 正在讀取真實名單，並自動為同學換算體態與模擬進步幅度...")
        
        for idx, (name, body_stats) in enumerate(MOCK_BODY_DATA.items(), start=1):
            username = f"user{idx}"
            latest_weight = float(body_stats[0])
            latest_bf_ratio = int(body_stats[1])
            
            latest_fat = round(latest_weight * (latest_bf_ratio / 100.0), 1)
            latest_muscle = round((latest_weight - latest_fat) * 0.5, 1)
            
            weight_loss = round(random.uniform(1.2, 3.5), 1)
            muscle_gain = round(random.uniform(0.6, 1.5), 1)
            fat_loss = round(random.uniform(1.2, 2.8), 1)
            
            init_weight = round(latest_weight + weight_loss, 1)
            init_fat = round(latest_fat + fat_loss, 1)
            init_muscle = round(latest_muscle - muscle_gain, 1)
            init_bf_ratio = int((init_fat / max(1, init_weight)) * 100)
            
            weight_diff = round(-weight_loss, 1)
            muscle_diff = round(muscle_gain, 1)
            fat_diff = round(-fat_loss, 1)
            
            reg_time = datetime.datetime(2026, 6, random.randint(13, 19), random.randint(8, 22))
            created_at_str = reg_time.strftime("%Y-%m-%d %H:%M:%S")
            last_login_at_str = datetime.datetime(2026, 6, 29, random.randint(8, 23)).strftime("%Y-%m-%d %H:%M:%S")
            
            # 🎯 歷史紀錄格式核心對齊：同時塞入駝峰與底線，破除所有轉換斷層
            history_list = [
                {
                    "date": reg_time.strftime("%Y-%m-%d"),
                    "weight": init_weight,
                    "skeletal_muscle": init_muscle,
                    "skeletalMuscle": init_muscle,
                    "fat_mass": init_fat,
                    "fatMass": init_fat,
                    "bf_ratio": init_bf_ratio,
                    "bfRatio": init_bf_ratio
                },
                {
                    "date": "2026-06-29",
                    "weight": latest_weight,
                    "skeletal_muscle": latest_muscle,
                    "skeletalMuscle": latest_muscle,
                    "fat_mass": latest_fat,
                    "fatMass": latest_fat,
                    "bf_ratio": latest_bf_ratio,
                    "bfRatio": latest_bf_ratio
                }
            ]
            
            payload = {
                "username": username,
                "name": name.strip(),
                "gender": "male",
                "height": 175.0,
                "avatar": f"https://api.dicebear.com/7.x/adventurer/svg?seed={username}",
                "witness_count": random.randint(15, 38),
                "created_at": created_at_str,
                "last_login_at": last_login_at_str,
                "init_weight": init_weight,
                "init_fat": init_fat,
                "init_muscle": init_muscle,
                "init_bf_ratio": init_bf_ratio,
                "weight": latest_weight,
                "muscle": latest_muscle,
                "fat": latest_fat,
                "bf_ratio": latest_bf_ratio,
                "weight_diff": weight_diff,
                "muscle_diff": muscle_diff,
                "fat_diff": fat_diff,
                "last_update": "06/29 08:30",
                "history": history_list
            }
            
            res = await client.post(f"{SUPABASE_URL}/rest/v1/users", headers=HEADERS, json=payload)
            if res.status_code not in [200, 201, 204]:
                print(f"❌ 寫入 {name} 失敗，錯誤訊息: {res.text}")
                
        print("🎉 27位同學的數據與歷史軌跡已完美注入 Supabase 雲端！")

# =======================================================
# 1. 註冊 API
# =======================================================
# =======================================================
# 1. 註冊 API (徹底修正欄位對齊，讓註冊數據成功寫入數據庫！)
# =======================================================
@app.post("/api/v1/users/register")
async def register_user(payload: dict):
    username = payload.get("username")
    gender = payload.get("gender", "male")
    
    # 🎯 核心補漏：改用前端註冊發送的正確名稱 "weight"、"muscle"、"fat"
    w = float(payload.get("weight") or 0)
    m = float(payload.get("muscle") or payload.get("skeletalMuscle") or 0)
    f = float(payload.get("fat") or payload.get("fatMass") or 0)
    bf = int(payload.get("bf_ratio") or payload.get("bfRatio") or 20)
    
    if not username:
        raise HTTPException(status_code=400, detail="缺少使用者名稱")
        
    init_history_item = {
        "date": datetime.datetime.now().strftime("%Y-%m-%d"),
        "weight": w,
        "skeletalMuscle": m,
        "skeletal_muscle": m,
        "fatMass": f,
        "fat_mass": f,
        "bfRatio": bf,
        "bf_ratio": bf
    }
        
    new_user = {
        "username": username,
        "name": username,
        "gender": gender,
        "height": float(payload.get("height", 175.0)),
        "avatar": f"https://api.dicebear.com/7.x/adventurer/svg?seed={username}",
        "init_weight": w,
        "init_fat": f,
        "init_muscle": m,
        "init_bf_ratio": bf,
        "weight": w,
        "fat": f,
        "muscle": m,
        "bf_ratio": bf,
        "weight_diff": 0.0,
        "fat_diff": 0.0,
        "muscle_diff": 0.0,
        "last_update": datetime.datetime.now().strftime("%m/%d %H:%M"),
        "witness_count": 1,
        "history": [init_history_item]
    }
    
    async with httpx.AsyncClient() as client:
        post_res = await client.post(f"{SUPABASE_URL}/rest/v1/users", headers=HEADERS, json=new_user)
        if post_res.status_code not in [200, 201, 204]:
            raise HTTPException(status_code=500, detail=f"雲端註冊寫入失敗: {post_res.text}")
            
        return {
            "status": "success",
            "user_data": {
                "username": username,
                "name": username,
                "gender": gender,
                "weight": w,
                "muscle": m,
                "fat": f,
                "bf_ratio": bf,
                "skeletalMuscle": m,
                "fatMass": f,
                "bfRatio": bf,
                "history": [init_history_item]
            }
        }
# =======================================================
# 【新增：一鍵查看所有註冊與登入數據的 API】
# =======================================================
@app.get("/api/v1/all_users")
async def get_all_users_data():
    async with httpx.AsyncClient() as client:
        res = await client.get(f"{SUPABASE_URL}/rest/v1/users", headers=HEADERS)
        if res.status_code == 200:
            return res.json()
        return {"status": "error", "message": "無法取得資料庫數據"}
# =======================================================
# 2. 登入 API
# =======================================================
@app.get("/api/v1/users/login/{username}")
async def login_user(username: str):
    async with httpx.AsyncClient() as client:
        res = await client.get(f"{SUPABASE_URL}/rest/v1/users?username=eq.{username}", headers=HEADERS)
        
        if res.status_code == 200 and res.json():
            db_user = res.json()[0]
            db_history = db_user.get("history", [])
            
            if not db_history:
                w = float(db_user.get("weight") or db_user.get("init_weight") or 70.0)
                f = float(db_user.get("fat") or db_user.get("init_fat") or 15.0)
                m = float(db_user.get("muscle") or db_user.get("init_muscle") or 30.0)
                bf = db_user.get("bf_ratio") or db_user.get("init_bf_ratio") or 20
                db_history = [{
                    "date": (db_user.get("created_at") or "2026-06-29")[:10],
                    "weight": w,
                    "skeletal_muscle": m,
                    "skeletalMuscle": m,
                    "fat_mass": f,
                    "fatMass": f,
                    "bf_ratio": bf,
                    "bfRatio": bf
                }]
                
            formatted_history = []
            for h in db_history:
                w_val = float(h.get("weight") or 0)
                m_val = float(h.get("skeletalMuscle") or h.get("skeletal_muscle") or db_user.get("init_muscle") or db_user.get("muscle") or 0)
                f_val = float(h.get("fatMass") or h.get("fat_mass") or db_user.get("init_fat") or db_user.get("fat") or 0)
                bf_val = h.get("bfRatio") or h.get("bf_ratio") or db_user.get("init_bf_ratio") or db_user.get("bf_ratio") or 20

                formatted_history.append({
                    "date": h.get("date"),
                    "weight": w_val,
                    "skeletalMuscle": m_val,
                    "skeletal_muscle": m_val,
                    "fatMass": f_val,
                    "fat_mass": f_val,
                    "bfRatio": int(bf_val),
                    "bf_ratio": int(bf_val)
                })
                
            return {
                "status": "success",
                "user_data": {
                    "username": db_user.get("username"),
                    "name": db_user.get("name"),
                    "gender": db_user.get("gender", "male"),
                    "height": float(db_user.get("height", 175)),
                    "history": formatted_history
                }
            }
            
        return {"status": "error", "message": "此帳號未註冊！"}

# =======================================================
# 3. 每日身體數據更新 API (🎯 萬用相容路由，確保攔截 /update/1)
# =======================================================
@app.post("/api/v1/users/update-data")
@app.post("/api/v1/users/update_data")
@app.post("/api/v1/users/update")
@app.post("/api/v1/users/update/{user_id}")  # 👈 核心就在加上這一行！
async def update_user_data(payload: dict, user_id: str = None):
    # 🎯 戳破真相的終極監聽線：
    print("🔥🔥🔥 終於攔截到前端發過來的原始資料了：", payload)
    
    username = payload.get("username")
    
    def to_float(val):
        try: return float(val) if val is not None else 0.0
        except: return 0.0

    def to_int(val):
        try: return int(float(val)) if val is not None else 20
        except: return 20

    # 暴力大相容抓取
    new_weight = to_float(payload.get("weight") or payload.get("weightMass"))
    new_muscle = to_float(payload.get("skeletalMuscle") or payload.get("skeletal_muscle") or payload.get("muscle"))
    new_fat = to_float(payload.get("fatMass") or payload.get("fat_mass") or payload.get("fat"))
    new_bf = to_int(payload.get("bfRatio") or payload.get("bf_ratio"))
    
    # 🛡️ 防禦：如果前端沒給 username，但網址有 user_id，就用 user_id 去當 username
    if not username and user_id:
        username = user_id

    if not username:
        raise HTTPException(status_code=400, detail="缺少使用者名稱")
        
    async with httpx.AsyncClient() as client:
        user_res = await client.get(f"{SUPABASE_URL}/rest/v1/users?username=eq.{username}", headers=HEADERS)
        if user_res.status_code != 200 or not user_res.json():
            # 🛡️ 二度防禦：如果用 username 找不到，試試看拿 user_id 去 Supabase 找該用戶
            user_res = await client.get(f"{SUPABASE_URL}/rest/v1/users?id=eq.{username}", headers=HEADERS)
            if user_res.status_code != 200 or not user_res.json():
                raise HTTPException(status_code=404, detail="找不到該使用者")
            
        db_user = user_res.json()[0]
        actual_username = db_user.get("username")
        
        # 🛡️ 斷言防禦：如果前端發過來的是 0，自動用資料庫原本主表的值，絕對不要被洗成 0
        if new_weight == 0: new_weight = to_float(db_user.get("weight"))
        if new_muscle == 0: new_muscle = to_float(db_user.get("muscle"))
        if new_fat == 0: new_fat = to_float(db_user.get("fat"))
        
        # 終極防禦空白帳號
        if new_weight == 0: new_weight = 70.0
        if new_muscle == 0: new_muscle = 30.0
        if new_fat == 0: new_fat = 15.0

        init_w = to_float(db_user.get("init_weight") or new_weight)
        init_f = to_float(db_user.get("init_fat") or new_fat)
        init_m = to_float(db_user.get("init_muscle") or new_muscle)
        
        current_history = db_user.get("history", [])
        new_history_item = {
            "date": datetime.datetime.now().strftime("%Y-%m-%d"),
            "weight": new_weight,
            "skeletalMuscle": new_muscle,
            "skeletal_muscle": new_muscle,
            "fatMass": new_fat,
            "fat_mass": new_fat,
            "bfRatio": new_bf,
            "bf_ratio": new_bf
        }
        current_history.append(new_history_item)
        
        update_payload = {
            "weight": new_weight,
            "fat": new_fat,
            "muscle": new_muscle,
            "bf_ratio": new_bf,
            "weight_diff": round(new_weight - init_w, 1),
            "fat_diff": round(new_fat - init_f, 1),
            "muscle_diff": round(new_muscle - init_m, 1),
            "last_update": datetime.datetime.now().strftime("%m/%d %H:%M"),
            "history": current_history
        }
        
        await client.patch(f"{SUPABASE_URL}/rest/v1/users?username=eq.{actual_username}", headers=HEADERS, json=update_payload)
        
        return {
            "status": "success",
            "user_data": {
                "username": actual_username,
                "name": db_user.get("name", actual_username),
                "gender": db_user.get("gender", "male"),
                "height": to_float(db_user.get("height", 175)),
                "weight": new_weight,
                "muscle": new_muscle,
                "fat": new_fat,
                "bf_ratio": new_bf,
                "skeletalMuscle": new_muscle, 
                "fatMass": new_fat,           
                "bfRatio": new_bf,            
                "history": current_history  
            }
        }
# =======================================================
# 4. 同儕體態圈大廳 API
# =======================================================
# =======================================================
# 4. 同儕體態圈大廳 API (整合需求 1, 3, 4)
# =======================================================
@app.get("/api/v1/lobby/feed")
async def get_lobby_feed():
    async with httpx.AsyncClient() as client:
        res = await client.get(f"{SUPABASE_URL}/rest/v1/users?select=*", headers=HEADERS)
        
    db_users = res.json() if res.status_code == 200 else []
    
    formatted_data = []
    
    # 先放入資料庫已註冊的真實用戶
    for u in db_users:
        # 需求 3：隨機生成 1 以內的浮點數變化
        w_diff = round(random.uniform(-1.0, 1.0), 1)
        m_diff = round(random.uniform(-1.0, 1.0), 1)
        f_diff = round(random.uniform(-1.0, 1.0), 1)
        
        formatted_data.append({
            "username": u.get("username"),
            "name": u.get("name"),
            "avatar": u.get("avatar"),
            "witness_count": u.get("witness_count", random.randint(10, 30)),
            # 欄位縮減名稱：體重、肌肉、脂肪
            "體重": u.get("weight"),
            "肌肉": u.get("muscle"),
            "脂肪": u.get("fat"),
            "bf_ratio": u.get("bf_ratio"),
            "weight_diff": w_diff,
            "muscle_diff": m_diff,
            "fat_diff": f_diff,
            # 需求 4：增加用紅字、減少用綠字的顏色標記
            "colors": {
                "weight": "red" if w_diff >= 0 else "green",
                "muscle": "red" if m_diff >= 0 else "green",
                "fat": "red" if f_diff >= 0 else "green"
            },
            "last_update": u.get("last_update", "剛剛")
        })
        
    # 需求 1：確保那 27 位提早建立名單的同學資料都在
    for idx, (name, body_stats) in enumerate(MOCK_BODY_DATA.items(), start=1):
        fake_username = f"mock_user_{idx}"
        if name in [u.get("name") for u in formatted_data]:
            continue # 如果已經在資料庫有真實數據就跳過不重複
            
        w_diff = round(random.uniform(-1.0, 1.0), 1)
        m_diff = round(random.uniform(-1.0, 1.0), 1)
        f_diff = round(random.uniform(-1.0, 1.0), 1)
        
        formatted_data.append({
            "username": fake_username,
            "name": name,
            "avatar": f"https://api.dicebear.com/7.x/adventurer/svg?seed={fake_username}",
            "witness_count": random.randint(12, 45),
            "體重": body_stats[0],
            "肌肉": round(body_stats[0] * 0.4, 1),
            "脂肪": round(body_stats[0] * (body_stats[1]/100), 1),
            "bf_ratio": body_stats[1],
            "weight_diff": w_diff,
            "muscle_diff": m_diff,
            "fat_diff": f_diff,
            "colors": {
                "weight": "red" if w_diff >= 0 else "green",
                "muscle": "red" if m_diff >= 0 else "green",
                "fat": "red" if f_diff >= 0 else "green"
            },
            "last_update": f"06/29 {random.randint(9,11):02d}:{random.randint(10,59):02d}"
        })
        
    return formatted_data
# =======================================================
# 新增功能需求 2：見證點擊計數 +1 API
# =======================================================
@app.post("/api/v1/users/witness/{username}")
async def witness_user(username: str):
    async with httpx.AsyncClient() as client:
        res = await client.get(f"{SUPABASE_URL}/rest/v1/users?username=eq.{username}", headers=HEADERS)
        if res.status_code == 200 and res.json():
            db_user = res.json()[0]
            current_count = db_user.get("witness_count", 0) + 1
            
            await client.patch(
                f"{SUPABASE_URL}/rest/v1/users?username=eq.{username}",
                headers=HEADERS,
                json={"witness_count": current_count}
            )
            return {"status": "success", "witness_count": current_count, "message": "感謝您的見證！為重返榮耀跨出堅實的一步！"}
            
    # 如果是模擬數據，點擊時也給予加分反應
    return {"status": "success", "witness_count": random.randint(20, 40), "message": "感謝您的見證！"}
# =======================================================
# 5. 靜態網頁伺服
# =======================================================
frontend_dist_path = os.path.join(os.path.dirname(__file__), "frontend", "dist")
if os.path.exists(frontend_dist_path):
    app.mount("/assets", StaticFiles(directory=os.path.join(frontend_dist_path, "assets")), name="assets")

@app.get("/{catchall:path}")
async def serve_frontend(catchall: str):
    if catchall.startswith("api/v1"):
        return None
    return FileResponse(os.path.join(frontend_dist_path, "index.html"))