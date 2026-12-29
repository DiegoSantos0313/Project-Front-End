from dotenv import load_dotenv
from pathlib import Path

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

import os
import uuid
import logging
import bcrypt
import jwt
from datetime import datetime, timezone, timedelta
from typing import List, Optional
from fastapi import FastAPI, APIRouter, HTTPException, Depends, Request, Response
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel, EmailStr, Field

JWT_ALGORITHM = "HS256"
JWT_SECRET = os.environ["JWT_SECRET"]

mongo_url = os.environ["MONGO_URL"]
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ["DB_NAME"]]

app = FastAPI(title="Bella Pizza API")
api = APIRouter(prefix="/api")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("bella")


# ---------- Auth helpers ----------
def hash_password(pw: str) -> str:
    return bcrypt.hashpw(pw.encode(), bcrypt.gensalt()).decode()


def verify_password(pw: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(pw.encode(), hashed.encode())
    except Exception:
        return False


def create_token(user_id: str, minutes: int = 60 * 24 * 7) -> str:
    payload = {
        "sub": user_id,
        "exp": datetime.now(timezone.utc) + timedelta(minutes=minutes),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


async def get_current_user(request: Request) -> dict:
    auth = request.headers.get("Authorization", "")
    token = auth[7:] if auth.startswith("Bearer ") else request.cookies.get("access_token")
    if not token:
        raise HTTPException(401, "Não autenticado")
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(401, "Token expirado")
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Token inválido")
    user = await db.users.find_one({"id": payload["sub"]}, {"password_hash": 0, "_id": 0})
    if not user:
        raise HTTPException(401, "Usuário não encontrado")
    return user


# ---------- Models ----------
class Address(BaseModel):
    label: str = "Casa"
    cep: str = ""
    street: str
    number: str
    complement: str = ""
    neighborhood: str = ""
    city: str = ""
    state: str = ""


class RegisterInput(BaseModel):
    name: str
    email: EmailStr
    phone: str
    cpf: str
    password: str
    address: Optional[Address] = None


class LoginInput(BaseModel):
    email: EmailStr
    password: str


class UpdateProfileInput(BaseModel):
    name: Optional[str] = None
    phone: Optional[str] = None


class CartItem(BaseModel):
    product_id: str
    name: str
    image: str
    size: str = "Média"
    border: str = "Tradicional"
    extras: List[str] = []
    notes: str = ""
    quantity: int = 1
    unit_price: float
    line_total: float


class CreateOrderInput(BaseModel):
    items: List[CartItem]
    address: Address
    payment_method: str  # pix | credit | debit | cash
    change_for: Optional[float] = None
    subtotal: float
    delivery_fee: float
    total: float
    notes: str = ""


class ContactInput(BaseModel):
    name: str
    email: EmailStr
    phone: str = ""
    message: str


# ---------- Seed menu ----------
MENU_ITEMS = [
    {"id": "p-01", "name": "Margherita Verace", "category": "Tradicionais", "price": 58.90, "tag": "Clássica", "ingredients": "Molho San Marzano, mozzarella di bufala, manjericão fresco, azeite extravirgem", "image": "https://customer-assets-lxgj4vgw.emergentagent.net/job_pizza-shop-hub-6/artifacts/woyhxkdg_ChatGPT%20Image%2029%20de%20set.%20de%202026%2C%2015_48_06.png", "popular": True},
    {"id": "p-02", "name": "Calabresa Defumada", "category": "Tradicionais", "price": 54.90, "tag": "Tradicional", "ingredients": "Calabresa artesanal fatiada, cebola roxa marinada, azeitonas pretas e orégano", "image": "https://customer-assets-lxgj4vgw.emergentagent.net/job_pizza-shop-hub-6/artifacts/15emgnpn_ChatGPT%20Image%2029%20de%20set.%20de%202026%2C%2018_39_22.png", "popular": True},
    {"id": "p-03", "name": "Mussarela Cremosa", "category": "Tradicionais", "price": 49.90, "tag": "Clássica", "ingredients": "Molho de tomate italiano, mussarela dupla derretida, orégano fresco", "image": "https://customer-assets-lxgj4vgw.emergentagent.net/job_pizza-shop-hub-6/artifacts/4835ec7c1ac819f4_Gemini_Generated_Image_mbplawmbplawmbpl.jpg", "popular": False},
    {"id": "p-04", "name": "Portuguesa da Casa", "category": "Tradicionais", "price": 62.90, "tag": "Farta", "ingredients": "Presunto, ovos, cebola, azeitonas, ervilha, mussarela e orégano", "image": "https://customer-assets-lxgj4vgw.emergentagent.net/job_pizza-shop-hub-6/artifacts/9907b16e80957692_Gemini_Generated_Image_8revap8revap8rev.jpg", "popular": True},
    {"id": "p-05", "name": "Frango com Catupiry", "category": "Tradicionais", "price": 59.90, "tag": "Favorita", "ingredients": "Frango desfiado temperado, catupiry original cremoso, milho e mussarela", "image": "https://customer-assets-lxgj4vgw.emergentagent.net/job_pizza-shop-hub-6/artifacts/5ca05a2a567cc74d_Gemini_Generated_Image_wwhydswwhydswwhy.jpg", "popular": True},
    {"id": "p-06", "name": "Quatro Queijos", "category": "Tradicionais", "price": 64.90, "tag": "Signature", "ingredients": "Mozzarella, gorgonzola D.O.C., parmigiano reggiano e requeijão cremoso", "image": "https://customer-assets-lxgj4vgw.emergentagent.net/job_pizza-shop-hub-6/artifacts/845b8e28237e60ff_Gemini_Generated_Image_bp7mn1bp7mn1bp7m.jpg", "popular": False},
    {"id": "p-07", "name": "Pepperoni & Hot Honey", "category": "Especiais", "price": 68.90, "tag": "Mais Pedida", "ingredients": "Pepperoni curado, jalapeño suave, mozzarella fatiada e mel picante", "image": "https://customer-assets-lxgj4vgw.emergentagent.net/job_pizza-shop-hub-6/artifacts/d01bc20f594d2671_Gemini_Generated_Image_r8goj2r8goj2r8go.jpg", "popular": True},
    {"id": "p-08", "name": "Carne Seca com Catupiry", "category": "Especiais", "price": 74.90, "tag": "Nordestina", "ingredients": "Carne seca desfiada, cebola roxa caramelizada, catupiry cremoso", "image": "https://customer-assets-lxgj4vgw.emergentagent.net/job_pizza-shop-hub-6/artifacts/a9bfb6dc80115dd3_Gemini_Generated_Image_rjg2oprjg2oprjg2.jpg", "popular": False},
    {"id": "p-09", "name": "Bacon com Cheddar", "category": "Especiais", "price": 69.90, "tag": "Crocante", "ingredients": "Bacon crocante em cubos, cheddar cremoso, cebola roxa e cebolinha", "image": "https://customer-assets-lxgj4vgw.emergentagent.net/job_pizza-shop-hub-6/artifacts/a725a84f923fc2e9_Gemini_Generated_Image_x1vhyex1vhyex1vh.jpg", "popular": True},
    {"id": "p-10", "name": "Camarão ao Alho e Óleo", "category": "Especiais", "price": 89.90, "tag": "Premium", "ingredients": "Camarões grandes salteados, alho poró, azeite trufado e catupiry", "image": "https://customer-assets-lxgj4vgw.emergentagent.net/job_pizza-shop-hub-6/artifacts/d95c58c64a96b215_Gemini_Generated_Image_jij0g2jij0g2jij0.jpg", "popular": False},
    {"id": "p-11", "name": "Napolitana Rústica", "category": "Especiais", "price": 64.90, "tag": "Autêntica", "ingredients": "Tomate italiano em rodelas, mozzarella fresca, alho, orégano e parmesão", "image": "https://customer-assets-lxgj4vgw.emergentagent.net/job_pizza-shop-hub-6/artifacts/2ffc9fdf76b83e2e_Gemini_Generated_Image_mwdxmfmwdxmfmwdx.jpg", "popular": False},
    {"id": "p-12", "name": "Chocolate Belga", "category": "Doces", "price": 45.90, "tag": "Sobremesa", "ingredients": "Chocolate ao leite belga derretido, raspas de chocolate branco e granulado", "image": "https://customer-assets-lxgj4vgw.emergentagent.net/job_pizza-shop-hub-6/artifacts/b841206134a7655a_Gemini_Generated_Image_xmroymxmroymxmro.jpg", "popular": True},
    {"id": "p-13", "name": "Chocolate com Morango", "category": "Doces", "price": 49.90, "tag": "Doce Especial", "ingredients": "Ganache de chocolate meio amargo, morangos frescos laminados e leite condensado", "image": "https://customer-assets-lxgj4vgw.emergentagent.net/job_pizza-shop-hub-6/artifacts/b461e4c8db062607_Gemini_Generated_Image_enartpenartpenar.jpg", "popular": True},
    {"id": "p-14", "name": "Banana com Canela", "category": "Doces", "price": 42.90, "tag": "Da Nona", "ingredients": "Banana caramelizada, açúcar cristal, canela em pó e fio de leite condensado", "image": "https://customer-assets-lxgj4vgw.emergentagent.net/job_pizza-shop-hub-6/artifacts/baa0e1f09af4310d_Gemini_Generated_Image_5aonix5aonix5aon.jpg", "popular": False},
    {"id": "p-15", "name": "Romeu e Julieta", "category": "Doces", "price": 46.90, "tag": "Brasileirinha", "ingredients": "Goiabada cascão cremosa e queijo minas frescal derretido em ponto perfeito", "image": "https://customer-assets-lxgj4vgw.emergentagent.net/job_pizza-shop-hub-6/artifacts/b9bfc09eab6e1c2e_Gemini_Generated_Image_4462s74462s74462%20%281%29.jpg", "popular": False},
    {"id": "b-01", "name": "Coca-Cola 2L", "category": "Bebidas", "price": 14.90, "tag": "Gelada", "ingredients": "Refrigerante Coca-Cola original 2 litros bem gelado", "image": "https://customer-assets-lxgj4vgw.emergentagent.net/job_pizza-shop-hub-6/artifacts/9862db2baf8d1b16_Gemini_Generated_Image_t17zdbt17zdbt17z.jpg", "popular": True},
    {"id": "b-02", "name": "Guaraná Antarctica 2L", "category": "Bebidas", "price": 13.90, "tag": "Nacional", "ingredients": "Refrigerante Guaraná Antarctica 2 litros gelado", "image": "https://customer-assets-lxgj4vgw.emergentagent.net/job_pizza-shop-hub-6/artifacts/4c013448e475107f_Gemini_Generated_Image_cf2mmjcf2mmjcf2m.jpg", "popular": False},
    {"id": "b-03", "name": "Suco de Laranja Natural 500ml", "category": "Bebidas", "price": 12.90, "tag": "Natural", "ingredients": "Suco de laranja pera espremido na hora, sem açúcar adicionado", "image": "https://customer-assets-lxgj4vgw.emergentagent.net/job_pizza-shop-hub-6/artifacts/4ace6807d738b707_Gemini_Generated_Image_mn3ql2mn3ql2mn3q.jpg", "popular": False},
    {"id": "b-04", "name": "Água Mineral 500ml", "category": "Bebidas", "price": 5.90, "tag": "Sem gás", "ingredients": "Água mineral natural sem gás", "image": "https://customer-assets-lxgj4vgw.emergentagent.net/job_pizza-shop-hub-6/artifacts/3e0658798d9ceb49_Gemini_Generated_Image_p0rgm8p0rgm8p0rg.jpg", "popular": False},
    {"id": "b-05", "name": "Cerveja Skol 500ml", "category": "Bebidas", "price": 22.90, "tag": "Gelada", "ingredients": "Cerveja Skol pilsen, leve e bem gelada", "image": "https://customer-assets-lxgj4vgw.emergentagent.net/job_pizza-shop-hub-6/artifacts/a8376d3060852ebc_Gemini_Generated_Image_m8lrr1m8lrr1m8lr.jpg", "popular": False},
    {"id": "a-01", "name": "Batata Frita Rústica", "category": "Acompanhamentos", "price": 24.90, "tag": "Crocante", "ingredients": "Batatas rústicas fritas na hora com sal grosso e ervas finas", "image": "https://customer-assets-lxgj4vgw.emergentagent.net/job_pizza-shop-hub-6/artifacts/f3e6acf23e6e2753_Gemini_Generated_Image_cggwd5cggwd5cggw.jpeg", "popular": True},
    {"id": "a-02", "name": "Nuggets de Frango (10un)", "category": "Acompanhamentos", "price": 22.90, "tag": "Kids", "ingredients": "Nuggets crocantes de peito de frango com molhos à parte", "image": "https://customer-assets-lxgj4vgw.emergentagent.net/job_pizza-shop-hub-6/artifacts/57e4e0fb5beed7ee_Gemini_Generated_Image_z3s7k9z3s7k9z3s7.jpeg", "popular": False},
    {"id": "a-03", "name": "Calabresa Acebolada", "category": "Acompanhamentos", "price": 28.90, "tag": "Petisco", "ingredients": "Calabresa fatiada salteada com cebola roxa e azeite", "image": "https://customer-assets-lxgj4vgw.emergentagent.net/job_pizza-shop-hub-6/artifacts/982190c0a3bf9d3f_Gemini_Generated_Image_ec40zzec40zzec40.jpeg", "popular": True},
    {"id": "a-04", "name": "Anéis de Cebola", "category": "Acompanhamentos", "price": 21.90, "tag": "Petisco", "ingredients": "Cebolas empanadas crocantes com molho especial da casa", "image": "https://customer-assets-lxgj4vgw.emergentagent.net/job_pizza-shop-hub-6/artifacts/e133228868694325_Gemini_Generated_Image_68ybwx68ybwx68yb.jpeg", "popular": False},
    {"id": "c-01", "name": "Combo Bella Famiglia", "category": "Combos", "price": 109.90, "tag": "Economize R$ 28", "ingredients": "1 Pizza Grande Salgada à escolha + 1 Pizza Broto Doce + Coca-Cola 2L", "image": "https://customer-assets-lxgj4vgw.emergentagent.net/job_pizza-shop-hub-6/artifacts/65421a797e61b4cc_Gemini_Generated_Image_7hi1ek7hi1ek7hi1.jpeg", "popular": True},
    {"id": "c-02", "name": "Combo Casal Perfeito", "category": "Combos", "price": 79.90, "tag": "Destaque", "ingredients": "1 Pizza Média Especial + 2 Cervejas IPA Artesanais 500ml", "image": "https://images.unsplash.com/photo-1716237388431-c6e5f4b754c7?crop=entropy&cs=srgb&fm=jpg&q=85", "popular": True},
]


async def seed_menu():
    if await db.menu.count_documents({}) == 0:
        await db.menu.insert_many([{**m} for m in MENU_ITEMS])
    else:
        # keep menu synced
        for m in MENU_ITEMS:
            await db.menu.update_one({"id": m["id"]}, {"$set": m}, upsert=True)


async def seed_admin():
    email = os.environ.get("ADMIN_EMAIL", "").lower().strip()
    password = os.environ.get("ADMIN_PASSWORD", "")
    if not email or not password:
        return
    existing = await db.users.find_one({"email": email})
    hashed = hash_password(password)
    if not existing:
        await db.users.insert_one({
            "id": str(uuid.uuid4()),
            "email": email,
            "name": "Administrador Bella",
            "phone": "(11) 99999-9999",
            "cpf": "000.000.000-00",
            "password_hash": hashed,
            "role": "admin",
            "addresses": [],
            "created_at": datetime.now(timezone.utc).isoformat(),
        })
    elif not verify_password(password, existing.get("password_hash", "")):
        await db.users.update_one({"email": email}, {"$set": {"password_hash": hashed}})


@app.on_event("startup")
async def startup():
    await db.users.create_index("email", unique=True)
    await db.orders.create_index("user_id")
    await seed_menu()
    await seed_admin()


# ---------- Auth routes ----------
@api.post("/auth/register")
async def register(payload: RegisterInput, response: Response):
    email = payload.email.lower().strip()
    if await db.users.find_one({"email": email}):
        raise HTTPException(400, "E-mail já cadastrado")
    user_id = str(uuid.uuid4())
    doc = {
        "id": user_id,
        "email": email,
        "name": payload.name.strip(),
        "phone": payload.phone,
        "cpf": payload.cpf,
        "password_hash": hash_password(payload.password),
        "role": "customer",
        "addresses": [payload.address.model_dump()] if payload.address else [],
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.users.insert_one(doc)
    token = create_token(user_id)
    user_out = {k: v for k, v in doc.items() if k not in ("password_hash", "_id")}
    return {"token": token, "user": user_out}


@api.post("/auth/login")
async def login(payload: LoginInput):
    email = payload.email.lower().strip()
    user = await db.users.find_one({"email": email})
    if not user or not verify_password(payload.password, user.get("password_hash", "")):
        raise HTTPException(401, "E-mail ou senha inválidos")
    token = create_token(user["id"])
    user.pop("password_hash", None)
    user.pop("_id", None)
    return {"token": token, "user": user}


@api.get("/auth/me")
async def me(user: dict = Depends(get_current_user)):
    return user


@api.put("/users/me")
async def update_me(payload: UpdateProfileInput, user: dict = Depends(get_current_user)):
    update = {k: v for k, v in payload.model_dump().items() if v is not None}
    if update:
        await db.users.update_one({"id": user["id"]}, {"$set": update})
    return await db.users.find_one({"id": user["id"]}, {"password_hash": 0, "_id": 0})


@api.post("/users/me/addresses")
async def add_address(payload: Address, user: dict = Depends(get_current_user)):
    await db.users.update_one({"id": user["id"]}, {"$push": {"addresses": payload.model_dump()}})
    return await db.users.find_one({"id": user["id"]}, {"password_hash": 0, "_id": 0})


@api.delete("/users/me/addresses/{index}")
async def del_address(index: int, user: dict = Depends(get_current_user)):
    addrs = user.get("addresses", [])
    if 0 <= index < len(addrs):
        addrs.pop(index)
        await db.users.update_one({"id": user["id"]}, {"$set": {"addresses": addrs}})
    return await db.users.find_one({"id": user["id"]}, {"password_hash": 0, "_id": 0})


# ---------- Menu ----------
@api.get("/menu")
async def get_menu():
    items = await db.menu.find({}, {"_id": 0}).to_list(500)
    return items


# ---------- Orders ----------
STATUS_FLOW = ["recebido", "preparacao", "entrega", "entregue"]


@api.post("/orders")
async def create_order(payload: CreateOrderInput, user: dict = Depends(get_current_user)):
    order_id = f"BP-{uuid.uuid4().hex[:6].upper()}"
    doc = payload.model_dump()
    doc.update({
        "id": order_id,
        "user_id": user["id"],
        "status": "recebido",
        "status_index": 0,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "eta_minutes": 45,
    })
    await db.orders.insert_one(doc)
    doc.pop("_id", None)
    return doc


@api.get("/orders")
async def list_orders(user: dict = Depends(get_current_user)):
    orders = await db.orders.find({"user_id": user["id"]}, {"_id": 0}).sort("created_at", -1).to_list(200)
    return orders


@api.get("/orders/{order_id}")
async def get_order(order_id: str, user: dict = Depends(get_current_user)):
    order = await db.orders.find_one({"id": order_id, "user_id": user["id"]}, {"_id": 0})
    if not order:
        raise HTTPException(404, "Pedido não encontrado")
    # auto-advance simulation: every ~1 min elapsed, advance one stage
    try:
        created = datetime.fromisoformat(order["created_at"])
        elapsed = (datetime.now(timezone.utc) - created).total_seconds() / 60
        target = min(3, int(elapsed // 1))
        if target > order.get("status_index", 0):
            order["status_index"] = target
            order["status"] = STATUS_FLOW[target]
            await db.orders.update_one({"id": order_id}, {"$set": {"status_index": target, "status": STATUS_FLOW[target]}})
    except Exception:
        pass
    return order


@api.post("/orders/{order_id}/advance")
async def advance_order(order_id: str, user: dict = Depends(get_current_user)):
    order = await db.orders.find_one({"id": order_id, "user_id": user["id"]})
    if not order:
        raise HTTPException(404, "Pedido não encontrado")
    new_idx = min(3, order.get("status_index", 0) + 1)
    await db.orders.update_one({"id": order_id}, {"$set": {"status_index": new_idx, "status": STATUS_FLOW[new_idx]}})
    return {"status_index": new_idx, "status": STATUS_FLOW[new_idx]}


# ---------- Contact ----------
@api.post("/contact")
async def contact(payload: ContactInput):
    doc = payload.model_dump()
    doc["id"] = str(uuid.uuid4())
    doc["created_at"] = datetime.now(timezone.utc).isoformat()
    await db.contacts.insert_one(doc)
    return {"ok": True}


@api.get("/")
async def root():
    return {"service": "Bella Pizza API", "status": "ok"}


app.include_router(api)
app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get("CORS_ORIGINS", "*").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("shutdown")
async def shutdown():
    client.close()
