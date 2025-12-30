import asyncio
import logging
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import Command
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from db import Database

# ================== CONFIG ==================
BOT_TOKEN = "8452631604:AAH1Qd2eIXQkcDiHX-BxVHYqxBzq_xL3jwM"
ADMIN_ID = 8418106393
TON_WALLET = "UQB91XqTaBPEQQJJERYckNW16pjU6UpLgeRMhcbvbNr_6PJt"

logging.basicConfig(level=logging.INFO)

bot = Bot(BOT_TOKEN)
dp = Dispatcher()
db = Database()

# ================== FSM ==================
class DepositFSM(StatesGroup):
    amount = State()
    confirm = State()

class WithdrawFSM(StatesGroup):
    amount = State()
    wallet = State()

# ================== KEYBOARDS ==================
def main_menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🐔 Ферма", callback_data="farm")],
        [InlineKeyboardButton(text="🏪 Магазин", callback_data="shop")],
        [InlineKeyboardButton(text="🔄 Обмен", callback_data="exchange")],
        [InlineKeyboardButton(text="💰 Депозит", callback_data="deposit")],
        [InlineKeyboardButton(text="📤 Вывод", callback_data="withdraw")],
        [InlineKeyboardButton(text="🎁 Daily", callback_data="daily")],
        [InlineKeyboardButton(text="🏆 Топ", callback_data="top")]
    ])

def back_btn():
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="⬅ Назад", callback_data="back")]]
    )

# ================== START ==================
@dp.message(Command("start"))
async def start(msg: Message):
    db.add_user(msg.from_user.id)
    await msg.answer("🐮 TON FARM\nВыбери действие:", reply_markup=main_menu())

@dp.callback_query(F.data == "back")
async def back(cb: CallbackQuery):
    await cb.message.edit_text("Главное меню:", reply_markup=main_menu())
    await cb.answer()

# ================== FARM ==================
@dp.callback_query(F.data == "farm")
async def farm(cb: CallbackQuery):
    farm_data = db.get_farm(cb.from_user.id)

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💰 Собрать продукты", callback_data="collect")],
        [InlineKeyboardButton(text="⬅ Назад", callback_data="back")]
    ])

    # Формируем строку с отдельными продуктами
    products_text = (
        f"🥚 Яйца: {farm_data['products']['eggs']}\n"
        f"🥛 Молоко: {farm_data['products']['milk']}\n"
        f"🍼 Козье молоко: {farm_data['products']['goat_milk']}\n"
        f"🧶 Шерсть: {farm_data['products']['wool']}\n"
        f"🛡 Чешуя: {farm_data['products']['scale']}\n"
        f"❓ Неизвестное: {farm_data['products']['unknown']}\n"
    )

    text = (
        f"🌾 Ферма\n"
        f"Поля: {farm_data['fields']}\n"
        f"🐔 Курицы: {farm_data['chicken']}\n"
        f"🐄 Коровы: {farm_data['cow']}\n"
        f"🐐 Козы: {farm_data['goat']}\n"
        f"🐑 Овцы: {farm_data['sheep']}\n"
        f"🐉 Драконы: {farm_data['dragon']}\n"
        f"❓ ???: {farm_data['mystery']}\n\n"
        f"🛒 Баланс покупок: {farm_data['buy_balance']}\n"
        f"💎 Баланс вывода: {farm_data['withdraw_balance']}\n\n"
        f"📦 Продукты:\n{products_text}"
    )
    await cb.message.edit_text(text, reply_markup=kb)
    await cb.answer()

@dp.callback_query(F.data == "collect")
async def collect(cb: CallbackQuery):
    collected, collected_products = db.collect_products(cb.from_user.id)
    if collected:
        products_text = "\n".join([f"{k}: {v}" for k, v in collected_products.items()])
        await cb.answer(f"✅ Вы собрали продукты:\n{products_text}", show_alert=True)
    else:
        await cb.answer("⏳ Еще рано собирать, приходи позже", show_alert=True)
    await farm(cb)

# ================== SHOP ==================
@dp.callback_query(F.data == "shop")
async def shop(cb: CallbackQuery):
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🐔 Курица — 500", callback_data="buy_chicken")],
        [InlineKeyboardButton(text="🐄 Корова — 1250", callback_data="buy_cow")],[InlineKeyboardButton(text="🐐 Коза — 2500", callback_data="buy_goat")],
        [InlineKeyboardButton(text="🐑 Овца — 10000", callback_data="buy_sheep")],
        [InlineKeyboardButton(text="🐉 Дракон — 25000", callback_data="buy_dragon")],
        [InlineKeyboardButton(text="❓ ??? — 100000", callback_data="buy_mystery")],
        [InlineKeyboardButton(text="🌾 Купить поле", callback_data="buy_field")],
        [InlineKeyboardButton(text="⬅ Назад", callback_data="back")]
    ])
    await cb.message.edit_text("🏪 Магазин:", reply_markup=kb)
    await cb.answer()

@dp.callback_query(F.data.startswith("buy_"))
async def buy(cb: CallbackQuery):
    item = cb.data.replace("buy_", "")
    if item == "field":
        price = db.buy_field(cb.from_user.id)
        if price == -1:
            await cb.answer("❌ Недостаточно монет для покупки поля", show_alert=True)
        else:
            await cb.answer(f"✅ Поле куплено за {price} монет", show_alert=True)
    else:
        db.collect_products(cb.from_user.id)
        ok, msg = db.buy_animal(cb.from_user.id, item)
        await cb.answer(msg, show_alert=True)
        if ok:
            db.collect_products(cb.from_user.id)

# ================== EXCHANGE ==================
@dp.callback_query(F.data == "exchange")
async def exchange(cb: CallbackQuery):
    ok, msg = db.exchange_products(cb.from_user.id)
    await cb.answer(msg, show_alert=True)

# ================== DAILY ==================
@dp.callback_query(F.data == "daily")
async def daily(cb: CallbackQuery):
    ok, msg = db.claim_daily(cb.from_user.id)
    await cb.answer(msg, show_alert=True)

# ================== TOP ==================
@dp.callback_query(F.data == "top")
async def top(cb: CallbackQuery):
    top_users = db.get_top()
    text = "🏆 ТОП 5:\n\n"
    for i, u in enumerate(top_users, 1):
        text += f"{i}. {u['user_id']} — {u['total']} монет\n"
    await cb.message.edit_text(text, reply_markup=back_btn())
    await cb.answer()

# ================== DEPOSIT ==================
@dp.callback_query(F.data == "deposit")
async def deposit(cb: CallbackQuery, state: FSMContext):
    await state.set_state(DepositFSM.amount)
    await cb.message.edit_text("💰 Введите сумму депозита (мин 0.5 TON):", reply_markup=back_btn())
    await cb.answer()

@dp.message(DepositFSM.amount)
async def deposit_amount(msg: Message, state: FSMContext):
    try:
        amount = float(msg.text)
        if amount < 0.5:
            raise ValueError
    except:
        return await msg.answer("❌ Минимум 0.5 TON")
    await state.update_data(amount=amount)
    await state.set_state(DepositFSM.confirm)
    await msg.answer(
        f"🔔 Отправь {amount} TON на кошелек:\n`{TON_WALLET}`\nКомментарий: `{msg.from_user.id}`",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📨 Отправить заявку", callback_data="send_deposit")],
            [InlineKeyboardButton(text="⬅ Назад", callback_data="back")]
        ])
    )

@dp.callback_query(F.data == "send_deposit")
async def send_deposit(cb: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    amount = data["amount"]
    req_id = db.create_request(cb.from_user.id, "deposit", amount)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Подтвердить", callback_data=f"approve_{req_id}")],
        [InlineKeyboardButton(text="❌ Отклонить", callback_data=f"reject_{req_id}")]
    ])
    await bot.send_message(
        ADMIN_ID,
        f"💰 ДЕПОЗИТ\nОт: {cb.from_user.id}\nСумма: {amount} TON",
        reply_markup=kb
    )
    await cb.message.edit_text("⏳ Заявка отправлена админу")
    await state.clear()
    await cb.answer()

# ================== WITHDRAW ==================
@dp.callback_query(F.data == "withdraw")
async def withdraw(cb: CallbackQuery, state: FSMContext):
    await state.set_state(WithdrawFSM.amount)
    await cb.message.edit_text("📤 Введите сумму вывода (мин 500 монет):", reply_markup=back_btn())
    await cb.answer()

@dp.message(WithdrawFSM.amount)
async def withdraw_amount(msg: Message, state: FSMContext):
    try:
        amount = int(msg.text)
        if amount < 500:
            raise ValueError
    except:
        return await msg.answer("❌ Минимум 500 монет")
    if not db.has_withdraw_balance(msg.from_user.id, amount):
        return await msg.answer("❌ Недостаточно монет")
    await state.update_data(amount=amount)
    await state.set_state(WithdrawFSM.wallet)
    await msg.answer("Введите TON-кошелек:")

@dp.message(WithdrawFSM.wallet)
async def withdraw_wallet(msg: Message, state: FSMContext):
    data = await state.get_data()
    amount = data["amount"]
    req_id = db.create_request(msg.from_user.id, "withdraw", amount, wallet=msg.text)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Подтвердить", callback_data=f"approve_{req_id}")],
        [InlineKeyboardButton(text="❌ Отклонить", callback_data=f"reject_{req_id}")]
    ])
    await bot.send_message(
        ADMIN_ID,
        f"📤 ВЫВОД\nОт: {msg.from_user.id}\nСумма: {amount} монет\nКошелек: {msg.text}",
        reply_markup=kb
    )
    await msg.answer("⏳ Заявка на вывод отправлена админу")
    await state.clear()

# ================== ADMIN ==================
@dp.callback_query(F.data.startswith("approve_"))
async def approve(cb: CallbackQuery):
    req_id = int(cb.data.split("_")[1])
    ok, msg = db.approve_request(req_id)
    await cb.answer(msg, show_alert=True)

@dp.callback_query(F.data.startswith("reject_"))
async def reject(cb: CallbackQuery):
    req_id = int(cb.data.split("_")[1])
    ok, msg = db.reject_request(req_id)
    await cb.answer(msg, show_alert=True)

# ================== RUN ==================
if __name__ == "__main__":
    asyncio.run(dp.start_polling(bot))
        